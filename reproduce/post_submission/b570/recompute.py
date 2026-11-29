"""Recompute B570 block-paired estimates from public, field-allowlisted records."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
import random
from statistics import fmean

from geometry_witness import replay as replay_geometry

if not __debug__:
    raise SystemExit('Verification requires assertions; run Python without -O or -OO.')

ROOT = Path(__file__).resolve().parent
FIELDS = ['case_id', 'boundary', 'query_rows', 'rows_to_boundary', 'prefix_rows',
          'block', 'visit', 'arm', 'phase', 'append_ms']
ARMS = {'main': ('SIMPLE', 'LOCAL'), 'strong': ('SIMPLE', 'LOCAL', 'WHOLE_REPACK')}


def percentile(sorted_values, probability):
    position = (len(sorted_values) - 1) * probability
    index = int(position)
    fraction = position - index
    return sorted_values[index] + fraction * (sorted_values[min(index + 1, len(sorted_values) - 1)] - sorted_values[index])


def summarize(values, draws, log_scale=False):
    transform = math.exp if log_scale else lambda x: x
    bootstrap = sorted(transform(fmean(values[i] for i in draw)) for draw in draws)
    return {'estimate': transform(fmean(values)),
            'ci95': [percentile(bootstrap, .025), percentile(bootstrap, .975)],
            'by_block': [transform(v) for v in values]}


def read_panel(panel, cases):
    with (ROOT / f'{panel}_timings.csv').open(newline='') as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == FIELDS
        rows = list(reader)
    case_map = {c['case_id']: c for c in cases if c['panel'] == panel}
    seen = set()
    visits = defaultdict(list)
    paired = defaultdict(dict)
    for row in rows:
        case = case_map[row['case_id']]
        for field in ('boundary', 'query_rows', 'rows_to_boundary', 'prefix_rows'):
            assert int(row[field]) == case[field]
        block, visit = int(row['block']), int(row['visit'])
        assert block in range(1, 7)
        assert row['arm'] in ARMS[panel] and row['phase'] in ('warmup', 'measure')
        key = (block, row['case_id'], row['arm'], row['phase'])
        assert key not in seen
        seen.add(key)
        visits[block].append((visit, row))
        ms = float(row['append_ms'])
        assert math.isfinite(ms) and ms > 0
        if row['phase'] == 'measure':
            paired[row['case_id']][block, row['arm']] = ms
    expected = {(b, c, arm, phase) for b in range(1, 7) for c in case_map
                for arm in ARMS[panel] for phase in ('warmup', 'measure')}
    assert seen == expected
    for block, slots in visits.items():
        assert [v for v, _ in slots] == list(range(1, len(slots) + 1))
        for (_, warmup), (_, measure) in zip(slots[::2], slots[1::2]):
            assert warmup['phase'] == 'warmup' and measure['phase'] == 'measure'
            assert (warmup['case_id'], warmup['arm']) == (measure['case_id'], measure['arm'])
    return paired, {'complete_blocks': len(visits), 'cells': len(case_map),
                    'warmups': sum(r['phase'] == 'warmup' for r in rows),
                    'measurements': sum(r['phase'] == 'measure' for r in rows)}


def recompute():
    design = json.loads((ROOT / 'design.json').read_text())
    bootstrap = design['bootstrap']
    rng = random.Random(bootstrap['seed'])
    draws = [rng.choices(range(6), k=6) for _ in range(bootstrap['draws'])]
    result = {'status': 'PASS', 'clock': design['clock'],
              'independent_known_tapes': design['independent_known_tapes'],
              'estimator': design['point_estimator'], 'bootstrap': bootstrap}
    all_paired = {}
    for panel in ('main', 'strong'):
        paired, counts = read_panel(panel, design['cases'])
        all_paired[panel] = paired
        result[panel] = {'counts': counts, 'cells': {}}
        for case in (c for c in design['cases'] if c['panel'] == panel):
            data = paired[case['case_id']]
            contrasts = [('LOCAL', 'SIMPLE')]
            if panel == 'strong':
                contrasts += [('WHOLE_REPACK', 'SIMPLE'), ('LOCAL', 'WHOLE_REPACK')]
            entry = {'geometry': case,
                     'append_ms': {arm: summarize([data[b, arm] for b in range(1, 7)], draws)
                                   for arm in ARMS[panel]},
                     'ratios': {}}
            for numerator, denominator in contrasts:
                logs = [math.log(data[b, numerator] / data[b, denominator]) for b in range(1, 7)]
                entry['ratios'][f'{numerator}/{denominator}'] = summarize(logs, draws, log_scale=True)
            result[panel]['cells'][case['case_id']] = entry
    by_geometry = {(c['boundary'], c['query_rows'], c['rows_to_boundary']): c['case_id']
                   for c in design['cases']}
    interaction_logs = {}
    for boundary in (2048, 3072):
        near = all_paired['main'][by_geometry[boundary, 32, 1]]
        half = all_paired['main'][by_geometry[boundary, 32, 16]]
        interaction_logs[boundary] = [math.log((near[b, 'LOCAL'] / near[b, 'SIMPLE']) /
                                              (half[b, 'LOCAL'] / half[b, 'SIMPLE']))
                                      for b in range(1, 7)]
    pooled = [fmean(values) for values in zip(*interaction_logs.values())]
    result['main']['q32_interaction'] = {
        'definition': design['primary_interaction'],
        'by_boundary': {str(k): summarize(v, draws, log_scale=True) for k, v in interaction_logs.items()},
        'boundaries_equal_weight': summarize(pooled, draws, log_scale=True),
        'leave_one_block_out': [{'omitted_block': b, 'estimate': math.exp(fmean(v for i, v in enumerate(pooled, 1) if i != b))}
                                for b in range(1, 7)]}
    qualification = json.loads((ROOT / 'qualifications.json').read_text())
    qualification_keys = {(q['case_id'], q['arm']) for q in qualification}
    expected_keys = {(c['case_id'], a) for c in design['cases'] for a in ARMS[c['panel']]}
    assert len(qualification) == len(expected_keys) and qualification_keys == expected_keys
    bools = ('two_reference_runs_match', 'recorded_bit_qualification', 'recorded_cut_qualification',
             'candidate_score_rows_match_reference', 'initial_active_kv_matches_reference',
             'final_active_kv_matches_reference', 'successor_active_kv_matches_reference',
             'successor_score_matches_reference')
    cases = {c['case_id']: c for c in design['cases']}
    for q in qualification:
        assert all(q[k] is True for k in bools)
        row_count = 4 if cases[q['case_id']]['query_rows'] == 4 else 1
        assert q['requested_score_rows'] == q['retained_candidate_score_vectors'] == row_count
        assert q['requested_mask'] == ('all' if row_count == 4 else 'last')
        assert q['requested_host_score_bytes'] == row_count * 49152 * 4
    diagnostic = json.loads((ROOT / 'boundary_diagnostics.json').read_text())
    assert len(diagnostic) == len({(r['case_id'], r['arm'], r['query_row_index']) for r in diagnostic}) == 24
    for r in diagnostic:
        assert r['recorded_matches_scalar_score'] and r['recorded_initial_active_kv_match'] and r['recorded_final_active_kv_match']
        assert r['vocab_values'] == 49152
    api = json.loads((ROOT / 'api_diagnostics.json').read_text())
    for r in api:
        assert r['recorded_native_dispatch_crosscheck'] is True
        match = next(q for q in qualification if (q['case_id'], q['arm']) == (r['case_id'], r['arm']))
        assert r['physical_widths'] == match['physical_widths']
    result['qualification_attestations'] = {
        'geometries': len(cases), 'candidate_arm_geometries': len(qualification),
        'q4_formal_scope': 'all four score rows', 'q32_q64_q65_formal_scope': 'last requested score row',
        'boundary_diagnostic_vectors': len(diagnostic), 'api_diagnostic_arm_geometries': len(api),
        'level': 'public verification of sanitized assertions and coverage; numerical payloads withheld'}
    result['geometry_witness'] = replay_geometry(ROOT)
    result['limitations'] = design['limitations']
    expected = json.loads((ROOT / 'EXPECTED.json').read_text())
    actual = {'q32_interaction': result['main']['q32_interaction']['boundaries_equal_weight']}
    actual.update({f'q{c["geometry"]["query_rows"]}_LOCAL_over_WHOLE_REPACK': c['ratios']['LOCAL/WHOLE_REPACK']
                   for c in result['strong']['cells'].values()})
    assert set(expected) == set(actual)
    for key in expected:
        for value_key in ('estimate', 'ci95'):
            av = actual[key][value_key]
            ev = expected[key][value_key]
            pairs = zip(av, ev) if isinstance(ev, list) else [(av, ev)]
            assert all(math.isclose(a, e, rel_tol=1e-12, abs_tol=1e-12) for a, e in pairs), (key, value_key, av, ev)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='Optional JSON result path; default is stdout.')
    args = parser.parse_args()
    report = recompute()
    text = json.dumps(report, indent=2) + '\n'
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text)
        print(json.dumps({'status': report['status'],
                          'q32_interaction': report['main']['q32_interaction']['boundaries_equal_weight'],
                          'strong_ratios': {k: v['ratios']['LOCAL/WHOLE_REPACK'] for k, v in report['strong']['cells'].items()}}, indent=2))
    else:
        print(text, end='')


if __name__ == '__main__':
    main()
