"""Model-free replay of the recorded physical partition geometry (Python standard library)."""
from __future__ import annotations

import json
from pathlib import Path

if not __debug__:
    raise SystemExit('Verification requires assertions; run Python without -O or -OO.')


def boundary_chunks(start: int, rows: int, limit: int = 32, padding: int = 256) -> list[int]:
    """Pack rows, stopping every physical graph at a padded extent boundary."""
    chunks = []
    while rows:
        width = min(rows, limit, padding - start % padding)
        chunks.append(width)
        start += width
        rows -= width
    return chunks


def physical_widths(prefix: int, rows: int, arm: str) -> list[int]:
    if arm == 'WHOLE_REPACK':
        return boundary_chunks(prefix, rows)
    widths = []
    while rows:
        outer = min(rows, 32)
        if arm == 'SIMPLE':
            widths.extend(boundary_chunks(prefix, outer))
        elif arm == 'LOCAL':
            widths.append(outer)
        else:
            raise ValueError(arm)
        prefix += outer
        rows -= outer
    return widths


def replay(root: Path | None = None) -> dict:
    root = root or Path(__file__).resolve().parent
    design = json.loads((root / 'design.json').read_text())
    cases = {c['case_id']: c for c in design['cases']}
    observations = json.loads((root / 'qualifications.json').read_text())
    for observation in observations:
        c = cases[observation['case_id']]
        widths = physical_widths(c['prefix_rows'], c['query_rows'], observation['arm'])
        assert widths == observation['physical_widths'], (c, observation['arm'])
        position = c['prefix_rows']
        heads, extents = [], []
        for width in widths:
            heads.append(position)
            position += width
            extents.append(((position + 255) // 256) * 256)
        assert heads == observation['physical_heads']
        assert extents == observation['physical_extents']
    return {'status': 'PASS', 'candidate_geometries_checked': len(observations),
            'level': 'synthetic geometry only; no floating-point model or Vulkan replay',
            'strong_control_examples': {
                str(rows): {arm: physical_widths(2047, rows, arm)
                            for arm in ('SIMPLE', 'LOCAL', 'WHOLE_REPACK')}
                for rows in (64, 65)}}


if __name__ == '__main__':
    print(json.dumps(replay(), indent=2))
