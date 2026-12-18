"""Prove the add-on conversion, not the bundled sample, was simulated in Unreal."""

from pathlib import Path
import sys, json, struct, csv

source, take = map(Path, sys.argv[1:])
m = json.loads((take / "report.json").read_text())
assert m["artist_pattern"] and m.get("pattern_name") == "Crew", "Wrong source pattern"
data = (source / "Crew.afw").read_bytes()
assert data != (Path(__file__).resolve().parents[2] / "Content/Motion/TideCape.afw").read_bytes()
magic, n, indices, pairs, bones = struct.unpack_from("<4s4I", data)
assert n == m["particles"] == 931 and m["pattern_bones"] == bones == 2 and m["draw_vertices"] > n
assert pairs == 19 and indices == 5184 and magic == b"AFW1"
with (take / "layers.csv").open() as f:
    rows = list(csv.DictReader(f))
closed = [int(r["closed"]) for r in rows]
gap = [float(r["opening_cm"]) for r in rows]
assert (
    m["frames"] == len(rows) > 50
    and closed[0] == pairs
    and min(closed) == 0
    and gap[0] < 0.75
    and max(gap) > 3.5
)
assert int(rows[-1]["cloth_steps"]) > 120
if m["closure"] == 0:
    assert closed[-1] == pairs and gap[-1] < 0.9
elif m["closure"] == 1:
    assert m["cord_crossings"] == 0 and m["cord_tests"] == 22 * len(rows)
else:
    assert len(set(closed)) > 6 and all(a >= b for a, b in zip(closed, closed[1:]))
print(
    "PASS Unreal editor-game inputs from real Blender add-on, distinct Crew pattern",
    m["closure"],
    max(closed),
    min(closed),
    closed[-1],
    max(gap),
)
