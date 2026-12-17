"""Check every delivered sample and runtime report belongs to this release, not to an old capture."""

from pathlib import Path
import sys, json, csv, hashlib, io

R = Path(__file__).resolve().parents[1]
D = R / "Docs"
src = D / "Validation"
csvs = D / "Examples"
assert (src / "Evidence.json").is_file(), "Evidence index missing"
manifest = json.loads((src / "Evidence.json").read_text())
assert manifest["version"] == "0.6.0"
assert len(manifest["footage"]) == 83 and len(manifest["trace_hashes"]) == 79
assert set(manifest["media"]) == {
    "Afterform-Hands.mp4",
    "Afterform-Gameplay.mp4",
    "Afterform-Comparison.mp4",
    "Afterform-Live.mp4",
}
live = json.loads((src / "Live.json").read_bytes())
assert live["film"] == manifest["media"]["Afterform-Live.mp4"]
assert live["series"] == manifest["files"]["Examples/Live.csv"]
assert live["build"] == json.loads((src / "Capture.json").read_bytes())["build"]
addon = json.loads((D / "Halter/Index.json").read_bytes())
assert addon["version"]=="0.6.1" and len(addon["build"])==7
assert {"Docs/Start.html","Docs/Halter/Grab.csv","Docs/Images/Halter.jpg"} <= set(addon["files"])
for name,sha in addon["files"].items():
    p=(R/name).resolve()
    assert p.is_relative_to(R) and hashlib.file_digest(p.open('rb'),'sha256').hexdigest()==sha,name
assert {
    str(f.relative_to(D))
    for path in (src, csvs, D / "Images")
    for f in path.iterdir()
    if f.is_file() and f.name != "Evidence.json"
} <= set(manifest["files"]) | {n[5:] for n in addon["files"] if n.startswith("Docs/")}
for rel, h in manifest["files"].items():
    p = (D / "Base060" / rel) if rel == "Start.html" else D / rel
    assert p.resolve().is_relative_to(D.resolve()) and hashlib.sha256(p.read_bytes()).hexdigest() == h, rel
side = D / "Side"
assert "Rebound.html" in manifest["files"], "Missing the offline side study"
expected_side = {"Side/Trace.csv", "Side/Side.json"} | {f"Side/Side-{k:02d}.png" for k in range(25)}
assert {f for f in manifest["files"] if f.startswith("Side/")} == expected_side
assert {str(f.relative_to(D)) for f in side.iterdir()} == expected_side
assert json.loads((side / "Side.json").read_bytes())["build"] == live["build"]
expected = {
    "Contact": 1307,
    "Movement": 1212,
    "DepthSide": 720,
    "Repeat": 764,
    "Light": 720,
    "SoloBare": 1440,
    "SoloNeural": 1440,
    "SoloSpring": 1440,
}
for name, count in expected.items():
    a = csvs / (name + ".csv")
    reader = csv.DictReader(a.open())
    rows = list(reader)
    assert len(rows) == count and all(
        x in reader.fieldnames
        for x in (
            "cap",
            "blink",
            "held",
            "repeat_of",
            "grip_cm",
            "light_yaw",
            "lumen",
            "anchor_tri",
            "exposure_ev",
        )
    )
    assert len(set(reader.fieldnames)) == len(reader.fieldnames) == 71
    assert all(len(r) == len(reader.fieldnames) and None not in r and None not in r.values() for r in rows)
    assert all(
        abs(float(a["seconds"]) - float(b["seconds"]) - 1 / 120) < 1e-5 for a, b in zip(rows[1:], rows)
    )
    assert str(a.relative_to(D)) in manifest["files"]
