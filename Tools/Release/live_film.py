"""Caption each frame of an uncut, real-time desktop check without covering any of the player UI."""

from pathlib import Path
import sys
import hashlib
import subprocess
import json
import csv
import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw
from boards import bg, white, mint, warm, quiet, line, font, label

case = Path(sys.argv[1]).resolve()
target = Path(sys.argv[2]).resolve()
assert target.suffix == ".mp4"
source = case / "Window.mkv"
info = json.loads((case / "Events.json").read_bytes())
assert info["capture"] == hashlib.file_digest(source.open("rb"), "sha256").hexdigest()
assert info["source"] == "Private X11 application window" and info["fps"] == 30
markers = info["markers"]
(file,) = (case / "instance/Saved/Measurements").glob("*.csv")
rows = list(csv.DictReader(file.open()))
ids = sorted({int(r["contact_id"]) for r in rows if r["tool"] == "grab"})
assert len(ids) == 2
original, repeat = [[r for r in rows if int(r["contact_id"]) == n] for n in ids]
assert len({r["anchor_tri"] for r in original + repeat}) == 1
assert {int(r["repeat_of"]) for r in repeat} == {ids[0]}
first, last = [round(float(g[0]["firmness"]) * 100) for g in (original, repeat)]
peaks = [10 * max(float(r["distance_cm"]) for r in g) for g in (original, repeat)]
keys = {
    "Grab": ("Left button", "Hover over the target and hold to grab."),
    "Focus": ("X   /   Focus", "Move in closer without letting go."),
    "Pull": ("Wheel up", "Pull the surface toward you."),
    "Orbit": ("Right-drag", "Keep the left button down as you turn the camera."),
    "Press": ("Wheel down", "Reverse the pull into a press."),
    "Clear view": ("Ctrl + wheel up", "Hide the glove. Go from press to pull."),
    "Pause": ("P   /   Pause", "Hold the pose, then release the mouse."),
    "Step": ("F5   /   Step", "Advance the rebound 1/30 s per press."),
    "Firmness": ("Drag slider", f"Raise Firmness from {first} to {last}."),
    "Repeat": ("Enter   /   Repeat", "Same point, same input. Watch the second response."),
    "Return": ("X   /   Full view", f"Peak travel: {peaks[0]:.1f} mm first, {peaks[1]:.1f} mm on repeat."),
}
assert list(keys) == [x[1] for x in markers]
footers = []
for j, (hotkey, how) in enumerate(keys.values()):
    strip = Image.new("RGB", (1440, 90), bg)
    d = ImageDraw.Draw(strip)
    tint = mint if j < 8 else warm
    d.line((0, 0, 1440, 0), line, 2)
    d.line((296, 22, 296, 68), line, 2)
    assert font(26, 648).getlength(hotkey) < 255 and font(24, 539).getlength(how) < 836
    label(d, 36, 45, hotkey, 26, tint, 648)
    label(d, 324, 45, how, 24, white, 539)
    label(d, 1404, 33, "INPUT TEST", 15, quiet, 624, "rm")
    label(d, 1404, 58, f"{j + 1:02d}   /   {len(keys):02d}", 18, tint, 655, "rm")
    footers.append(cv.cvtColor(np.array(strip), cv.COLOR_RGB2BGR))

v = cv.VideoCapture(str(source))
assert v.isOpened() and abs(v.get(cv.CAP_PROP_FPS) - 30) < 0.01
partial = target.with_suffix(".partial.mp4")
argv = [
    "ffmpeg",
    "-hide_banner",
    "-v",
    "error",
    "-nostdin",
    "-y",
    "-f",
    "rawvideo",
    "-pix_fmt",
    "bgr24",
    "-s",
    "1440x900",
    "-r",
    "30",
    "-i",
    "pipe:0",
    "-an",
    "-vcodec",
    "libx264",
    "-preset",
    "medium",
    "-pix_fmt",
    "yuv420p",
    "-crf",
    "16",
    "-maxrate",
    "3900k",
    "-bufsize",
    "4300k",
    "-threads",
    "6",
    "-movflags",
    "+faststart",
    "-metadata",
    "title=Afterform | Hold, turn, release and repeat",
    str(partial),
]
frame = np.empty((900, 1440, 3), "uint8")
k = slot = 0
cv.setNumThreads(1)
with subprocess.Popen(argv, stdin=subprocess.PIPE) as encoder:
    while True:
        ok, raw = v.read()
        if not ok:
            break
        assert raw.shape == (810, 1440, 3)
        while slot + 1 < len(markers) and markers[slot + 1][0] <= k / 30:
            slot += 1
        frame[:810] = raw
        frame[810:] = footers[slot]
        encoder.stdin.write(frame.tobytes())
        k += 1
    encoder.stdin.close()
    assert encoder.wait() == 0
assert slot == len(markers) - 1
subprocess.run(
    [
        sys.executable,
        str(Path(__file__).resolve().parents[2] / "Tests/test_live_film.py"),
        str(case),
        str(partial),
    ],
    check=True,
)
partial.replace(target)
print("Checked application film:", target.name, k, "frames,", target.stat().st_size, "bytes.")
