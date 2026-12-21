"""Check a budget CSV against all profile, timing and signal outputs from a second engine."""

import argparse
import csv
import json
import math
import os
import subprocess as sp
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("csv", type=Path)
parser.add_argument("module", type=Path)
a = parser.parse_args()
if not __debug__ or "NODE_OPTIONS" in os.environ:
    parser.error("Use a clean Node environment with Python assertions enabled")
source = Path(__file__).resolve().parents[1] / "WaterBudget.mjs"
solver = """
import {pathToFileURL} from 'node:url';
const {measure} = await import(pathToFileURL(process.argv[1]));
const {createShoal} = await import(pathToFileURL(process.argv[2]));
const output = await measure(createShoal);
console.log(JSON.stringify(output.map(r=>({name:r.detail, values:r.signal.filter((v,i)=>i%8===7)}))));
"""
answer = json.loads(
    sp.check_output(["node", "--input-type=module", "-e", solver, str(source), str(a.module)], timeout=120)
)
with a.csv.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))
assert len(rows) == 180
assert [r["name"] for r in answer] == ["low", "medium", "high"]
errors = []
for j, case in enumerate(answer):
    sequence = rows[j * 60 : (j + 1) * 60]
    for i, (row, wanted) in enumerate(zip(sequence, case["values"], strict=True)):
        assert row["detail"] == case["name"] and int(row["end_tick"]) == 120 + 8 * (i + 1)
        assert 0 < float(row["ms_per_step"]) < math.inf
        for key, expected in zip(("marker_m", "total_vertical_n", "sum_surface_m"), wanted, strict=True):
            value = float(row[key])
            assert math.isfinite(value) and math.isclose(value, expected, rel_tol=1e-6, abs_tol=1e-6), (
                j,
                i,
                key,
                expected,
                value,
            )
            errors.append(abs(value - expected))
print(
    "PASS independent replay:",
    len(rows),
    "windows,",
    len(errors),
    "signals; max absolute difference",
    max(errors),
)
