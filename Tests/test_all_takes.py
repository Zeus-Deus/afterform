"""One clean capture pass through shipped features. Checks reject stale, substituted or out-of-order frames."""

from pathlib import Path
import sys, json, csv

root = Path(sys.argv[1])
extra = {"Glove": 475, "Plain": 180, "MiraDetail": 46, "TheoDetail": 46}
for who in ("Mira", "Theo"):
    for tag in ("Light7", "Light41", "LightB24", "Studio", "Cover"):
        for suffix in ("", "Lite"):
            extra[who + tag + suffix] = 24
    for light in ("Shade", "Bright"):
        for suffix in ("", "Static"):
            extra[who + light + suffix] = 24
    for name in ("PoolDry", "PoolWet", "BareLens", "Light7Rest", "Window", "Dusk", "Rim"):
        extra[who + name] = 24
    for name in ("Recover", "RecoverPlain", "RecoverStillBrow"):
        extra[who + name] = 94
extra.update({"GloveWet": 475, "KitsWetLumen": 360})
plan = json.loads((root.parents[1] / "Run.json").read_text())
assert len(plan["build"]) >= 4 and len(plan["takes"]) == 83
assert {d.name for d in root.iterdir() if d.is_dir() and (d / "report.json").exists()} == {
    s["name"] for s in plan["takes"]
}
for name, count in extra.items():
    d = root / name
    m = json.loads((d / "report.json").read_text())
    assert m["frames"] == count and m["bindings_ok"] and m["glove_ready"]
    assert m["expression_ready"] and m["strands_ready"] and m["brow_ready"]
    assert len(list(d.glob("frame*.png"))) == count and (d / "checked.json").is_file()
    assert len(list(csv.DictReader((d / "series.csv").open()))) == (
        1307 if name.startswith("Glove") else 4 * count
    )
for name, count in {
    "Depth": 180,
    "Retest": 191,
    "Relight": 180,
    "TouchTools": 475,
    "ObserveHD": 472,
    "Motion": 620,
    "CompareHD": 255,
    "Dressing": 360,
    "Trials": 303,
    "SoftLimits": 859,
    "SoloBare": 360,
    "SoloNeural": 360,
    "SoloSpring": 360,
    "KitsCleanHDR": 360,
    "KitsCleanLumen": 360,
    "FramesHDR": 180,
    "FramesLumen": 180,
    "TimeLite": 1440,
    "TimeHDR": 1440,
    "TimeLumen": 1440,
    "Sweep": 4860,
    "MiraFaceHDR": 94,
    "MiraFaceLumen": 94,
    "TheoFaceHDR": 94,
    "TheoFaceLumen": 94,
    "MiraCap23": 25,
    "MiraCap125": 25,
    "TheoCap23": 25,
    "TheoCap125": 25,
}.items():
    p = root / name
    assert (p / "report.json").is_file(), name
    report = json.loads((p / "report.json").read_text())
    assert (
        report["frames"] == count
        and report["bindings_ok"]
        and report["expression_ready"]
        and report["strands_ready"]
        and report["lenses"] == 2
        and report["support_residual_cm"] < 0.0001
    ), name
    assert (
        (p / "checked.json").is_file()
        and report["glove_ready"]
        and report["glove_tools"] == (31 if name == "ObserveHD" else 0)
    ), name
    if name == "TimeLite":
        assert report["strand_frames"] == 0 and report["lighting"] == "HDR"
    if name.startswith("Time") or name == "Sweep":
        assert not list(p.glob("frame*.png"))
        continue
    frames = sorted(p.glob("frame*.png"))
    assert [x.name for x in frames] == [f"frame{k:05d}.png" for k in range(count)], name
    assert all(f.stat().st_size > 50000 for f in frames), name
    rows = list(csv.DictReader((p / "series.csv").open()))
    assert 80 <= len(rows) <= 2400
    assert len(rows[0]) == 71 and "repeat_of" in rows[0] and "exposure_ev" in rows[0] and "cap" in rows[0]
    if name.endswith(("HDR", "Lumen")):
        assert all(q["lumen"] == ("1" if name.endswith("Lumen") else "0") for q in rows), name
    if name.endswith(("FaceHDR", "FaceLumen")):
        assert all(q["scene"] == "1" and q["athlete"] == name[:4] for q in rows), name
    print(name, len(frames), "frames", len(rows), "samples")
print("PASS: all release takes, named frame ranges, output signature and room light settings")
