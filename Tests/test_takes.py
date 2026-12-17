"""Validate frame continuity and actual gameplay instrument readings, not wall-clock throughput."""

from pathlib import Path
import sys, json, math


def verify(mode, path):
    p = Path(path)
    report = json.loads((p / "report.json").read_text())
    print(mode, p, report, flush=True)
    frames = report["frames"]
    assert frames > 0 and all(math.isfinite(x) for x in report.values() if isinstance(x, float))
    assert 0 <= report["peak_cm"] <= 4.23
    assert report["bindings_ok"] and report["support_residual_cm"] < 0.0001
    if mode == "perf":
        assert (
            report["frame_samples"] == frames
            and report["fps_average"] > 0
            and report["median_ms"] <= report["p95_ms"] <= report["p99_ms"]
        )
        assert not list(p.glob("frame*.png"))
        return
    assert [f.name for f in sorted(p.glob("frame*.png"))] == ["frame%05d.png" % i for i in range(frames)]
    if mode == "touch":
        assert report["athletes"] == 3
        assert report["contacts"] == 8, "two impacts, a sustained push and a grab per athlete"
        assert (
            report["contact_types"] == 31
            and report["posture_cm"] > 0.25
            and report["regions"].bit_count() >= 4
        )
        assert 1 < report["max_local_cm"] <= 6.251 and report["released_cm"] > 0.3
    elif mode == "kits":
        assert report["athletes"] == 3 and report["kits"] == 255
    elif mode == "rooms":
        assert report["athletes"] == 3 and report["kits"] == 255 and report["locations"] == 15
    elif mode == "walk":
        assert report["athletes"] == 3 and report["modes"] == 15
        assert (
            report["speed_cm_s"] > 180
            and report["jump_cm"] > 17
            and math.hypot(report["x"], report["y"]) > 70
        )
    elif mode == "off":
        assert report["peak_cm"] == 0
    elif mode == "on":
        assert report["peak_cm"] > 0.08
    else:
        raise ValueError(mode)
    print("PASS", mode, p.name)


if __name__ == "__main__":
    verify(*sys.argv[1:])
