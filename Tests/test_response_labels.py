"""Check every new prompt against actual game glyph advances, including the narrowest HUD."""

from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
code = (root / "Source/Afterform/LabHUD.cpp").read_text()
src = (root / "Source/Afterform/Interaction.cpp").read_text()
assert "Below 1 mm" in code and "ReturnMs" in code, "No persistent, labelled return reading"
assert "Left-drag" in code and "Wheel up" in code and "Wheel down" in code, (
    "Grab instructions require guessing"
)
assert "First" in src and "Now" in src and "ms" in src
files = [
    p
    for p in (root / "Source/Afterform").glob("*")
    if p.suffix in (".h", ".inl") and "AFWidth" in p.read_text()
]
assert len(files) == 1
metrics = files[0].read_text().split("AFWidth", 1)[1].split("=", 1)[1].split(";", 1)[0]
fonts = [[float(x) for x in re.findall(r"\d+(?:\.\d+)?", r)] for r in re.findall(r"\{([^{}]+?)\}", metrics)]
assert len(fonts) == 2 and all(len(r) == 95 for r in fonts)


def measure(line, size, width, weight):
    n = sum(fonts[weight][ord(c) - 32] * size / 42 for c in line)
    print(line, round(n, 1), "of", width)
    assert n < width


for q in re.findall(r'TEXT\("([^"]*(?:Left-drag|Wheel up)[^"]+)"\)', code):
    measure(q, 15, 887, 0)
for q in re.findall(r'TEXT\("([^"]*(?:Peak |Below 1 mm)[^"]+)"\)', code):
    if "travel" in q:
        continue
    line = q.replace("%.1f", "99.9").replace("%d", "999")
    measure(line, 13, 134 if "Below" in q else 101, 1)
print("PASS: grab and rebound prompts fit actual game font and narrowest view")
