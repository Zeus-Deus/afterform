"""Encode a private, single-window test recording. No synthetic gameplay or temporal edits.
Usage: python Tools/Release/hands.py Saved/Lab/Trial Saved/Shore/Hands-on.mp4
"""

from pathlib import Path
import bisect, json, subprocess as sp, sys
import numpy as np
import cv2 as cv
from PIL import Image, ImageDraw, ImageFont

root, output = map(Path, sys.argv[1:])
assert not output.exists()
cv.setNumThreads(1)
project = Path(__file__).resolve().parents[2]
assert (root / "live.json").is_file()
sp.run([sys.executable, str(project / "Tests/Shore/test_hands.py"), str(root)], check=True)
data = json.loads((root / "live.json").read_text())
events = data["events"]
times = [v["t"] for v in events]
assert "Play.sh" in data["build"] and len(data["build"]) > 5, "Record the shipping game"
start, drop, grab, release = [v["t"] for v in events if v["kind"] in ("down", "up")]
cap = cv.VideoCapture(str(root / "window.mkv"))
assert cap.isOpened() and cap.get(cv.CAP_PROP_FPS) == 30
font = project / "SourceArt/Interface/Inter.ttf"


def face(size, weight):
    f = ImageFont.truetype(str(font), size)
    f.set_variation_by_axes([size, weight])
    return f


small = face(17, 570)
normal = face(28, 615)
brand = face(17, 705)
ink = "#101b21"
mute = "#b4c8cc"
mint = "#8bedce"
white = "#f3f5f7"
gold = "#ffbb78"
states = [
    ("01   /   DRAWSTRING", "Pick up the orange tip"),
    ("01   /   DRAWSTRING", "Pull sideways to release the tie"),
    ("01   /   DRAWSTRING", "Let the loose ends swing"),
    ("02   /   HEM", "Pick up the lower panel"),
    ("02   /   HEM", "Lift the fabric away from the suit"),
    ("02   /   HEM", "Release and let the folds settle"),
]
output.parent.mkdir(parents=True, exist_ok=True)
encode = sp.Popen(
    [
        "ffmpeg",
        "-hide_banner",
        "-v",
        "error",
        "-n",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        "1440x900",
        "-r",
        "30",
        "-i",
        "-",
        "-map_metadata",
        "-1",
        "-an",
        "-vcodec",
        "libx264",
        "-preset",
        "fast",
        "-threads",
        "4",
        "-crf",
        "16",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(output),
    ],
    stdin=sp.PIPE,
)
frames = 0
try:
    while True:
        ok, image = cap.read()
        if not ok:
            break
        assert image.shape == (810, 1440, 3)
        # The recorder starts just before the first window read. Mouse samples and independent
        # screenshots are timestamped against the same monotonic clock.
        t = frames / 30 + 0.035
        step = bisect.bisect_right([start, drop, (drop + grab) / 2, grab, release], t)
        down = step in (1, 4)
        idx = bisect.bisect_right(times, t) - 1
        if idx >= 0 and t < release + 0.46:
            event = events[idx]
            point = (event["x"], event["y"])
            c = (131, 191, 255) if down else (206, 245, 149)
            cv.circle(image, point, 17, (21, 23, 19), 4, cv.LINE_AA)
            cv.circle(image, point, 17, c, 2, cv.LINE_AA)
        bar = Image.new("RGB", (1440, 90), ink)
        draw = ImageDraw.Draw(bar)
        draw.text((28, 32), "AFTERFORM", fill=white, font=brand, anchor="lm")
        draw.text((28, 59), "UE 5.9   /   Linux player", fill=mute, font=small, anchor="lm")
        draw.line((254, 20, 254, 70), fill="#3a5157", width=1)
        title, task = states[step]
        draw.text((285, 28), title, font=small, fill=mint, anchor="lm")
        draw.text((285, 59), task, font=normal, fill=white, anchor="lm")
        draw.text(
            (1408, 46),
            "MOUSE DOWN" if down else "MOUSE UP",
            fill=gold if down else mute,
            font=brand,
            anchor="rm",
        )
        frame = np.vstack((image, cv.cvtColor(np.asarray(bar), cv.COLOR_RGB2BGR)))
        if frames == round((release - 0.28) * 30):
            cv.imwrite(str(output.with_suffix(".jpg")), frame, [cv.IMWRITE_JPEG_QUALITY, 96])
        encode.stdin.write(frame.tobytes())
        frames += 1
finally:
    encode.stdin.close()
    cap.release()
    assert encode.wait() == 0
print("Uncut player", frames, "video frames,", output.stat().st_size, "bytes")
