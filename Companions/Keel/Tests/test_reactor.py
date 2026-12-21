"""Compile the client against unmodified stock sources, not another companion or editor."""

import argparse
import os
import subprocess as sp
import tempfile
from pathlib import Path

if not __debug__:
    raise SystemExit("Run with assertions")
root = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("--kit", type=Path, required=True)
ap.add_argument("--sanitize", action="store_true")
a = ap.parse_args()
a.kit = a.kit.resolve()
assert (root / "Probe.cpp").is_file(), "No game-owned callback reactor"
incs = [
    "-I" + str(a.kit / f"Plugins/Afterform{s}/Source/Afterform{s}/Public") for s in ("Core", "Environment")
]
assert all(Path(v[2:]).is_dir() for v in incs)
flags = [
    "-std=c++20",
    "-ffp-contract=off",
    "-fno-exceptions",
    "-fno-rtti",
    "-Wall",
    "-Wextra",
    "-Werror",
    "-O3",
]
if a.sanitize:
    flags += ["-O1", "-fsanitize=address,undefined,float-cast-overflow", "-fno-sanitize-recover=all"]
with tempfile.TemporaryDirectory(prefix="Keel test ") as work:
    exe = Path(work) / "probe"
    sp.run(
        [
            os.environ.get("CXX", "clang++"),
            *flags,
            *incs,
            "-I" + str(root),
            root / "Tests/Native.cpp",
            "-o",
            exe,
        ],
        check=True,
        cwd=work,
    )
    t = sp.check_output([exe], text=True, timeout=30, cwd=work)
    assert t.strip().endswith("PASS Keel reactor")
    print(t.strip())
