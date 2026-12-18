"""Read both movement and garment traces, never use a render label as solver evidence."""

from pathlib import Path
import sys, json, csv, math

p = Path(sys.argv[1])
r = json.loads((p / "report.json").read_text())
assert r.get("shore") == True, "Old movement lab: no independent garment capture"
rows = list(csv.DictReader((p / "layers.csv").open()))
assert len(rows) == r["frames"], (len(rows), r["frames"])
assert all(int(x["frame"]) == j for j, x in enumerate(rows))
assert all(math.isfinite(float(x)) for row in rows for x in row.values())
col = lambda name: [float(row[name]) for row in rows]
if "reference" not in sys.argv:
    assert max(col("cloth_steps")) > 0 and max(col("hem_cm")) > 0.2
if "checkcord" in sys.argv:
    assert r.get("cord_tests") == r["frames"] * 22, "missing measured link/triangle tests"
    assert r["cord_crossings"] == 0, (p.name, r["cord_crossings"], r["cord_tests"])
    print("PASS no cord centreline crossed either panel in", r["cord_tests"], "link tests")
if "slider" in sys.argv:
    assert min(col("closed")) == 0 and max(col("closed")) > 18 and max(col("opening_cm")) > 4
if "knot" in sys.argv:
    assert min(col("closed")) == 0 and max(col("closed")) > 18 and max(col("extension_cm")) >= 12
if "tear" in sys.argv:
    n = col("closed")
    assert (
        max(n) > 18 and min(n) < max(n) - 3 and len(set(n)) > 3 and all(i >= j for i, j in zip(n, n[1:]))
    ), sorted(set(n))
print(
    "PASS",
    p.name,
    len(rows),
    {
        name: (round(min(col(name)), 3), round(max(col(name)), 3))
        for name in ["closed", "hem_cm", "opening_cm", "hair_lag_cm", "wet", "body_load"]
    },
)
