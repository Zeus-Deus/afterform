"""Trace the shipped, Blender-exported two-joint cape through the real UE player, not the sample vest."""

from pathlib import Path
import sys, struct, json, csv, math

project = Path(__file__).resolve().parents[2]
for p in map(Path, sys.argv[1:]):
    m = json.loads((p / "report.json").read_text())
    assert m.get("artist_pattern"), "The own-garment control did not load a separate pattern"
    data = (project / "Content/Motion/TideCape.afw").read_bytes()
    magic, n, count, pairs, joints = struct.unpack_from("<4s4I", data)
    assert (
        magic == b"AFW1"
        and joints == m["pattern_bones"] == 2
        and m["particles"] == n
        and m["draw_vertices"] > n
    )
    rows = list(csv.DictReader((p / "layers.csv").open()))
    assert len(rows) == m["frames"] and len(rows) > 30
    for row in rows:
        assert all(math.isfinite(float(x)) for x in row.values())
    closed = [int(r["closed"]) for r in rows]
    gap = [float(r["opening_cm"]) for r in rows]
    assert closed[0] == pairs and min(closed) == 0, (min(closed), max(closed))
    assert gap[0] < 0.6 and 2.5 < max(gap) < 33 and int(rows[-1]["cloth_steps"]) > 120, (gap[0], max(gap))
    assert max(float(r["hem_cm"]) for r in rows) > 1.0
    if m["closure"] == 0:
        assert closed[-1] == pairs and gap[-1] < 0.5
    else:
        assert closed[-1] == 0
    print(
        "PASS",
        p.name,
        "actual imported cape",
        n,
        "nodes",
        m["draw_vertices"],
        "draw vertices",
        pairs,
        "pairs, peak gap cm",
        max(gap),
    )
