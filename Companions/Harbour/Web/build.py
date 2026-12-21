"""Compile the Harbour game-side example from stock headers; create a new offline folder."""

import argparse
import base64
import hashlib
import os
import subprocess as sp
import tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--kit", type=Path, required=True, help="Unpacked 0.9 Afterform-Kit directory")
parser.add_argument("--sdk", type=Path, required=True, help="WASI SDK 35 root")
parser.add_argument("--out", type=Path, required=True, help="New folder")
args = parser.parse_args()
if args.out.exists() or args.out.is_symlink():
    parser.error("Choose a new directory")
kit = args.kit.resolve()
web = kit / "Examples/Water/Web"
compiler = args.sdk / "bin/clang++"
if not compiler.is_file():
    parser.error("Expected clang++ in the WASI SDK")


def load(p):
    if p.resolve() != p or not p.is_file():
        raise ValueError(f"Missing or redirected input: {p.name}")
    return p.read_text(encoding="utf-8")


includes = []
for base, name in [
    (kit, "AfterformCore"),
    (kit, "AfterformEnvironment"),
    (HERE.parent, "DockGear"),
    (HERE.parent, "MillRace"),
]:
    public = base / "Plugins" / name / "Source" / name / "Public"
    if not public.is_dir() or public.resolve() != public:
        parser.error(f"Missing or redirected module: {name}")
    includes.append("-I" + str(public))

page = load(HERE / "Harbour.html.in")
args.out.parent.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(dir=args.out.parent) as temp:
    stage = Path(temp) / "Output"
    stage.mkdir()
    binary = stage / "Harbour.wasm"
    sp.run(
        [
            compiler,
            "-std=c++20",
            "-ffp-contract=off",
            "-fno-exceptions",
            "-fno-rtti",
            "-O3",
            "-flto",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-mexec-model=reactor",
            "-Wl,--strip-all",
            "-Wl,--initial-memory=2097152",
            "-Wl,--max-memory=2097152",
            *includes,
            HERE / "Probe.cpp",
            "-o",
            binary,
        ],
        check=True,
    )
    cells = {
        "NOTICES": escape(load(kit / "Docs/Notices/WaterRuntime.txt")),
        "BINARY": base64.b64encode(binary.read_bytes()).decode(),
        "RUNTIME": load(web / "Runtime.js"),
        "CLOCK": load(web / "FrameClock.js"),
        "DRAW": load(HERE / "Survey.js"),
        "CONTROLS": load(HERE / "Experiment.js"),
    }
    for key, text in cells.items():
        tag = f"@@{key}@@"
        if page.count(tag) != 1 or "</script" in text.lower():
            raise ValueError("Bad template field: " + key)
        page = page.replace(tag, text)
    (stage / "Harbour.html").write_text(page, encoding="utf-8")
    lines = [
        hashlib.sha256(f.read_bytes()).hexdigest() + "  " + f.name + "\n" for f in sorted(stage.iterdir())
    ]
    (stage / "SHA256SUMS").write_text("".join(lines), encoding="ascii")
    if args.out.exists() or args.out.is_symlink():
        parser.error("Output path appeared during the build")
    os.rename(stage, args.out)
print("Open", args.out / "Harbour.html")
