"""Compile an external game-style provider and measure the actual grids, not the film's pixels."""

import math
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    src = ROOT / "Examples/Water/Counterflow.cpp"
    assert src.exists(), "Missing independent water scene"
    includes = [
        "-I" + str(ROOT / f"Plugins/Afterform{s}/Source/Afterform{s}/Public")
        for s in ("Core", "Environment")
    ]
    with tempfile.TemporaryDirectory(dir=os.getenv("TMPDIR")) as d:
        exe = Path(d) / "flow"
        subprocess.run(
            [
                os.environ.get("CXX", "clang++"),
                "-std=c++20",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-O2",
                *includes,
                str(src),
                "-o",
                str(exe),
            ],
            check=True,
        )
        result = subprocess.run([str(exe)], stdout=subprocess.PIPE, check=True)
        trail = list(struct.iter_unpack("=7f", result.stdout))
        assert len(trail) == 240 and all(math.isfinite(x) for r in trail for x in r)
        # time, current, x, peak fixed, peak free, froth fixed, froth free
        assert max(max(r[3:]) for r in trail[:15]) == 0
        assert all(r[1] == 96.0 and abs(r[2] - (r[0] - 2.5) * 96) < 0.01 for r in trail[16:134])
        assert max(r[3] for r in trail[15:135]) > 0.12 and max(r[5] for r in trail[15:135]) > 0.5
        assert all(r[4] == 0 and r[6] == 0 for r in trail[:149]), "drift alone should not create a wake"
        assert trail[150][4] > 0.1 and trail[150][6] > 0.2, "both pools must still take impacts"
        assert max(trail[-1][3:]) < 0.08, "waves or foam did not dissipate"
        if len(sys.argv) > 1:
            with Path(sys.argv[1]).open("xb") as f:
                subprocess.run([str(exe), "--fields"], stdout=f, check=True)
        print(
            f"PASS same current: held {max(r[3] for r in trail[:135]):.3f} cm, "
            f"drifting {max(r[4] for r in trail[:135]):.3f} cm, impact {trail[150][4]:.3f} cm"
        )


if __name__ == "__main__":
    main()
