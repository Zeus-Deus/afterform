"""Feature-by-feature shot plan for a clean installed player, with exact executable identity.
Only explicit --resume can reuse a previously certified take of this same build.
"""

from pathlib import Path
import sys, os, subprocess, hashlib, time, json

root = Path(__file__).resolve().parents[2]
game = Path(os.environ["BUILD_ROOT"]).resolve()
out = Path(os.environ["OUTPUT_ROOT"]).resolve()
takes = out / "Saved/Takes"
plan = []


def shoot(name, frames, *params, rate=30, width=1920, height=1080, warm=72):
    plan.append(
        dict(name=name, frames=frames, params=list(params), rate=rate, width=width, height=height, warm=warm)
    )


shoot("TouchTools", 475, "-AFInspect", "-AFCompact", width=1600, height=900, warm=75)
shoot("Glove", 475, "-AFInspect", "-AFGlove", width=1600, height=900, warm=75)
shoot("Depth", 180, "-AFTheo", "-AFDepth", "-AFStage=3", "-AFCompact")
shoot("Plain", 180, "-AFTheo", "-AFDepth", "-AFStage=3", "-AFPlainField", "-AFCompact")
shoot("Retest", 191, "-AFRetest", "-AFStage=1", "-AFCompact")
shoot(
    "Relight",
    180,
    "-AFRelight",
    "-AFStage=3",
    "-AFKit=1",
    "-AFLumen",
    "-AFZoom=.39",
    "-AFPan=16",
    "-AFOrbit=14",
)
shoot("ObserveHD", 472, "-AFInspect", "-AFGlove", warm=106)
for who in ("Mira", "Theo"):
    switch = ["-AFTheo"] if who == "Theo" else []
    for turn in (23, 125):
        shoot(
            f"{who}Cap{turn}",
            25,
            "-AFStage=2",
            "-AFKit=2",
            "-AFClean",
            "-AFLumen",
            "-AFZoom=.3",
            "-AFPan=22",
            f"-AFOrbit={turn}",
            *switch,
        )
    shoot(
        who + "Detail",
        46,
        "-AFHeadshot",
        "-AFClean",
        "-AFLumen",
        "-AFOrbit=7",
        "-AFStage=1",
        *switch,
        width=2560,
        height=1440,
    )
for mode in ("HDR", "Lumen"):
    shoot("KitsClean" + mode, 360, "-AFLights", "-AFClean", "-AF" + mode)
    for who in ("Mira", "Theo"):
        switch = ["-AFTheo"] if who == "Theo" else []
        shoot(
            who + "Face" + mode,
            94,
            "-AFClean",
            "-AFKit=0",
            "-AFStage=1",
            "-AFZoom=.295",
            "-AFPan=22",
            "-AFOrbit=14",
            "-AF" + mode,
            *switch,
        )
    shoot("Frames" + mode, 180, "-AFLights", "-AF" + mode, width=1600, height=900, warm=72, rate=15)
# Paired optics at fixed gait, clock, camera and light. Both sides are
# independent player launches. Do not mix in look-development captures.
shoot("KitsWetLumen", 360, "-AFLights", "-AFClean", "-AFLumen", "-AFWet")
shoot("GloveWet", 475, "-AFInspect", "-AFGlove", "-AFWet", width=1600, height=900, warm=75)
for who in ("Mira", "Theo"):
    switch = ["-AFTheo"] if who == "Theo" else []
    deck = (
        ["-AFKit=3", "-AFOrbit=17", "-AFZoom=.49"]
        if who == "Theo"
        else ["-AFKit=2", "-AFOrbit=18", "-AFZoom=.472"]
    )
    for layer in ("Dry", "Wet"):
        shoot(
            who + "Pool" + layer,
            24,
            "-AFStage=2",
            "-AFClean",
            "-AFLumen",
            "-AF" + layer,
            *deck,
            "-AFPan=22",
            *switch,
        )
    for tag, lights in [
        ("Light7", ["-AFStage=1", "-AFLumen", "-AFOrbit=7"]),
        ("Cover", ["-AFStage=2", "-AFKit=2", "-AFCap", "-AFLumen", "-AFOrbit=24"]),
        ("Light41", ["-AFStage=1", "-AFLumen", "-AFOrbit=41"]),
        ("LightB24", ["-AFStage=1", "-AFLumen", "-AFOrbit=-24"]),
        ("Studio", ["-AFStage=3", "-AFHDR", "-AFOrbit=13"]),
    ]:
        for suffix, params in [("", []), ("Lite", ["-AFLiteHair"])]:
            shoot(
                who + tag + suffix,
                24,
                "-AFHeadshot",
                "-AFClean",
                *lights,
                *params,
                *switch,
                width=2560,
                height=1440,
            )
    face = ["-AFHeadshot", "-AFStage=1", "-AFClean", "-AFLumen", "-AFOrbit=7", *switch]
    shoot(who+"BareLens",24,*face,"-AFLensReference",width=2560,height=1440)
    shoot(who+"Light7Rest",24,*face,"-AFStillBrow",width=2560,height=1440)
    for number, name in enumerate(("Window","Dusk","Rim"),1):
        shoot(who+name,24,"-AFHeadshot","-AFClean","-AFStage=3","-AFHDR","-AFOrbit=13",f"-AFPhotoLook={number}",*switch,width=2560,height=1440)
    for light in ("Shade", "Bright"):
        for suffix, params in [("", []), ("Static", ["-AFStaticPupil"])]:
            shoot(who + light + suffix, 24, *face, "-AF" + light, *params, width=2560, height=1440)
    for suffix, params in [("", []), ("Plain", ["-AFNoEffort"]), ("StillBrow", ["-AFStillBrow"])]:
        shoot(who + "Recover" + suffix, 94, *face, *params)
