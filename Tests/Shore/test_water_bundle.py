"""Build the real web examples twice, extract only verified members and run the game-side caller offline."""

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--sdk", type=Path, required=True)
parser.add_argument("--compare", type=Path, help="Also require this ZIP to be byte-identical")
parser.add_argument("--tsc", type=Path, help="Optional local TypeScript compiler to check an extracted game")
args = parser.parse_args()
if not __debug__:
    parser.error("Assertions must be enabled")

prefix = "Afterform-Web/"
programs = {"Ballast.html", "Station.html", "AfterformWater.mjs"}
outputs = programs | {"station.wasm", "AfterformWater.d.mts"}
documents = {"Example.mjs", "README.md", "WaterRuntime.txt"}
version = json.loads((root / "Plugins/AfterformEnvironment/AfterformEnvironment.uplugin").read_bytes())[
    "VersionName"
]
name = f"Afterform-{version}-Water.zip"


def build(dest, *, ok=True):
    p = subprocess.run(
        [
            sys.executable,
            "-IB",
            root / "Tools/Water/build_web.py",
            "--sdk",
            args.sdk,
            "--out",
            dest,
            "--bundle",
        ],
        capture_output=True,
        timeout=120,
        check=False,
    )
    if ok:
        assert p.returncode == 0, p.stderr[-500:]
    else:
        assert p.returncode and b"symlink" in p.stderr.lower(), p.stderr[-500:]
    return dest / name


with tempfile.TemporaryDirectory(prefix="Water kit ", dir=os.getenv("TMPDIR")) as tmp:
    base = Path(tmp)
    first = base / "First build"
    first.mkdir()
    unrelated = first / "scratch-only.txt"
    unrelated.write_bytes(b"not a release input")
    one = build(first)
    two = build(base / "Other build")
    assert one.read_bytes() == two.read_bytes(), "folder or timestamp leaked into the bundle"
    if args.compare:
        assert one.read_bytes() == args.compare.read_bytes(), (
            "the supplied web package differs from the build"
        )
    with zipfile.ZipFile(one) as archive:
        assert archive.namelist() == sorted(prefix + n for n in outputs | documents | {"SHA256SUMS"})
        assert all(m.external_attr >> 16 == 0o100644 for m in archive.infolist())
        assert archive.testzip() is None
        content = {n: archive.read(prefix + n) for n in outputs | documents}
        hashes = "".join(hashlib.sha256(content[n]).hexdigest() + "  " + n + "\n" for n in sorted(content))
        assert archive.read(prefix + "SHA256SUMS") == hashes.encode()
        for n in outputs:
            assert content[n] == (first / n).read_bytes(), n
        for n in ("Example.mjs", "README.md", "AfterformWater.d.mts"):
            assert content[n] == (root / "Examples/Water/Web" / n).read_bytes(), n
        assert content["WaterRuntime.txt"] == (root / "Docs/Notices/WaterRuntime.txt").read_bytes()
        assert all(base64.b64encode(content["station.wasm"]) in content[n] for n in programs)
        assert content["AfterformWater.mjs"] in content["Ballast.html"]
        assert not any(os.fsencode(base) in data or os.fsencode(root) in data for data in content.values())
        archive.extractall(base / "Install here")
    if args.tsc:
        project = base / "Install here" / prefix
        (project / "Game.mts").write_text(
            """import { createShoal, apiVersion, type Shoal } from './AfterformWater.mjs';
const version: 1 = apiVersion;
const sea: Shoal = await createShoal({detail:'low', sea:'calm', bed:(x,y)=>x>y ? null : -1});
const {width, height, cellM, x0, y0} = sea.grid;
const {z} = sea.marker ?? {z:0};
const a = sea.sample(x0, y0, z, {wake:true});
if (a.kind === 'column') {
    const n: number = a.surfaceM + a.normal[2] + a.velocityMS[1] + a.aeration + a.depthM;
} else {
    // @ts-expect-error dry and unavailable samples have no surface
    a.surfaceM;
}
const b = sea.sphere(0,0,.1,.3,{vx:1,vy:-2,vz:3});
const forceZ: number = b.forceN[2];
const time: number = sea.step();
const accepted: boolean = sea.drag(1,1) && sea.splash(1,1,.5);
sea.lift();
// @ts-expect-error a point query does not calculate body loads
sea.sample(0,0).forceN;
// @ts-expect-error metres only, no async terrain sampling
await createShoal({bed:async () => -1});
// @ts-expect-error only fixed ticks advance the clock
sea.timeS = 2;
""",
            encoding="utf-8",
        )
        subprocess.run(
            [
                args.tsc.resolve(),
                "--strict",
                "--module",
                "nodenext",
                "--target",
                "es2022",
                "--noEmit",
                "Game.mts",
            ],
            cwd=project,
            check=True,
            timeout=30,
        )
        print("PASS TypeScript game, domain narrowing, synchronous terrain and read-only clock")
    run = subprocess.run(
        ["node", "Example.mjs"],
        cwd=base / "Install here" / prefix,
        capture_output=True,
        check=True,
        text=True,
        timeout=20,
    )
    stats = json.loads(run.stdout)
    assert stats["timeS"] == 7 and len(stats["bodies"]) == 2, stats
    for body, density in zip(stats["bodies"], (450, 725), strict=True):
        assert body["density"] == density and abs(body["immersed"] - density / 1000) < 0.002
        assert abs(body["vz"]) < 0.002
    print("PASS two independent loads, one clock", stats)
    for i, leaf in enumerate([name, *sorted(outputs)]):
        dest = base / f"Refuse {i}"
        dest.mkdir()
        (dest / leaf).symlink_to(unrelated)
        build(dest, ok=False)
        assert unrelated.read_bytes() == b"not a release input" and list(dest.iterdir()) == [dest / leaf]
    print("PASS reproducible web bundle, exact Wasm, notices, file scope and redirected-output guards")
