"""Check the extra live recording against its measurements and the same installed build as all other takes."""

from pathlib import Path
import hashlib, json, csv, sys

app = Path(__file__).resolve().parents[1]
docs = app / "Docs"
src = docs / "Validation"
proof = src / "Live.json"
assert proof.is_file(), "Live application data not attached to the editable release"
record = json.loads(proof.read_bytes())
movie = Path(sys.argv[1]) if len(sys.argv) > 1 else None
trace = docs / "Examples/Live.csv"
assert trace.is_file() and hashlib.file_digest(trace.open("rb"), "sha256").hexdigest() == record["series"]
assert (
    record["build"]
    == json.loads((Path(sys.argv[2]) if len(sys.argv) > 2 else src / "Capture.json").read_bytes())["build"]
)
assert len(record["markers"]) == 11 and record["fps"] == 30 and record["frame_count"] > 440
assert len(record["capture"]) == len(record["film"]) == 64
if movie:
    assert hashlib.file_digest(movie.open("rb"), "sha256").hexdigest() == record["film"]
rows = list(csv.DictReader(trace.open()))
assert len(rows) == record["samples"] <= 2400 and len(rows[0]) == 71
ids = sorted({int(r["contact_id"]) for r in rows if r["tool"] != "none"})
assert len(ids) == 2
first, second = [[r for r in rows if int(r["contact_id"]) == k] for k in ids]
assert len({r["anchor_tri"] for r in first + second}) == 1
assert {int(r["repeat_of"]) for r in second} == {ids[0]}
assert all(r["tool"] == "grab" and r["athlete"] == "Mira" for r in first + second)
held = [
    [(float(r["grip_cm"]), float(r["drag_cm"])) for r in trial if r["held"] == "1"]
    for trial in (first, second)
]
assert len(held[0]) == len(held[1]) == record["held_samples"]
assert all(abs(a - c) < 0.0002 and abs(b - d) < 0.0002 for (a, b), (c, d) in zip(*held))
for g, case in zip((first, second), record["contacts"], strict=True):
    start = next(k for k, q in enumerate(g) if q["held"] == "0")
    end = max(k for k, q in enumerate(g) if float(q["distance_cm"]) >= 0.1) + 1
    assert len(g) - end >= 12 and end > start
    assert round((float(g[end]["seconds"]) - float(g[start]["seconds"])) * 1000) == case["below_mm_ms"]
    assert round(max(float(r["distance_cm"]) for r in g) * 10, 4) == case["peak_mm"]
    assert round(100 * float(g[0]["firmness"])) == case["firmness"]
assert record["contacts"][0]["peak_mm"] > record["contacts"][1]["peak_mm"]
print("PASS: attached application trace, build identity, held input and post-release landmarks")
