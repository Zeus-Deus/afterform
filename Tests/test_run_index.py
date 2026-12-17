"""Re-hash a finished capture, checking the executable, packs and every frame and measurement."""

from pathlib import Path
import json, sys, hashlib, struct

root, game = [Path(i).resolve() for i in sys.argv[1:3]]
plan = json.loads((root / "Run.json").read_bytes())


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


for file, key in plan["build"].items():
    assert digest(game / file) == key, file
count = raw = frames = samples = 0
for shot in plan["takes"]:
    base = root / "Saved/Takes" / shot["name"]
    c = json.loads((base / "checked.json").read_bytes())
    assert "report.json" in c
    pngs = {name for name in c if name.endswith(".png")}
    assert {p.name for p in base.glob("frame*.png")} == pngs
    if "-AFProbe" in shot["params"] or "-AFPerf" in shot["params"]:
        assert len(c) == 1 and not pngs
    else:
        assert "series.csv" in c and len(pngs) == shot["frames"]
        samples += sum(1 for _ in (base / "series.csv").open()) - 1
    frames += shot["frames"]
    for key, sha in c.items():
        f = base / key
        assert f.resolve().is_relative_to(base) and digest(f) == sha, f
        if f.suffix == ".png":
            with f.open("rb") as src:
                chunk = src.read(24)
            assert chunk.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", chunk[16:24]) == (
                shot["width"],
                shot["height"],
            ), f
            count += 1
        raw += f.stat().st_size
print(
    "PASS: exact player and every take verified;",
    len(plan["takes"]),
    "takes,",
    frames,
    "frames,",
    count,
    "PNGs,",
    samples,
    "trace samples,",
    raw,
    "bytes",
)