shoot("Motion", 620, "-AFDemo", warm=106)
shoot("CompareHD", 255, "-AFStudy", "-AFStage=1", warm=106)
for label, flags in [("SoloBare", ["-AFOff"]), ("SoloNeural", []), ("SoloSpring", ["-AFSpring"])]:
    shoot(label, 360, "-AFPair", "-AFStage=3", "-AFClean", *flags, width=1440, height=900, warm=84)
shoot("Dressing", 360, "-AFLights", warm=106)
shoot("Trials", 303, "-AFTest", warm=106)
shoot("SoftLimits", 859, "-AFShapes", "-AFStage=3", width=1280, height=720, warm=106)
shoot("Sweep", 4860, "-AFProbe", "-AFStage=3", width=960, height=540, warm=60)
for mode in ("HDR", "Lumen"):
    shoot("Time" + mode, 1440, "-AFStudy", "-AFStage=0", "-AFPerf", "-AF" + mode, warm=144)
shoot("TimeLite", 1440, "-AFStudy", "-AFStage=0", "-AFPerf", "-AFHDR", "-AFLiteHair", warm=144)
# Complete the offline guide first so the same player can be checked on a
# clean installation while remaining motion comparisons are being encoded.
# Timing runs stay last and are performed without any concurrent player.
first = [
    "KitsCleanHDR",
    "KitsCleanLumen",
    "KitsWetLumen",
    "TouchTools",
    "Glove",
    "GloveWet",
    "Depth",
    "Plain",
    "Retest",
]
for actor in ("Mira", "Theo"):
    first.extend(
        actor + tag
        for tag in (
            "PoolDry",
            "PoolWet",
            "FaceHDR",
            "FaceLumen",
            "Light7",
            "Light7Lite",
            "Shade",
            "ShadeStatic",
            "Bright",
            "BrightStatic",
            "Studio",
            "Window",
            "Dusk",
            "Rim",
        )
    )
assert set(first).issubset({s["name"] for s in plan}) and len(first) == len(set(first))
plan.sort(key=lambda s: first.index(s["name"]) if s["name"] in first else len(first))
assert len({s["name"] for s in plan}) == len(plan)
if "--plan" in sys.argv:
    print(
        len(plan),
        "takes;",
        sum(s["frames"] for s in plan),
        "rendered frames;",
        sum(s["frames"] for s in plan if s["name"] != "Sweep" and not s["name"].startswith("Time")),
        "PNGs",
    )
    sys.exit(0)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


files = [
    game / "Afterform/Binaries/Linux/Afterform-Linux-Shipping",
    game / "Afterform.sh",
    *sorted((game / "Afterform/Content/Paks").glob("*")),
]
assert len(files) >= 7 and all(f.is_file() for f in files)
recipe = {"build": {str(f.relative_to(game)): digest(f) for f in files}, "takes": plan}
meta = out / "Run.json"
if meta.is_file():
    assert "--resume" in sys.argv and json.loads(meta.read_bytes()) == recipe, (
        "Use a new output directory or --resume with an identical build and plan"
    )
else:
    assert not takes.exists(), "Choose a clean folder"
    out.mkdir(exist_ok=True, parents=True)
    meta.write_text(json.dumps(recipe, indent=2) + "\n")
for j, shot in enumerate(plan, 1):
    name = shot["name"]
    folder = takes / name
    cert = folder / "checked.json"
    report = folder / "report.json"
    samples = folder / "series.csv"
    print(j, "/", len(plan), name, time.strftime("%H:%M:%S"), flush=True)
    images = name != "Sweep" and not name.startswith("Time")
    if folder.exists():
        assert "--resume" in sys.argv and cert.exists(), (
            f"Inspect partial capture at {folder} before retrying"
        )
    else:
        env = dict(
            os.environ,
            BUILD_ROOT=str(game),
            OUTPUT_ROOT=str(out),
            **{k.upper(): str(shot[k]) for k in ("rate", "width", "height", "warm")},
        )
        subprocess.run(
            ["bash", "Tools/ship_take.sh", name, str(shot["frames"]), *shot["params"]],
            env=env,
            cwd=root,
            check=True,
            timeout=1400,
        )
    stats = json.loads(report.read_bytes())
    assert (
        stats["bindings_ok"]
        and stats["glove_ready"]
        and stats["expression_ready"]
        and stats["brow_ready"]
        and stats["strands_ready"]
        and stats["frames"] == shot["frames"]
        and stats["width"] == shot["width"]
        and stats["height"] == shot["height"]
    ), name
    checks = {report.name: digest(report)}
    if images:
        checks[samples.name] = digest(samples)
        assert len(list(folder.glob("frame*.png"))) == shot["frames"]
        for k in range(shot["frames"]):
            f = folder / f"frame{k:05d}.png"
            assert f.stat().st_size > 50000, f"Suspiciously small image: {f} ({f.stat().st_size} bytes)"
            checks[f.name] = digest(f)
    else:
        assert not list(folder.glob("frame*.png"))
    if cert.exists():
        assert json.loads(cert.read_bytes()) == checks, name
    else:
        cert.write_text(json.dumps(checks, indent=2) + "\n")
print("PASS: complete, single-build captures verified by SHA-256", flush=True)
