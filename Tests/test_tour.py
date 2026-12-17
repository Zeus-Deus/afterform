"""Validate the edited tour and compare exact source shots against decoded frames."""

from pathlib import Path
import subprocess, json
import numpy as np, cv2 as cv
from tour_contrast import check_ink

root = Path(__file__).resolve().parents[1]
tour = root / "Dist/Afterform-Gameplay.mp4"
plan = root / "Saved/Lab/Tour.json"
assert tour.is_file() and plan.is_file(), "Rendered, chaptered gameplay walkthrough is missing"
ref = json.loads(plan.read_text())
cmd = [
    "ffprobe",
    "-v",
    "error",
    "-show_entries",
    "stream=codec_name,avg_frame_rate,nb_frames,width,height,duration:chapter=start_time,end_time:chapter_tags=title",
    "-of",
    "json",
    str(tour),
]
res = json.loads(subprocess.check_output(cmd))
video = res["streams"][0]
assert (
    video["codec_name"] == "h264"
    and video["width"] == 1920
    and video["height"] == 1080
    and video["avg_frame_rate"] == "30/1"
)
assert int(video["nb_frames"]) == ref["total"] and 26 < float(video["duration"]) < 85
assert [c["tags"]["title"] for c in res["chapters"]] == ref["chapters"]
reader = cv.VideoCapture(str(tour))
last = None
diffs = []
n = 0
motions = {}
stills = root / "Saved/Lab/Previews"
proofs = []
for j, (title, x, y) in enumerate(ref["intervals"]):
    assert abs(float(res["chapters"][j]["start_time"]) - x / 30) < 0.0011
    assert abs(float(res["chapters"][j]["end_time"]) - y / 30) < 0.0011
    if j == 1:
        proofs.extend(x + 53 + 90 * i for i in range(5))
    elif j == 2:
        proofs.extend(x + k for k in (68, 109, 161))
    elif j == 3:
        proofs.extend(x + k for k in (36, 90, 128, 157))
    elif j == 6:
        proofs.extend(x + 27 + 42 * i for i in range(4))
    elif j == 8:
        proofs.extend(x + k for k in (9, 63, 121, 145))
    elif j in (9, 10):
        proofs.extend([x + 26, x + 78])
    elif title == "Photo lighting":
        proofs.extend(x + k for k in (18, 54, 90))
    elif j in (4, 7, 13):
        proofs.extend([x + (y - x) // 4, y - 31])
    else:
        proofs.append((x + y) // 2)
errors = []
while True:
    ok, a = reader.read()
    if not ok:
        break
    v = cv.resize(a, (180, 100), interpolation=cv.INTER_AREA)
    gray = cv.cvtColor(v, cv.COLOR_BGR2GRAY)
    assert np.std(gray) > 11 and np.mean(gray) > 17, (n, gray.mean(), gray.std())
    check_ink(a, n, ref["intervals"][-1][1])
    if n in proofs:
        check = cv.imread(str(stills / f"Tour{n:04d}.jpg"))
        assert check is not None and check.shape == a.shape
        # Compare luminance to the pre-encode storyboard. BT.709/601 decoder differences are allowed.
        error = float(
            cv.absdiff(cv.cvtColor(check, cv.COLOR_BGR2GRAY), cv.cvtColor(a, cv.COLOR_BGR2GRAY)).mean()
        )
        assert error < 4.0, (n, error)
        errors.append(error)
    if last is not None:
        diffs.append(float(cv.absdiff(last, v).mean()))
    last = v
    n += 1
assert n == ref["total"]
reader.release()
assert len(errors) == len(proofs) == 36
print("Source frame checks:", len(errors), "maximum mean luma difference", round(max(errors), 3))
for title, a, b in ref["intervals"]:
    d = diffs[a : b - 1]
    assert len(d) > 15 and np.max(d) > 0.5 and np.mean(d) > 0.17, (title, np.mean(d))
    motions[title] = round(float(np.mean(d)), 2)
print("PASS: decoded", n, "frames,", video["duration"], "seconds,", ref["chapters"], motions)
