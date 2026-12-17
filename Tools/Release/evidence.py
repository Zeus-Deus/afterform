"""Extract exact controller traces and reports from one run. Never synthesize missing evidence."""

from pathlib import Path
import hashlib, sys, shutil, json, csv, re, os, subprocess

R = Path(__file__).resolve().parents[2]
D = R / "Docs"
P = D / "Validation"
P.mkdir(exist_ok=True)
T = Path(sys.argv[1]).resolve()
desktop = Path(sys.argv[2]).resolve()
assert T.is_dir() and desktop.is_dir()
recipe = T.parents[1] / "Run.json"
run = json.loads(recipe.read_bytes())
names = {s["name"] for s in run["takes"]}
assert len(names) == 83 and names == {p.parent.name for p in T.glob("*/report.json")}


def ident(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


proof = {}
footage = {}
traces = {}


def copy(src, rel):
    out = D / rel
    assert src.is_file() and src.stat().st_size > 0, src
    out.parent.mkdir(exist_ok=True, parents=True)
    if src.resolve() != out.resolve():
        shutil.copyfile(src, out)
    assert ident(src) == ident(out)
    proof[str(rel)] = ident(out)


# F9 and E save independent files while the app is paused. Only copy the
# allowlisted frames and measured data, never the temporary display's files.
side = Path(os.environ.get("AF_SIDE_RUN", D / "Side")).resolve()
assert side == D / "Side" or side.is_relative_to(R / "Saved/Lab"), side
subprocess.run([sys.executable, "Tests/test_side_profile.py", str(side), str(recipe)], cwd=R, check=True)
for name in ["Trace.csv", "Side.json", *[f"Side-{k:02d}.png" for k in range(25)]]:
    assert not (side / name).is_symlink()
    copy(side / name, "Side/" + name)
subprocess.run(
    [sys.executable, "Tools/Release/side_study.py", str(D / "Side"), str(recipe), str(D / "Rebound.html")],
    cwd=R,
    check=True,
)
subprocess.run(
    [sys.executable, "Tests/test_side_viewer.py", str(D / "Rebound.html"), str(D / "Side")], cwd=R, check=True
)
copy(D / "Rebound.html", "Rebound.html")
shutil.copyfile(D / "Rebound.html", R / "Dist/Afterform-Rebound.html")
assert ident(R / "Dist/Afterform-Rebound.html") == proof["Rebound.html"]
copy(recipe, "Validation/Capture.json")
copy(P / "Live.json", "Validation/Live.json")
live = json.loads((P / "Live.json").read_bytes())
assert live["build"] == run["build"]
assert live["film"] == ident(R / "Dist/Afterform-Live.mp4")
assert live["series"] == ident(R / "Dist/Afterform-Live.csv")
copy(R / "Dist/Afterform-Live.csv", "Examples/Live.csv")
copy(P / "Desktop.json", "Validation/Desktop.json")
desktop_results = json.loads((P / "Desktop.json").read_bytes())
for q in sorted(T.glob("*/report.json")):
    report = json.loads(q.read_text())
    assert report["bindings_ok"] and report["frames"] > 0 and report["height"] >= 500, q
    name = q.parent.name
    cert = q.parent / "checked.json"
    checks = json.loads(cert.read_bytes())
    assert checks["report.json"] == ident(q)
    assert {p.name for p in q.parent.glob("frame*.png")} == {key for key in checks if key.endswith(".png")}
    if "series.csv" in checks:
        traces[name] = ident(q.parent / "series.csv")
        assert traces[name] == checks["series.csv"]
    footage[name] = ident(cert)
    copy(q, "Validation/" + q.parent.name + ".json")

# Refresh frame timings and mouse trials together. Stored input cadence can vary
# with the machine even when the controls and solver do not change.
summary = D / "Validation.md"
lines = summary.read_text().splitlines(keepends=True)
for i, line in enumerate(lines):
    if line.startswith("In this test, only Firmness changed"):
        lines[i], edits = re.subn(r"\d+ held samples", f"{live['held_samples']} held samples", line)
        assert edits == 1
for q, label in zip(live["contacts"], ("Original", "Enter repeat"), strict=True):
    (idx,) = (i for i, line in enumerate(lines) if line.startswith(f"| {label} |"))
    lines[idx] = f"| {label} | {q['firmness']} | {q['peak_mm']:.1f} mm | {q['below_mm_ms']} ms |\n"
for mode in ("HDR", "Lumen", "Lite"):
    record = json.loads((P / f"Time{mode}.json").read_bytes())
    assert record["lighting"] == ("HDR" if mode == "Lite" else mode) and record["frame_samples"] == 1440
    prefix = f"| [{mode}](Validation/Time{mode}.json) |"
    (idx,) = (i for i, line in enumerate(lines) if line.startswith(prefix))
    row = f"{prefix} {record['fps_average']:.2f} fps |"
    lines[idx] = row + "".join(f" {record[k]:.2f} ms |" for k in ("median_ms", "p95_ms", "p99_ms")) + "\n"
summary.write_text("".join(lines))
assert traces["Glove"] == traces["TouchTools"] and traces["Depth"] == traces["Plain"]
assert traces["Glove"] == traces["GloveWet"] and traces["KitsCleanLumen"] == traces["KitsWetLumen"]
for who in ("Mira", "Theo"):
    for a, b in [
        ("Light7", "Light7Lite"),
        ("PoolDry", "PoolWet"),
        ("Recover", "RecoverPlain"),
        ("Recover", "RecoverStillBrow"),
        ("Light7", "Light7Rest"),
        ("Light7", "BareLens"),
        ("Bright", "BrightStatic"),
        ("Shade", "ShadeStatic"),
    ]:
        assert traces[who + a] == traces[who + b]
for src, name in {
    "TouchTools": "Contact",
    "Depth": "DepthSide",
    "Retest": "Repeat",
    "Relight": "Light",
    "SoloBare": "SoloBare",
    "SoloNeural": "SoloNeural",
    "SoloSpring": "SoloSpring",
    "Trials": "Movement",
}.items():
    copy(T / src / "series.csv", "Examples/" + name + ".csv")
for x in ("SoloNeural", "SoloSpring"):
    copy(T / x / "paired.json", "Validation/" + x + "-paired.json")
for key, target in [
    ("Full", "MouseInput"),
    ("Depth", "Depth"),
    ("Orbit", "Orbit"),
    ("Repeat", "GripRepeat"),
    ("Impulses", "Impulses"),
]:
    root = desktop / key / "instance/Saved/Measurements"
    files = sorted(root.glob("*.csv"))
    assert files, root
    if key == "Full":
        files = [
            f
            for f in files
            if {r["tool"] for r in csv.DictReader(f.open())}
            == {"none", "tap", "slap", "punch", "push", "grab"}
        ]
        assert files, "missing full response data"
    copy(files[-1], "Examples/" + target + ".csv")
    assert ident(files[-1]) == desktop_results["recordings"][target]["sha256"]
for file in sorted((R / "Dist").glob("Afterform-*.jpg")):
    copy(file, "Images/" + file.name)
copy(D / "Images/Input-checks.jpg", "Images/Input-checks.jpg")
copy(D / "Start.html", "Start.html")
for old in ["LegacyMotion"]:
    copy(D / f"Examples/{old}.csv", f"Examples/{old}.csv")
copy(R / "Saved/Lab/Tour.json", "Validation/Chapters.json")
media = {}
for clip in ("Hands", "Gameplay", "Comparison", "Live"):
    path = R / "Dist" / f"Afterform-{clip}.mp4"
    media[path.name] = ident(path)
manifest = {
    "version": "0.6.0",
    "engine": "Unreal Engine 5.9 Linux Shipping",
    "digest": "SHA-256",
    "files": dict(sorted(proof.items())),
    "media": media,
    "trace_hashes": traces,
    "footage": footage,
}
(P / "Evidence.json").write_text(json.dumps(manifest, indent=2) + "\n")
print("Verified and indexed", len(proof), "release evidence files")
