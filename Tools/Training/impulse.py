"""Independent 83.3 ms pulse on every withheld profile: native C++ against all 300 FEM modes."""

from pathlib import Path
import subprocess, io, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from fem import ROOT, SAVE

wgt = np.load(SAVE / "fit.npz")
test = np.load(SAVE / "tissue.npz")
s = slice(4352, None)
x = wgt["x"][s]
zeta = wgt["zeta"][s]
region = x[:, 3:].argmax(1)
damping = (zeta - 0.17 - 0.1 * x[:, 2]) / 0.47
p = np.c_[region, x[:, :3], damping]
buf = io.StringIO()
np.savetxt(buf, p, fmt="%.11g")
native = subprocess.run(
    [str(SAVE / "Impulse")], input=buf.getvalue(), capture_output=True, check=True, text=True
)
y = np.loadtxt(io.StringIO(native.stdout)).reshape(len(x), 180, 2)
assert len(y) == 768
w = test["freq"][s]
c = test["participation"][s, 2] / (w * w)
t = np.arange(1, 181) / 120.0


# Full undamped modal spectrum with the prescribed uniform modal damping ratio.
def step(q):
    ys = []
    for i in range(0, len(x), 32):
        b = slice(i, i + 32)
        u = w[b, :, None] * np.maximum(q, 0)[None, None, :]
        z = zeta[b, None, None]
        v = np.sqrt(1 - z * z)
        ys.append((c[b, :, None] * (1 - np.exp(-z * u) * (np.cos(u * v) + z / v * np.sin(u * v)))).sum(1))
    return np.concatenate(ys, 0)


target = -120 * (step(t) - step(t - 10 / 120))
err = np.sqrt(np.sum((y - target[:, :, None]) ** 2, 1) / np.sum(target**2, 1)[:, None])
mm = np.abs((y - target[:, :, None]) * 10)
assert np.isfinite(y).all()
assert np.percentile(err[:, 0], 95) < 0.055
assert np.median(err[:, 0]) < np.median(err[:, 1])
report = {
    "cases": len(y),
    "frames_each": len(t),
    "sample_hz": 120,
    "pulse_frames": 10,
    "acceleration_cm_s2": -120,
    "direction": "vertical",
    "reference": "300-mode synthetic linear FEM patch, identical damping, no live anatomy",
    "learned_median_relative_l2": float(np.median(err[:, 0])),
    "learned_p95_relative_l2": float(np.percentile(err[:, 0], 95)),
    "spring_median_relative_l2": float(np.median(err[:, 1])),
    "learned_absolute_max_mm": float(mm[:, :, 0].max()),
    "learned_mean_absolute_mm": float(mm[:, :, 0].mean()),
}
print(json.dumps(report, indent=2))
(ROOT / "Tools/Training/impulse.json").write_text(json.dumps(report, indent=2) + "\n")
# Pick the median-error example from held-out, underdamped patches with a legible response.
sel = np.where((region == 0) & (zeta < 0.35) & (x[:, 0] > 0.6))[0]
i = sel[np.argsort(err[sel, 0])[len(sel) // 2]]
print("example", 4352 + i, "settings", x[i, :3], zeta[i], "median error", err[i, 0])
np.savetxt(
    ROOT / "Tools/Training/trace.csv",
    np.c_[t, target[i] * 10, y[i, :, 0] * 10, y[i, :, 1] * 10],
    delimiter=",",
    header="seconds,reference_mm,neural_mm,spring_mm",
    comments="",
)
W, H = 1580, 792
bg = "#111d23"
white = "#eff6f6"
cyan = "#72dfcb"
orange = "#f4bb8a"
grey = "#aabec3"
image = Image.new("RGB", (W, H), bg)
D = ImageDraw.Draw(image)


def label(x, y, msg, size=24, color=white, bold=False):
    font = ImageFont.truetype(str(SAVE / "Inter.ttf"), size)
    font.set_variation_by_axes([16, 660 if bold else 460])
    D.text((x, y), msg, font=font, fill=color, anchor="lm")


label(60, 60, "AFTERFORM    /    RESPONSE TEST", 24, cyan, True)
label(1210, 60, "SYNTHETIC   •   120 Hz", 22, grey)
label(60, 128, "Same impulse, two solvers", 43, white, True)
label(60, 184, "Vertical travel of one held-out chest patch after an 83 ms acceleration pulse.", 24, grey)
xs = 156
xe = 1507
ys = 290
ye = 616
m = max(abs(target[i, :120] * 10))
vlim = float(np.ceil(m * 1.12 * 10) / 10)
mid = (ys + ye) / 2


def point(time, v):
    return xs + time * (xe - xs), mid - v * (ye - ys) / (2 * vlim)


D.rectangle((xs, ys, point(10 / 120, 0)[0], ye), fill="#273e46")
label(xs + 5, ys - 22, "Pulse", 19, grey)
for v in [-vlim, 0, vlim]:
    dy = point(0, v)[1]
    D.line((xs, dy, xe, dy), "#44595e", 2)
    label(48, dy, f"{v:+.1f} mm" if abs(v) > 0 else "0 mm", 18, grey)
for tic in np.arange(6) * 0.2:
    px = point(tic, 0)[0]
    D.line((px, ys, px, ye), "#32434b")
    label(px - 13, ye + 32, f"{tic:.1f} s", 19, grey)
D.line([point(0, 0)] + [point(u, v * 10) for u, v in zip(t[:120], target[i, :120])], cyan, 5, joint="curve")
for j in range(0, 120, 3):
    px, py = point(t[j], y[i, j, 0] * 10)
    D.ellipse((px - 4, py - 4, px + 4, py + 4), orange)
label(814, 244, "FEM reference", 21, cyan, True)
D.line((755, 244, 798, 244), cyan, 5)
label(1113, 244, "Unreal C++ prediction", 21, orange, True)
for k in range(4):
    D.ellipse((1044 + k * 14, 240, 1052 + k * 14, 248), orange)
D.line((59, 690, 1520, 690), "#42545a", 1)
label(60, 740, "768 unseen settings", 24, white, True)
label(430, 740, "Median waveform error  " + f"{np.median(err[:, 0]) * 100:.2f}%", 24, cyan, True)
label(1045, 740, "Not a human validation study", 22, grey)
image.save(ROOT / "Saved/Lab/Previews/Response.png")