desktop = json.loads((src / "Desktop.json").read_bytes())
assert len(desktop["sessions"]) == 28 and len(desktop["checks"]) == 18 and all(desktop["checks"].values())
assert desktop["frame_review"]["delta_ticks"][:5] == [0, 4, 4, 4, 24]
assert desktop["stills_checked"] == 8 and desktop["screen_sizes"]["compact"] == [1280, 720]
for name in ["Depth", "Orbit", "MouseInput", "GripRepeat", "Impulses"]:
    r = list(csv.DictReader((csvs / (name + ".csv")).open()))
    assert 70 < len(r) <= 2400
    assert len(r[0]) == 71 and "repeat_of" in r[0]
    assert f"Examples/{name}.csv" in manifest["files"]
    summary = desktop["recordings"][name]
    assert summary["sha256"] == manifest["files"][f"Examples/{name}.csv"] and summary["rows"] == len(r)
    assert len(summary["contacts"]) == len({q["contact_id"] for q in r if q["tool"] != "none"})
reports = [
    "TouchTools",
    "Retest",
    "Relight",
    "Depth",
    "CompareHD",
    "Dressing",
    "Sweep",
    "SoftLimits",
    "Motion",
    "Trials",
    "ObserveHD",
    "TimeHDR",
    "TimeLumen",
    "SoloNeural",
    "SoloSpring",
    "SoloBare",
    "FramesHDR",
    "FramesLumen",
    "KitsCleanHDR",
    "KitsCleanLumen",
    "TheoFaceHDR",
    "TheoFaceLumen",
    "MiraFaceHDR",
    "MiraFaceLumen",
]
reports += [
    "Glove",
    "Plain",
    "MiraDetail",
    "TheoDetail",
    "MiraCap23",
    "MiraCap125",
    "TheoCap23",
    "TheoCap125",
]
reports += [
    "MiraLight7",
    "MiraLight7Lite",
    "MiraLight41",
    "MiraLight41Lite",
    "MiraLightB24",
    "MiraLightB24Lite",
    "MiraStudio",
    "MiraStudioLite",
    "MiraCover",
    "MiraCoverLite",
    "TheoLight7",
    "TheoLight7Lite",
    "TheoLight41",
    "TheoLight41Lite",
    "TheoLightB24",
    "TheoLightB24Lite",
    "TheoStudio",
    "TheoStudioLite",
    "TheoCover",
    "TheoCoverLite",
    "MiraShade",
    "MiraShadeStatic",
    "MiraBright",
    "MiraBrightStatic",
    "TheoShade",
    "TheoShadeStatic",
    "TheoBright",
    "TheoBrightStatic",
    "MiraPoolDry",
    "MiraPoolWet",
    "TheoPoolDry",
    "TheoPoolWet",
    "MiraRecover",
    "MiraRecoverPlain",
    "TheoRecover",
    "TheoRecoverPlain",
    "GloveWet",
    "KitsWetLumen",
    "TimeLite",
]
for actor in ("Mira", "Theo"):
    reports.extend(
        actor + suffix for suffix in ("Light7Rest", "BareLens", "Window", "Dusk", "Rim", "RecoverStillBrow")
    )
assert len(set(reports)) == len(reports) == 83 and set(reports) == set(manifest["footage"])
assert desktop["checks"]["looks_live"] and desktop["checks"]["moving_lights"]
assert len(json.loads((src / "Chapters.json").read_bytes())["chapters"]) == 14
for name in reports:
    p = src / (name + ".json")
    r = json.loads(p.read_bytes())
    assert (
        r["bindings_ok"]
        and r["frames"] > 0
        and r["expression_ready"]
        and r["strands_ready"]
        and r["brow_ready"]
    )
    assert str(p.relative_to(D)) in manifest["files"]
sweep = json.loads((src / "Sweep.json").read_bytes())
assert sweep["sweep_errors"] == 0 and sweep["contacts"] == 180
assert all(
    k in manifest["files"]
    for k in (
        "Start.html",
        "Images/Afterform-Depth.jpg",
        "Images/Afterform-Relight.jpg",
        "Images/Afterform-Wardrobe.jpg",
        "Images/Afterform-Strands.jpg",
        "Images/Afterform-Water.jpg",
        "Images/Afterform-Step.jpg",
        "Images/Afterform-Eyes.jpg",
        "Images/Afterform-Photo.jpg",
        "Images/Afterform-Controls.jpg",
        "Images/Input-checks.jpg",
    )
)
print("PASS: hash index, all scripted timelines, real input samples and packaged reports")
