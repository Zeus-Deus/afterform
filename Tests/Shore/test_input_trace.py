"""Real player inputs only. Distinguish cord ends, seam opening, repair and actual cloth hold."""

from pathlib import Path
import csv, sys, math

p = Path(sys.argv[1])
files = sorted(p.glob("Waterline_*.csv"))
assert files, "E must export actual Waterline measurements"
sets = [list(csv.DictReader(f.open())) for f in files]
assert all(r and all(math.isfinite(float(x)) for row in r for x in row.values()) for r in sets)
rows = [row for r in sets for row in r]
get = lambda k: {int(i[k]) for i in rows}
modes = get("closure")
if "brief" in sys.argv:
    assert max(float(i["time_s"]) for i in rows) > 0 and max(float(i["latch_x"]) for i in rows) > 0
else:
    assert {0, 1, 2} <= modes and {1, 2, 3} <= get("quality")
    assert {1, 2, 3, 5} <= get("driver"), get("driver")
    for mode in (0, 1, 2):
        n = [int(r["closed"]) for r in rows if int(r["closure"]) == mode]
        assert 0 in n and 29 in n, (mode, sorted(set(n)))
    assert any(int(r["driver"]) == 1 and float(r["grab_delta_cm"]) > 2 for r in rows), "no free-panel grip"
    assert any(int(r["driver"]) == 3 and int(r["closed"]) == 0 and int(r["tail_side"]) >= 0 for r in rows), (
        "released cord not interactive"
    )
    assert any(int(r["quality"]) == 1 and int(r["closure"]) == 2 and int(r["closed"]) == 0 for r in rows), (
        "changing LOD repaired rupture"
    )
    assert any(int(r["closure"]) == 0 and 4 < int(r["closed"]) < 25 for r in rows), "no partial zip"
print(
    "PASS",
    len(files),
    "exports",
    len(rows),
    "samples; active closures",
    sorted(modes),
    "input tools",
    sorted(get("driver")),
)
