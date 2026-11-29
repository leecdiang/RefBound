#!/usr/bin/env python3
"""Run all post-submission CPU reconstructions using only this public checkout."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path

if not __debug__:
    raise SystemExit("Run without -O, -OO or PYTHONOPTIMIZE; scientific assertions are required.")

import numpy as np

from check_public import verify_manifest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ENTRY_POINTS = {
    "a5000": "a5000/recompute.py",
    "rtx": "rtx/reproduce_rtx.py",
    "b570": "b570/recompute.py",
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path,
                        default=REPO / "reproduce/results/post_submission")
    args = parser.parse_args()
    manifest = HERE / "MANIFEST.json"
    checked = verify_manifest(manifest, HERE)
    destination = args.output_dir.resolve()
    if destination == HERE or destination.is_relative_to(HERE):
        raise SystemExit("Choose an output directory outside the frozen component.")
    destination.mkdir(parents=True, exist_ok=True)
    reports = {}
    for name, relative in ENTRY_POINTS.items():
        output = destination / f"{name}.json"
        subprocess.run([sys.executable, "-B", str(HERE / relative),
                        "--output", str(output)], cwd=REPO, check=True,
                       stdout=subprocess.PIPE, stderr=None, text=True)
        raw = output.read_bytes()
        result = json.loads(raw)
        if result.get("status") != "PASS":
            raise SystemExit(f"{name}: reconstruction did not report PASS")
        reports[name] = {
            "status": result["status"], "result": output.name,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "entry_point": "reproduce/post_submission/" + relative,
        }
        print(f"PASS: {name} public CPU reconstruction")
    summary = {
        "status": "PASS",
        "scope": "Public saved-record statistics, synthetic CPU arithmetic/geometry and recorded qualification counts; no model or GPU execution",
        "environment": {"python": platform.python_version(), "numpy": np.__version__},
        "component_manifest_entries": checked,
        "component_manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
        "reports": reports,
    }
    (destination / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: {checked} component files verified; three CPU reports and summary.json written")


if __name__ == "__main__":
    main()
