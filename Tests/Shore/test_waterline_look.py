"""A regression guard for the tracking lens: sights at the athlete must clear both stair rails."""

from pathlib import Path
import sys, csv

p = Path(sys.argv[1])
r = list(csv.DictReader((p / "layers.csv").open()))
assert r and "camera_x" in r[0], "need captured lens telemetry, not a screenshot alone"
worst = 1000
for sample in r:
    v = lambda k: float(sample[k])
    # Rays from shoulders, abdomen and knees toward the camera. Include 3 cm for the chrome tubing.
    for z in [53, 96, 124, 145]:
        startZ = v("root_z") + z
        if startZ < -18:
            continue
        for lateral in (-28.0, 28.0):
            x, y = v("root_x"), v("root_y") + lateral
            dx = v("camera_x") - x
            dy = v("camera_y") - y
            for i in range(50):
                t = i / 49.0
                ax = x + dx * t
                ay = y + dy * t
                az = startZ + (v("camera_z") - startZ) * t
                if -320 < ax < 95 and az < 92 + min(0, ax) * 0.52:
                    worst = min(worst, 95 - abs(ay))
assert worst > 3.1, ("tracking shot intersects handrail envelope", worst)
print("PASS tracking shot, minimum inside margin to rail centre %.2f cm" % worst)
