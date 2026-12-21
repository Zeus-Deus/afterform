"""Run the water library without UE: native C++20 with a narrow public include set."""

import argparse
import concurrent.futures
import os
import subprocess
import tempfile
from pathlib import Path

if not __debug__:
    raise SystemExit("Assertions must be enabled")

ROOT = Path(__file__).resolve().parents[2]
SUITE = Path(__file__).resolve().parent
CORE_ONLY = {"WaterQuery", "WaterFilm"}


def run(sandbox, args, source):
    exe = sandbox / source.stem
    public = ["Core"] if source.stem in CORE_ONLY else ["Core", "Environment"]
    includes = [
        "-I" + str(ROOT / "Plugins" / f"Afterform{x}" / "Source" / f"Afterform{x}" / "Public")
        for x in public
    ]
    opts = [
        "-std=c++20",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-fno-exceptions",
        "-fno-rtti",
        "-ffp-contract=off",
    ]
    if args.sanitize:
        opts += [
            "-O1",
            "-g",
            "-fsanitize=address,undefined,float-cast-overflow",
            "-fno-sanitize-recover=all",
            "-fno-omit-frame-pointer",
        ]
    else:
        opts += ["-O3"]
    subprocess.run([args.cxx, *includes, *opts, source, "-o", exe], check=True, cwd=sandbox)
    result = subprocess.run([exe], cwd=sandbox, check=True, timeout=90, stdout=subprocess.PIPE, text=True)
    return source.stem + ": " + result.stdout.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cxx", default=os.environ.get("CXX", "clang++"))
    parser.add_argument("--sanitize", action="store_true")
    args = parser.parse_args()
    sources = sorted([*SUITE.glob("Water*.cpp"), SUITE / "Shallows.cpp"])
    required = {
        "WaterQuery",
        "WaterMetric",
        "WaterSpray",
        "WaterStation",
        "WaterDisplay",
        "WaterFoam",
        "WaterSea",
        "WaterShore",
        "WaterReach",
        "Shallows",
        "WaterContact",
        "WaterForces",
        "WaterStep",
        "WaterTrail",
        "WaterStroke",
        "WaterRings",
        "WaterPatch",
        "WaterDrift",
        "WaterFilm",
        "Water",
    }
    assert required <= {s.stem for s in sources}, "Incomplete water test kit"
    with (
        tempfile.TemporaryDirectory(dir=os.getenv("TMPDIR")) as d,
        concurrent.futures.ThreadPoolExecutor(3) as pool,
    ):
        futures = [pool.submit(run, Path(d), args, s) for s in sources]
        for f in futures:
            print(f.result(), flush=True)
    print(f"PASS {len(sources)} standalone hydro fixtures ({args.cxx}, sanitizer={args.sanitize})")


if __name__ == "__main__":
    main()
