"""QA plan for the enhanced study: every pair is a different player launch, not an edited still."""

from pathlib import Path
import sys, os, subprocess, re

root = Path(__file__).resolve().parents[1]
code = (root / "Tools/Release/takes.py").read_text()
assert all(tag in code for tag in ("KitsWetLumen", "Recover", "LightB24", "AFStillBrow", "AFLensReference", "AFPhotoLook")), (
    "Capture lacks paired material and face passes"
)
run = subprocess.check_output(
    ["bash", "Tools/Release/capture.sh", "plan"],
    env={**os.environ, "PY": sys.executable},
    cwd=root,
    text=True,
)
assert re.search(r"\b83 takes; 18865 rendered frames; 9685 PNGs\b", run), run
print("PASS: enhanced release plan:", run.strip())
