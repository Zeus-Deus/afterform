"""An eye-framing recording must aim at a nearby camera without snapping to a profile camera."""

from pathlib import Path
import sys, json, csv

root = Path(sys.argv[1])
for who in ("Mira", "Theo"):
    info = {}
    for suffix in ("Light7", "LightB24", "Light41", "Studio"):
        shot = root / (who + suffix)
        q = json.loads((shot / "report.json").read_bytes())
        rows = list(csv.DictReader((shot / "series.csv").open()))
        assert len(rows) >= 80 and all(float(t["blink"]) < 0.15 for t in rows[-20:])
        assert "lid_arc" in q and q["lid_arc"] > 0.74 and q["lid_arc"] <= 1.0, (
            "Missing or underactive neutral lid correction"
        )
        assert abs(q["eye_azimuth"]) <= 1 and abs(q["eye_elevation"]) <= 1
        info[suffix] = q["eye_azimuth"]
    print(who, info)
    assert info["LightB24"] - info["Light7"] > 0.60, "Gaze does not acquire a nearby camera"
    assert abs(info["Light41"]) < 0.5, "Eyes chase a camera far outside the natural fixation range"
print("PASS: bilateral gaze direction, orbit cut-off, relaxed lid correction")
