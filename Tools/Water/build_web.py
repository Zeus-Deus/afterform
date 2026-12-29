"""Build the portable water binding, both offline games and an optional standalone ZIP."""

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import tempfile
import zipfile
from html import escape
from pathlib import Path

root = Path(__file__).resolve().parents[2]
web = root / "Examples/Water/Web"


def bundle(path, built):
    # Never archive an output directory. It can contain unrelated game data or credentials.
    members = {item.name: item.read_bytes() for item in built}
    for item in (web / "Example.mjs", web / "README.md", root / "Docs/Notices/WaterRuntime.txt"):
        if item.resolve() != item:
            raise ValueError(f"Redirected web input: {item.name}")
        members[item.name] = item.read_bytes()
    hashes = "".join(hashlib.sha256(members[n]).hexdigest() + "  " + n + "\n" for n in sorted(members))
    members["SHA256SUMS"] = hashes.encode()
    with zipfile.ZipFile(path, "x") as archive:
        for name, data in sorted(members.items()):
            info = zipfile.ZipInfo("Afterform-Web/" + name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sdk",
        type=Path,
        default=os.environ.get("WASI_SDK_PATH"),
        help="Path to a local WASI SDK (tested with 35)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=root / "Saved/Water/Web",
        help="Output folder; replaces both pages, AfterformWater.mjs, its types and station.wasm",
    )
    parser.add_argument(
        "--bundle", action="store_true", help="Also write Afterform-<version>-Water.zip in --out"
    )
    args = parser.parse_args()
    if not args.sdk or not (args.sdk / "bin/clang++").is_file():
        parser.error("Provide --sdk /path/to/wasi-sdk or set WASI_SDK_PATH")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    names = ["AfterformWater.mjs", "station.wasm", "Station.html", "Ballast.html", "AfterformWater.d.mts"]
    if args.bundle:
        descriptor = root / "Plugins/AfterformEnvironment/AfterformEnvironment.uplugin"
        version = json.loads(descriptor.read_bytes())["VersionName"]
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
            parser.error("Invalid water plugin version")
        names.append(f"Afterform-{version}-Water.zip")
    for name in names:
        output = out / name
        if output.is_symlink() or (output.exists() and not output.is_file()):
            parser.error(f"Output must be a regular file, not a symlink or directory: {name}")
    # Finish compilation and embedding before replacing any previous working outputs.
    with tempfile.TemporaryDirectory(dir=out) as folder:
        files = [Path(folder) / name for name in names]
        compile_games(args.sdk, *files[:4])
        types = web / "AfterformWater.d.mts"
        if types.resolve() != types:
            parser.error("Redirected web declarations")
        files[4].write_bytes(types.read_bytes())
        if args.bundle:
            bundle(files[-1], files[:-1])
        for item in files:
            item.replace(out / item.name)
        if args.bundle:
            print(f"{names[-1]}: {(out / names[-1]).stat().st_size} bytes, standalone web kit")


def compile_games(sdk, game, wasm, page, ballast):
    inc = [
        "-I" + str(root / f"Plugins/Afterform{s}/Source/Afterform{s}/Public") for s in ("Core", "Environment")
    ]
    inc.extend(["-I" + str(root / "Source/Afterform"), "-I" + str(root / "Examples/Water")])
    subprocess.run(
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
            "-Wl,--initial-memory=4194304",
            "-Wl,--max-memory=12582912",
            *inc,
            web / "Module.cpp",
            "-o",
            wasm,
        ],
        check=True,
    )
    html = (web / "Station.html.in").read_text(encoding="utf-8")
    fields = {
        "NOTICES": escape((root / "Docs/Notices/WaterRuntime.txt").read_text(encoding="utf-8")),
        "RUNTIME": (web / "Runtime.js").read_text(encoding="utf-8"),
        "BINARY": base64.b64encode(wasm.read_bytes()).decode(),
        "SURFACE": json.dumps((web / "Surface.frag").read_text(encoding="utf-8")),
        "CLOCK": (web / "FrameClock.js").read_text(encoding="utf-8"),
        "STATION": (web / "Station.js").read_text(encoding="utf-8"),
    }
    for key, value in fields.items():
        token = "@@" + key + "@@"
        if html.count(token) != 1 or "</script" in value.lower():
            raise ValueError(f"Invalid substitution for {key}")
        html = html.replace(token, value)
    # Importable game binding, no DOM, no fetch and no separate binary request. The
    # license text itself contains C comments, so quote every original line with //.
    notices = (root / "Docs/Notices/WaterRuntime.txt").read_text(encoding="utf-8")
    module = "".join("// " + line + "\n" for line in notices.splitlines())
    module += fields["RUNTIME"] + "\nconst binary='" + fields["BINARY"] + "';\n"
    module += (web / "Game.js").read_text(encoding="utf-8")
    sample = (web / "Ballast.html.in").read_text(encoding="utf-8")
    for key, value in {
        "GAME": module,
        "CLOCK": fields["CLOCK"],
        "HARBOUR": (web / "Harbour.js").read_text(encoding="utf-8"),
        "CALLER": (web / "Ballast.js").read_text(encoding="utf-8"),
    }.items():
        token = "@@" + key + "@@"
        if sample.count(token) != 1 or "</script" in value.lower():
            raise ValueError(f"Invalid substitution for {key}")
        sample = sample.replace(token, value)
    ballast.write_text(sample, encoding="utf-8")
    print(f"{ballast.name}: {ballast.stat().st_size} bytes, standalone buoyancy study")
    game.write_text(module, encoding="utf-8")
    print(f"{game.name}: {game.stat().st_size} bytes, standalone game module")
    page.write_text(html, encoding="utf-8")
    print(f"{page.name}: {page.stat().st_size} bytes, including {wasm.stat().st_size} bytes of WebAssembly")


if __name__ == "__main__":
    main()
