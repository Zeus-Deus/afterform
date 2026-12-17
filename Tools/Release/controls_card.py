"""One-screen keys and mouse reference. Use the same five moments as the hand plate."""

from pathlib import Path
import csv
import json
import sys

from PIL import Image
from boards import header, label, bg, line, white, quiet, mint, warm, font

root = Path(sys.argv[1])
output = Path(sys.argv[2])
trace = list(csv.DictReader((root / "Glove/series.csv").open()))
ends = json.loads((root / "GuideTiles/timeline.json").read_bytes())
report = json.loads((root / "Glove/report.json").read_bytes())
assert report["glove_tools"] == 31 and len(ends) == report["frames"] == 475
assert ends[-1] + 1 == len(trace)

image = Image.new("RGB", (1920, 1360), bg)
d = header(image, "Mouse & keyboard", "MOVEMENT LAB     /     LINUX   0.6.0")
poses = [
    ("G", "Grab", 318, 650, 337, "Hold and drag. Scroll for depth."),
    ("K", "Push", 218, 637, 394, "Hold to press, release to let go."),
    ("J", "Tap", 34, 651, 349, "Click for a light impulse."),
    ("U", "Slap", 125, 581, 371, "Click or swipe sideways."),
    ("I", "Punch", 395, 631, 333, "Click for a short inward pulse."),
]
for j, (key, tool, frame, u, v, hint) in enumerate(poses):
    assert trace[ends[frame]]["tool"] == tool.lower()
    x = 39 + 371 * j
    with Image.open(root / "Glove" / f"frame{frame:05d}.png") as src:
        image.paste(src.convert("RGB").crop((u, v, u + 356, v + 262)), (x, 126))
    d.rounded_rectangle((x, 403, x + 47, 449), radius=8, fill="#1b3c3b")
    label(d, x + 23, 426, key, 25, mint, 710, "mm")
    label(d, x + 65, 426, tool, 28, white, 640)
    label(d, x, 479, hint, 21, quiet, 510)

columns = [
    (
        "Grab & inspect",
        [
            ("Left-drag", "Hold a point and move it."),
            ("Wheel up   /   =", "Pull out while grabbing."),
            ("Wheel down   /   −", "Press in while grabbing."),
            ("Hold Ctrl", "Hide the glove until you let go."),
            ("F3", "Glove or compact cursor."),
            ("Enter", "Repeat with current settings."),
            ("P   /   T", "Pause or slow the motion."),
            ("F5", "Step 1/30 s while paused."),
            ("V   /   N", "Compare or change solver."),
        ],
    ),
    (
        "Move & frame",
        [
            ("WASD   /   ZQSD", "Move. Arrow keys also work."),
            ("Shift   /   Space", "Run or jump."),
            ("1   /   2   /   3", "Idle, walk or run in place."),
            ("Right-drag", "Orbit, even during a grab."),
            ("Middle-drag", "Pan the camera."),
            ("Wheel", "Zoom outside a grab."),
            ("4   /   5   /   6", "Front, side or back."),
            ("X   /   F", "Focus on a point or follow."),
            ("C   /   H", "Recenter or hide the controls."),
        ],
    ),
    (
        "Outfits & lighting",
        [
            ("Tab   /   L", "Switch athlete or outfit."),
            ("7   /   8", "Swim cap or wet finish."),
            ("F4", "Strands or fitted hair."),
            ("M   /   Y", "Switch room or HDR / Lumen."),
            ("F6", "Room, Window, Dusk or Rim."),
            ("F2", "Adjust the current lights."),
            ("F8   /   F9", "Solo portrait or clean still."),
            ("E", "Export up to 20 s of CSV data."),
            ("Esc", "Save the profile and exit."),
        ],
    ),
]
for j, (title, items) in enumerate(columns):
    x = 39 + j * 625
    d.line((x, 529, x + 591, 529), line, 2)
    label(d, x, 578, title, 30, white, 670)
    for i, (keys, text) in enumerate(items):
        y = 643 + 61 * i
        assert font(21, 655).getlength(keys) < 201 and font(22, 465).getlength(text) < 380
        label(d, x, y, keys, 21, mint if j != 2 else warm, 655)
        label(d, x + 212, y, text, 22, white, 465)
        if i < len(items) - 1:
            d.line((x, y + 30, x + 591, y + 30), "#203137", 1)

d.line((39, 1183, 1880, 1183), line, 2)
label(d, 39, 1235, "Try a repeat", 27, warm, 675)
label(
    d,
    291,
    1235,
    "Press K and hold the left mouse button. Release, let it settle, drag the firmness slider right and press Enter.",
    24,
    white,
    520,
)
label(
    d,
    291,
    1289,
    "Compare peak travel and time back below 1 mm. The numbers describe the animation, not physical force.",
    22,
    quiet,
    455,
)
output.parent.mkdir(exist_ok=True, parents=True)
image.save(output, quality=97, subsampling=0)
print("Movement reference:", output, image.size)
