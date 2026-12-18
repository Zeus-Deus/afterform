"""A progressive seam failure starts at the collar and cannot self-heal."""

from pathlib import Path
import sys, csv

r = list(csv.DictReader((Path(sys.argv[1]) / "layers.csv").open()))
n = [int(i["closed"]) for i in r]
print("initial", n[0], "final", n[-1], "range", min(n), max(n), "distinct", len(set(n)))
assert n[0] == 29 and 0 <= n[-1] <= 3 and len(set(n)) > 15 and all(i >= j for i, j in zip(n, n[1:]))
assert max(float(i["opening_cm"]) for i in r) < 27
print("PASS stitch-by-stitch failure to hem, no healing")
