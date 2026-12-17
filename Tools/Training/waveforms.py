"""Independent multi-axis time-domain check of the actual C++ runtime, held-out profiles only.
This exercises low-amplitude linear-response accuracy; neither impacts nor anatomical validation.
"""

from fem import ROOT, SAVE
import numpy as np
import subprocess, io, json
from scipy.signal import fftconvolve

nt = 360
hz = 120
time = np.arange(nt) / hz
window = (
    np.sin(np.minimum(time / 0.14, 1) * np.pi * 0.5) ** 2
    * np.sin(np.clip((2.29 - time) / 0.32, 0, 1) * np.pi * 0.5) ** 2
)
# One input changes direction, one mixes harmonics, one sweeps through the passband.
drive = window[:, None] * np.column_stack(
    [
        90 * np.tanh(2.4 * np.sin(2 * np.pi * 1.41 * time)),
        55 * np.sin(2 * np.pi * 3.1 * time) + 27 * np.sin(2 * np.pi * 6.2 * time + 0.53),
        100 * np.sin(2 * np.pi * (1.9 * time + 3.74 * time**2)),
    ]
)
t = (1 + np.arange(nt)) / hz
f = np.load(SAVE / "fit.npz")
data = np.load(SAVE / "tissue.npz")
sel = slice(4352, None)
x = data["x"][sel]
zeta = f["zeta"][sel]
assert len(x) == 768 and np.allclose(x, f["x"][sel])
reg = x[:, 3:].argmax(1)
damping = (zeta - 0.17 - 0.1 * x[:, 2]) / 0.47
p = np.c_[reg, x[:, :3], damping]
buf = io.StringIO()
buf.write(f"{len(p)} {nt}\n")
np.savetxt(buf, drive, fmt="%.13g")
np.savetxt(buf, p, fmt="%.13g")
compiled = subprocess.run(
    [str(SAVE / "Waveforms")], input=buf.getvalue().encode(), capture_output=True, check=True
)
actual = np.frombuffer(compiled.stdout, dtype="<f8").reshape(len(p), nt, 3)
# Build the discrete impulse response by differentiating each full modal step history.
# Convolve without recycling the recursive filter implementation from the runtime.
w = data["freq"][sel]
c = data["participation"][sel] / (w[:, None, :] ** 2)
ref = []
for i in range(0, len(p), 24):
    s = slice(i, i + 24)
    q = w[s, :, None] * t
    z = zeta[s, None, None]
    v = np.sqrt(1 - z * z)
    resp = 1.0 - np.exp(-q * z) * (np.cos(q * v) + z / v * np.sin(q * v))
    step = (c[s] @ resp).transpose(0, 2, 1)
    ref.append(fftconvolve(np.diff(step, axis=1, prepend=0.0), drive[None], axes=1)[:, :nt])
ref = np.concatenate(ref)
diff = actual - ref
rel = np.linalg.norm(diff, axis=1) / np.linalg.norm(ref, axis=1)
assert np.isfinite(rel).all()


def stats(e):
    return {
        key: float(v) for key, v in zip(["median", "p95", "p99", "max"], np.percentile(e, [50, 95, 99, 100]))
    }


report = {
    "cases": len(x),
    "sample_hz": hz,
    "frames_each": nt,
    "reference_modes": w.shape[1],
    "definition": "per-profile, per-axis temporal L2 difference divided by temporal reference L2; low amplitudes; synthetic patches, not body scans",
    "all_axes": stats(rel),
    "region": {k: stats(rel[reg == i]) for i, k in enumerate(["chest", "hip", "thigh", "arm", "abdomen"])},
    "input": {
        k: stats(rel[:, i]) for i, k in enumerate(["lateral_reversal", "normal_harmonics", "vertical_chirp"])
    },
    "max_absolute_mm": float(10 * abs(diff).max()),
    "max_after_settle_mm": float(10 * abs(actual[:, -1]).max()),
}
assert np.median(rel) < 0.03 and np.percentile(rel, 95) < 0.075
print(
    json.dumps(
        {k: report[k] for k in ("cases", "all_axes", "input", "max_absolute_mm", "max_after_settle_mm")},
        indent=2,
    )
)
(ROOT / "Tools/Training/waveforms.json").write_text(json.dumps(report, indent=2) + "\n")
