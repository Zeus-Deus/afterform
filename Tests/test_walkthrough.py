"""Check the exact player walkthrough after a compact mobile delivery transcode."""

from pathlib import Path
import sys, json, subprocess
import cv2 as cv
import numpy as np
from tour_contrast import check_ink

R = Path(__file__).resolve().parents[1]
video = Path(sys.argv[1])
full = Path(sys.argv[2]) if len(sys.argv) > 2 else R / "Dist/Afterform-Gameplay.mp4"
meta = json.loads(
    subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_chapters", "-show_streams", "-of", "json", str(video)]
    )
)
ref = json.loads((R / "Saved/Lab/Tour.json").read_bytes())
(s,) = [v for v in meta["streams"] if v["codec_type"] == "video"]
assert all(v["codec_type"] in ("video", "data") for v in meta["streams"])
assert s["codec_name"] == "h264" and s["width"] == 1280 and s["height"] == 720 and s["pix_fmt"] == "yuv420p"
assert (
    int(s["nb_frames"]) == ref["total"]
    and abs(float(s["duration"]) - ref["total"] / 30) < 0.001
    and s["avg_frame_rate"] == "30/1"
)
assert len(meta["chapters"]) == len(ref["chapters"]) == 14
pts = []
for chapter, (label, first, end) in zip(meta["chapters"], ref["intervals"]):
    assert chapter["tags"]["title"] == label
    assert (
        abs(float(chapter["start_time"]) - first / 30) < 0.0011
        and abs(float(chapter["end_time"]) - end / 30) < 0.0011
    )
    pts.append((first + end) // 2)
assert video.stat().st_size < 16 * 1024**2
src = cv.VideoCapture(str(full))
dst = cv.VideoCapture(str(video))
deltas = []
thumbs = []
for k in range(ref["total"]):
    s1, a = src.read()
    s2, b = dst.read()
    assert s1 and s2, (k, s1, s2)
    check_ink(b, k, ref["intervals"][-1][1])
    if k % 16 == 0 or k in pts:
        a = cv.resize(a, (1280, 720), interpolation=cv.INTER_AREA)
        deltas.append(float(cv.absdiff(a, b).mean()))
        if k in pts:
            thumbs.append(cv.resize(b, (448, 252), interpolation=cv.INTER_AREA))
assert not src.read()[0] and not dst.read()[0] and max(deltas) < 8.0 and np.median(deltas) < 4.0
assert len(thumbs) == 14
board = np.full((5 * 252, 3 * 448, 3), [27, 22, 12], np.uint8)
for i, t in enumerate(thumbs):
    board[(i // 3) * 252 : (i // 3 + 1) * 252, (i % 3) * 448 : (i % 3 + 1) * 448] = t
cv.imwrite(str(R / "Saved/Lab/Previews/WalkthroughReview.jpg"), board, [cv.IMWRITE_JPEG_QUALITY, 96])
print(
    "PASS: compact playback, all frames and chapter boundaries",
    ref["total"],
    len(pts),
    s["duration"],
    video.stat().st_size,
    "bytes, mean errors median / worst",
    round(float(np.median(deltas)), 3),
    round(max(deltas), 3),
)
