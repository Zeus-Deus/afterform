"""Package the inspector as a single offline file with a real, bundled Shipping trace."""

from pathlib import Path
from base64 import b64encode
import csv, io, json, sys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

R = Path(__file__).resolve().parents[2]
D = R / "Docs"
C = R / "Saved/Lab/Cache"
T = Path(sys.argv[1]) if len(sys.argv) > 1 else R / "Saved/ReleaseQA/Saved/Takes/TouchTools"
result = json.loads((T / "report.json").read_text())
assert result["contact_types"] == 31 and result["contacts"] == 5
raw = (T / "series.csv").read_text()
rows = list(csv.DictReader(io.StringIO(raw)))
assert len(rows) > 1000 and not any("<" in v for r in rows for v in r.values())


def img(path, size, box=None):
    p = Image.open(path).convert("RGB")
    if box:
        p = p.crop(box)
    p.thumbnail(size, Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    p.save(buf, format="WEBP", method=5, quality=91)
    return "data:image/webp;base64," + b64encode(buf.getvalue()).decode()


glove = T.parent / "Glove"
assert (glove / "series.csv").read_bytes() == (T / "series.csv").read_bytes(), (
    "Glove recording must have identical commands and solver output"
)
assert json.loads((glove / "report.json").read_text())["glove_tools"] == 31


def frame(k):
    return glove / ("frame%05d.png" % k)


text = (R / "Tools/Release/Inspector.html.in").read_text()
proof = [img(frame(k), (760, 720), (368, 8, 1304, 818)) for k in (39, 126, 218, 320, 398)]
tiles = T.parent / "GuideTiles"
indices = json.loads((tiles / "timeline.json").read_text())
assert len(indices) == result["frames"] and indices[-1] + 1 == len(rows)
film = [
    "data:image/webp;base64," + b64encode((tiles / f"{k:03d}.webp").read_bytes()).decode()
    for k in range(len(indices))
]
overlay = [
    "data:image/webp;base64," + b64encode((tiles / f"glove{k:03d}.webp").read_bytes()).decode()
    for k in range(len(indices))
]
depth = T.parent / "Depth"
record = (depth / "series.csv").read_text()
assert len(list(csv.DictReader(io.StringIO(record)))) == 720 and "<" not in record
assert (depth / "frame00179.png").is_file()
retest = T.parent / "Retest"
repeated = (retest / "series.csv").read_text()
repeat_rows = list(csv.DictReader(io.StringIO(repeated)))
assert len(repeat_rows) == 764 and "<" not in repeated
assert {r["repeat_of"] for r in repeat_rows} == {"0", "1"}


def repeat_thumb(k):
    return img(retest / f"frame{k:05d}.png", (600, 600), (455, 177, 1223, 945))


def depth_thumb(k):
    return img(depth / f"frame{k:05d}.png", (350, 350), (450, 204, 1204, 958))


def looks():
    # All comparisons must retain both the pose and the time. This is a
    # wipe between two engine frames, not a filter on the first photograph.
    library = []
    for i in range(5):
        pair = {}
        for k, who in enumerate(("Mira", "Theo")):
            pair[who] = {}
            reference = None
            for mode in ("HDR", "Lumen"):
                directory = T.parent / ("KitsClean" + mode if i < 4 else who + "Face" + mode)
                index = 25 + 45 * (i + 4 * k) if i < 4 else 52
                rect = (640, 8, 1280, 1051) if i < 4 else (469, 82, 1451, 1064)
                sizing = (550, 916) if i < 4 else (888, 888)
                with (directory / "series.csv").open() as stream:
                    state = list(csv.DictReader(stream))[index * 4 + 3]
                report = json.loads((directory / "report.json").read_text())
                assert report["lighting"] == mode and state["athlete"] == who
                assert state["kit"] == str(i if i < 4 else 0) and state["scene"] == str(i if i < 4 else 1)
                keys = (
                    "seconds",
                    "athlete",
                    "kit",
                    "scene",
                    "phase",
                    "head_x",
                    "head_y",
                    "head_z",
                    "motion",
                    "support",
                )
                key = tuple(state[x] for x in keys)
                if reference is not None:
                    assert key == reference, (directory, index, key, reference)
                reference = key
                pair[who][mode] = img(directory / f"frame{index:05d}.png", sizing, rect)
            # Finish reuses the Lumen dry view instead of embedding a duplicate.
            if i < 4:
                dry, wet = [T.parent / name for name in ("KitsCleanLumen", "KitsWetLumen")]
                assert (dry / "series.csv").read_bytes() == (wet / "series.csv").read_bytes()
                for path, state in ((dry, False), (wet, True)):
                    meta = json.loads((path / "report.json").read_bytes())
                    assert meta["wet_finish"] is state and meta["lighting"] == "Lumen" and meta["kits"] == 255
                pair[who]["Wet"] = img(wet / f"frame{index:05d}.png", sizing, rect)
            else:
                # Same lens, pose, exposure and camera. Only the key power changes.
                versions = []
                for light in ("Shade", "Bright"):
                    d = T.parent / (who + light)
                    q = json.loads((d / "report.json").read_bytes())
                    assert q["lighting"] == "Lumen" and q["expression_ready"]
                    assert q["pupil_scale"] > 1.085 if light == "Shade" else q["pupil_scale"] < 0.915
                    with (d / "series.csv").open() as f:
                        versions.append(list(csv.DictReader(f)))
                    pair[who][light] = img(d / "frame00020.png", (534, 534), (1023, 275, 1557, 809))
                shade, bright = versions
                assert len(shade) == len(bright) == 96
                assert {k for a, b in zip(shade, bright) for k in a if a[k] != b[k]} == {"key_gain"}
                assert float(shade[-1]["key_gain"]) < float(bright[-1]["key_gain"])
        library.append(pair)
    # Keep one wipe control for the two optical studies. The key names are
    # internal plate positions here; both images use the very same light rig.
    for hair in (True, False):
        pair = {}
        for who in ("Mira", "Theo"):
            pair[who] = {}
            suffix = ("Light7Lite", "Light7") if hair else ("PoolDry", "PoolWet")
            paths = [T.parent / (who + tag) for tag in suffix]
            assert (paths[0] / "series.csv").read_bytes() == (paths[1] / "series.csv").read_bytes()
            frame_id = 20 if hair else 19
            crop = (839, 8, 1721, 890) if hair else (518, 80, 1402, 964)
            for idx, mode in enumerate(("HDR", "Lumen")):
                path = paths[idx]
                info = json.loads((path / "report.json").read_bytes())
                assert info["lighting"] == "Lumen" and info["bindings_ok"]
                if hair:
                    assert info["strands_ready"] and info["strand_frames"] == (info["frames"] if idx else 0)
                else:
                    assert info["wet_finish"] is bool(idx) and info["pool_time_lock"]
                pair[who][mode] = img(path / f"frame{frame_id:05d}.png", (884, 884), crop)
        library.append(pair)
    # Four independent player launches. Only the authored seven-dial lighting
    # bank may differ. Do not feed a recoloured copy to the other side of a wipe.
    group = {}
    for who in ("Mira", "Theo"):
        group[who] = {}
        fixed = None
        edits = set()
        for i, key in enumerate(("Studio", "Window", "Dusk", "Rim")):
            path = T.parent / (who + key)
            info = json.loads((path / "report.json").read_bytes())
            assert info["light_look"] == i and info["lighting"] == "HDR" and info["frames"] == 24
            with (path / "series.csv").open() as stream:
                rows = list(csv.DictReader(stream))
            assert len(rows) == 96 and rows[-1]["scene"] == "3" and rows[-1]["athlete"] == who
            unchanged = [[v for k, v in row.items() if k not in ("light_yaw", "light_pitch", "key_gain", "fill_gain", "rim_gain", "warmth", "exposure_ev")] for row in rows]
            assert fixed is None or fixed == unchanged
            fixed = unchanged
            edits.add((rows[-1]["light_yaw"], rows[-1]["warmth"]))
            group[who][key] = img(path / "frame00020.png", (884,884), (784,77,1776,1069))
        assert len(edits) == 4
    library.append(group)
    # The two reusable comparison panes show different views of Mira for this look.
    halter={}
    for key,view in [('Mira','Front'),('Theo','Back')]:
        halter[key]={mode:img(D/'Images'/('Halter-'+view+mode+'.png'),(640,1043)) for mode in ('Dry','Wet')}
    library.append(halter)
    return library


with ThreadPoolExecutor(max_workers=5) as pool:
    side = list(pool.map(depth_thumb, range(180)))
    matched = list(pool.map(repeat_thumb, range(191)))
parts = {
    "CLOSET": json.dumps(looks(), separators=(",", ":")),
    "DEPTH_CSV": record,
    "REPEAT_CSV": repeated,
    "REPEAT_FRAMES": json.dumps(matched, separators=(",", ":")),
    "DEPTH_FRAMES": json.dumps(side, separators=(",", ":")),
    "FONT": b64encode((C / "InterLab.woff2").read_bytes()).decode(),
    "SAMPLE": raw,
    "PROOFS": json.dumps(proof),
    "WINDOW": img(frame(320), (1600, 900)),
    "NOTICE": (D / "Notices/Inter-OFL.txt").read_text(),
    "FRAMES": json.dumps(film, separators=(",", ":")),
    "GLOVE_FRAMES": json.dumps(overlay, separators=(",", ":")),
    "TIME": json.dumps(indices, separators=(",", ":")),
}
for key, value in parts.items():
    token = "@@" + key + "@@"
    assert text.count(token) == 1, key
    text = text.replace(token, value)
assert "@@" not in text
out = Path(sys.argv[2]) if len(sys.argv) > 2 else D / "Start.html"
out.write_text(text)
print("Inspector", len(rows), "samples", len(proof), "contact stills", len(text), "bytes")
