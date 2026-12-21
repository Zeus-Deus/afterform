"""Compile the project samples against a separate, unpacked Afterform kit. No Unreal engine needed."""

import argparse
import os
import subprocess as sp
import tempfile
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--kit", type=Path, required=True)
parser.add_argument("--cxx", default="clang++")
parser.add_argument("--sanitize", action="store_true")
parser.add_argument("--rack-only", action="store_true", help="Use this with Afterform 0.8.0")
args = parser.parse_args()
if not __debug__:
    parser.error("Assertions must be enabled")
tests = Path(__file__).resolve().parent
projects = tests.parent / "Plugins"
stock = args.kit.resolve() / "Plugins"
cases = [("Rack", "DockGear", ["AfterformCore"])]
if not args.rack_only:
    cases.append(("Channel", "MillRace", ["AfterformCore", "AfterformEnvironment"]))
with tempfile.TemporaryDirectory(prefix="Harbour test ", dir=os.getenv("TMPDIR")) as tmp:
    for name, plugin, modules in cases:
        exe = Path(tmp) / name
        includes = [projects / plugin / "Source" / plugin / "Public"]
        includes.extend(stock / m / "Source" / m / "Public" for m in modules)
        cmd = [args.cxx, "-std=c++20", "-ffp-contract=off", "-Wall", "-Wextra", "-Werror", "-UNDEBUG"]
        cmd += (
            ["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all"] if args.sanitize else ["-O2"]
        )
        sp.run([*cmd, *("-I" + str(d) for d in includes), tests / (name + ".cpp"), "-o", exe], check=True)
        sp.run([exe], check=True)
