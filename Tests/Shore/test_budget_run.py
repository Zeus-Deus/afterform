"""Check real no-readback timing samples. GPU timings are optional under Shipping on some RHIs."""

from pathlib import Path
import sys, json, numpy as np

for path in sys.argv[1:]:
    p = Path(path)
    s = json.loads((p / "report.json").read_text())
    assert s["shore"] and s["frames"] > 30
    assert (p / "performance.csv").is_file(), "need no-readback samples, not screenshot timings"
    assert not any(p.glob("frame*png"))
    if s["shore_mode"] == 0:
        assert s["x"] >= 159 and s["elapsed_s"] > 11.5, "stop only after completing the traverse"
    assert s["elapsed_sim_s"] >= 12 and 0 < s["mesh_uploads"] <= s["frames"]
    if s["quality"] == 1 and not s["reference"]:
        assert s["mesh_uploads"] <= s["elapsed_sim_s"] * 30 + 2
    a = np.genfromtxt(p / "performance.csv", names=True, delimiter=",")
    assert len(a) == s["frames"] == s["frame_samples"]
    assert (a["frame"] == np.arange(len(a))).all() and np.isfinite(a.view(float)).all()
    assert all(
        a[k].min() >= 0 and a[k].max() > 0 for k in ("layers_ms", "draw_ms", "wall_ms", "resident_mib")
    )
    assert abs(a["wall_ms"].sum() / 1000.0 - s["elapsed_s"]) < 0.001
    if s["reference"] or s["quality"] == 0:
        assert not a["fabric_steps"].any() and not a["guide_steps"].any() and not a["wake_steps"].any()
    elif s["shore_mode"] == 0:
        # A stripped run should show zero work in every omitted layer, not pretend the wake ran.
        for bit, field in ((1, "fabric_steps"), (2, "guide_steps"), (4, "wake_steps")):
            enabled = bool(s["mask"] & bit) and (field != "guide_steps" or s["guides"] > 0)
            if enabled:
                assert a[field][-1] > 0 and np.diff(a[field]).min() >= 0, (p, field)
            else:
                assert not a[field].any(), (p, "disabled layer did work", field)
    print(
        p.name,
        s["frames"],
        "frames",
        s["fps_average"],
        "fps",
        s["median_ms"],
        "ms, p95",
        s["p95_ms"],
        "layer/draw/gpu/RSS medians",
        *[round(float(np.median(a[k])), 3) for k in ("layers_ms", "draw_ms", "gpu_ms", "resident_mib")],
    )
