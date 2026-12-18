"""A cord can release at once, but inertia must limit the free panels' speed."""

from pathlib import Path
import sys, csv

rows = list(csv.DictReader((Path(sys.argv[1]) / "layers.csv").open()))
opening = [float(r["opening_cm"]) for r in rows]
t = [float(r["time_s"]) for r in rows]
closed = [int(r["closed"]) for r in rows]
speed = [(a - b) / (i - j) for a, b, i, j in zip(opening[1:], opening, t[1:], t) if i > j]
print("opening", max(opening), "max speed", max(speed))
assert closed[0] >= 20 and min(closed) == 0
assert 8 < max(opening) < 29 and max(speed) < 103, "unphysical launch of both free panels"
assert max(float(r["hem_cm"]) for r in rows) < 18, "hem curls through the garment"
assert max(opening[-7:]) - min(opening[-7:]) < 4, "run until the garment has settled"
print("PASS controlled release, hem travel and closing speed")
