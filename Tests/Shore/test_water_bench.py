"""Build and validate measured, single-thread hot-cache costs. Do not prescribe machine-specific timings."""

import argparse
import csv
import io
import os
import subprocess
import tempfile
from pathlib import Path

if not __debug__:
    raise SystemExit("Assertions must be enabled")

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--save", type=Path)
args = parser.parse_args()
bench = root / "Examples/Water/Bench.cpp"
assert bench.exists(), "Missing measured water costs"
inc = [
    "-I" + str(root / f"Plugins/Afterform{s}/Source/Afterform{s}/Public") for s in ("Core", "Environment")
]
with tempfile.TemporaryDirectory(dir=os.getenv("TMPDIR")) as d:
    exe = Path(d) / "bench"
    subprocess.run(
        [
            os.environ.get("CXX", "clang++"),
            "-std=c++20",
            "-O3",
            "-ffp-contract=off",
            "-fno-exceptions",
            "-fno-rtti",
            "-Wall",
            "-Wextra",
            "-Werror",
            *inc,
            bench,
            "-o",
            exe,
        ],
        check=True,
    )
    csv_text = subprocess.check_output([exe], text=True, timeout=90)
    print(csv_text, end="")
    data = list(csv.DictReader(io.StringIO(csv_text)))
    rows = {r["case"]: r for r in data}
    assert len(data) == len(rows) and set(rows) == {
        "base_only16",
        "grid81_sleep16",
        "rings_sleep16",
        "ring16",
        "grid41",
        "grid81",
        "grid161",
        "waves1024",
        "shallow64x24",
        "shallow128x48",
    }
    for r in data:
        assert 0 < float(r["median_us"]) <= float(r["p95_us"]) <= float(r["max_us"]) < 1e9
        assert int(r["measured"]) >= 500 and 0 < float(r["response"]) < 1e10
    for n in (41, 81, 161):
        assert int(rows[f"grid{n}"]["buffer_bytes"]) >= n * n * 2 * 12
    assert int(rows["grid81_sleep16"]["buffer_bytes"]) == int(rows["grid81"]["buffer_bytes"])
    assert int(rows["rings_sleep16"]["buffer_bytes"]) == int(rows["base_only16"]["buffer_bytes"]) == 0
    assert len({rows[k]["response"] for k in ("grid81_sleep16", "rings_sleep16", "base_only16")}) == 1
    assert int(rows["shallow128x48"]["buffer_bytes"]) >= 128 * 48 * 8 * 7
    assert int(rows["shallow128x48"]["buffer_bytes"]) == 4 * int(rows["shallow64x24"]["buffer_bytes"])
    if args.save:
        args.save.write_text(csv_text)
