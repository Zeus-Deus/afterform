"""Build the renderer-free Keel module from stock 0.9 Core + Environment. No network or Unreal needed."""

import argparse
import base64
import hashlib
import json
import os
import subprocess as sp
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(p):
    if not p.is_file() or p.resolve() != p:
        raise ValueError(f"Missing or redirected input: {p.name}")
    return p.read_text(encoding="utf-8")


def compile_reactor(kit, sdk, stage):
    public = []
    for layer in ("AfterformCore", "AfterformEnvironment"):
        folder = kit / "Plugins" / layer / "Source" / layer / "Public"
        if not folder.is_dir() or folder.resolve() != folder:
            raise ValueError("Missing module: " + layer)
        public.append("-I" + str(folder))
    code = HERE / "Probe.cpp"
    load(code)
    wasm = stage / "Keel.wasm"
    sp.run(
        [
            sdk / "bin/clang++",
            "-std=c++20",
            "-O3",
            "-ffp-contract=off",
            "-fno-exceptions",
            "-fno-rtti",
            "-flto",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-mexec-model=reactor",
            "-Wl,--strip-all",
            "-Wl,--initial-memory=1048576",
            "-Wl,--max-memory=1048576",
            *public,
            code,
            "-o",
            wasm,
        ],
        check=True,
    )
    web = kit / "Examples/Water/Web"
    runtime = load(web / "Runtime.js")
    notices = load(kit / "Docs/Notices/WaterRuntime.txt")
    if any(c in notices for c in ("\u2028", "\u2029")) or "</script" in notices.lower():
        raise ValueError("Unexpected notice format")
    stub = runtime.partition("// Values, not views")[0]
    if not stub.endswith("\n\n") or stub == runtime or "async function openStation(" not in stub:
        raise ValueError("Check the stock loader API before updating")
    contents = base64.b64encode(wasm.read_bytes()).decode("ascii")
    # Runtime licence text contains literal wildcard paths that can end a JS block comment.
    comment = "\n".join("// | " + line for line in notices.split("\n"))
    module = f"{comment}\n{stub}const keelBinary={json.dumps(contents)};\n" + load(HERE / "Keel.mjs")
    (stage / "AfterformKeel.mjs").write_text(module, encoding="utf-8")
    (stage / "WaterRuntime.txt").write_text(notices, encoding="utf-8")
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kit", type=Path, required=True, help="Extracted Afterform-Kit root")
    parser.add_argument("--sdk", type=Path, required=True, help="WASI SDK 35 root")
    parser.add_argument("--out", type=Path, required=True, help="A new output folder")
    args = parser.parse_args()
    out = Path(os.path.abspath(args.out))
    if out.exists() or out.resolve() != out or out.is_symlink():
        parser.error("Choose a new, ordinary output path")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "Kit"
        stage.mkdir()
        kit = args.kit.resolve()
        engine = compile_reactor(kit, args.sdk.resolve(), stage)
        for name in ("AfterformKeel.d.mts", "Tender.mjs"):
            (stage / name).write_text(load(HERE / name), encoding="utf-8")
        fields = {
            "STYLE": load(HERE / "Web/Deck.css"),
            "ENGINE": engine,
            "TENDER": load(stage / "Tender.mjs"),
            "CLOCK": load(kit / "Examples/Water/Web/FrameClock.js"),
            "PAINT": load(HERE / "Web/Cove.js"),
            "APP": load(HERE / "Web/Ride.js"),
        }
        html = load(HERE / "Web/Keel.html.in")
        for key, value in fields.items():
            token = "@@" + key + "@@"
            if html.count(token) != 1 or "</script" in value.lower() or "</style" in value.lower():
                raise ValueError("Check page input " + key)
            if key in ("ENGINE", "TENDER") and not value.endswith("\n"):
                raise ValueError("Module must end with a newline")
            html = html.replace(token, value)
        (stage / "Keel.html").write_text(html, encoding="utf-8")
        checksum = "".join(
            hashlib.sha256(p.read_bytes()).hexdigest() + "  " + p.name + "\n" for p in sorted(stage.iterdir())
        )
        (stage / "SHA256SUMS").write_text(checksum, encoding="ascii")
        if out.exists() or out.is_symlink():
            parser.error("Output directory appeared during build")
        os.rename(stage, out)
    print("Built", out / "AfterformKeel.mjs")


if __name__ == "__main__":
    main()
