"""Distribution checks for all archived Python and C++ source assets."""

from pathlib import Path
import re, json

R = Path(__file__).resolve().parents[1]
assert (R / "Plugins/AfterformDynamics/README.md").exists(), "Missing plug-in authoring instructions"
for path in (
    "README.md",
    "Docs/Manual.md",
    "Web/README.md",
    "Web/Tidewalk/README.md",
    "Tools/Web/README.md",
    "Portable/README.md",
    "Docs/Waterline.md",
    "Docs/Hydro.md",
    "Docs/Shoal.md",
    "Docs/Shallows.md",
    "Docs/Updates.md",
    "Docs/Integration.md",
    "Docs/Garments.md",
    "Docs/Validation.md",
    "Docs/Contact.md",
    "Docs/Extensions.md",
    "Docs/Credits.md",
    "Docs/Torso.md",
    "Plugins/AfterformDynamics/README.md",
):
    text = (R / path).read_text()
    assert "[truncated]" not in text
    prose = re.sub(r"^```[^\n]*\n.*?^```[ \t]*$", "", text, flags=re.MULTILINE | re.DOTALL)
    for dest in re.findall(r"\]\(([^\)]+)\)", prose):
        if "://" not in dest and not dest.startswith("#"):
            assert (R / path).parent.joinpath(dest.partition("#")[0]).exists(), (path, dest)
for name in ("simons_town_rocks", "umhlanga_sunrise", "coast_rocks_05", "boulder_01", "dry_river_pebbles", "low_tide_rocks"):
    assert "/a/"+name in (R/"Docs/Credits.md").read_text(), "Uncredited coastal input: "+name
for topic in ("--shoal", "Film.py", "--portrait", "Impact", "Wash", "-AFNoFloat", "-AFPass=", "F5", "F2"):
    assert topic in (R/"Docs/Shoal.md").read_text(),topic
assert "AfterformDynamics" in (R / "README.md").read_text()
assert "AddRegionImpulse" in (R / "Plugins/AfterformDynamics/README.md").read_text()
assert (R / "Docs/Start.html").read_text().count("[truncated]") == 0
assert "AFTERFORM" in (R / "Docs/Start.html").read_text()
assert "AfterformDynamics" in (R / "Afterform.uproject").read_text()
for x in ("Motion", "ObserveHD", "Sweep", "SoloBare", "SoloNeural", "SoloSpring", "TimeLumen", "TimeHDR"):
    assert json.loads((R / f"Docs/Validation/{x}.json").read_text())["bindings_ok"]
# If a build is re-recorded, its published frame times must move with it.
validation = (R / "Docs/Validation.md").read_text()
for mode in ("HDR", "Lumen", "Lite"):
    report = json.loads((R / f"Docs/Validation/Time{mode}.json").read_bytes())
    row = f"| [{mode}](Validation/Time{mode}.json) | {report['fps_average']:.2f} fps |"
    row += "".join(f" {report[key]:.2f} ms |" for key in ("median_ms", "p95_ms", "p99_ms"))
    assert row in validation, f"Refresh the performance report from the recorded {mode} run: {row}"
desktop = json.loads((R / "Docs/Validation/Desktop.json").read_bytes())
assert (
    f"{len(desktop['sessions'])} launches" in validation
    and f"{len(desktop['checks'])} input checks" in validation
)
capture = json.loads((R / "Docs/Validation/Capture.json").read_bytes())
assert f"{len(capture['takes'])} takes" in validation
chapter = json.loads((R / "Docs/Validation/Chapters.json").read_bytes())
assert (
    f"{len(chapter['chapters'])} chapters" in validation
    and f"{chapter['total'] / 30:.1f} seconds" in validation
)
print("PASS: local documentation links, UE project, guide, measurements, timings and evidence")
