"""Visual proof of the shipped controls. Read only the isolated test directory."""

from pathlib import Path
import sys
from PIL import Image, ImageDraw
from boards import header, label, copyto, white, mint, warm, quiet, line, bg

D = Path(sys.argv[1])
out = Path(sys.argv[2])
im = Image.new("RGB", (1912, 2185), bg)
d = header(im, "Using the player", "MOUSE + KEYBOARD    /    LINUX")
pairs = [
    ("First/previewGrab", "Hover", "Start with Grab selected."),
    ("Glove/gloveHold", "Drag", "F3 switches the glove on or off."),
    ("Orbit/heldSide", "Orbit while holding", "Right-drag to turn the camera."),
    ("Full/wheelZoom", "Zoom", "Use the wheel outside a grab."),
    ("Full/compare", "Compare", "A: motion only. B: neural response."),
    ("Caps/MiraCapRestored", "Swim kit", "Mira · one-piece and cap."),
    ("Caps/TheoCapRestored", "Swim kit", "Theo · briefs and cap."),
    ("Lights/rigWarm", "Light the shot", "F2 opens the light controls."),
    ("Face/headMira", "Close-up", "F8 frames the eyes. F9 saves a PNG."),
    ("Face/profileTheo", "Profile", "Right-drag to inspect the side view."),
    ("Full/savedMira", "Save profiles", "Set Mira’s sliders separately."),
    ("Full/restoredTheo", "Relaunch", "Theo returns in the saved kit."),
    ("Sight/holdClear", "Clear the contact", "Hold Ctrl without releasing the grip."),
    ("Freeze/frameTwo", "Frame step", "F5 advances 1/30 s and keeps the pose paused."),
    ("Pool/theoWet", "Fabric finish", "8 switches between wet and dry."),
]
for i, (stem, title, caption) in enumerate(pairs):
    p = D / (stem + ".png")
    a = Image.open(p).convert("RGB")
    assert a.size == (1440, 810), p
    x = 38 + 616 * (i % 3)
    y = 130 + 409 * (i // 3)
    im.paste(a.resize((603, 339), Image.Resampling.LANCZOS), (x, y))
    label(d, x, y + 365, title, 19, mint if i < 5 else warm if i < 10 else white, 650)
    label(d, x, y + 389, caption, 16, quiet, 490)
im.save(out, quality=96, subsampling=0)
