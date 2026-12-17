"""Repeat intermittent loads on the same actor. A repeated click is not an accidental extra input."""

from pathlib import Path
import sys, csv

root = Path(sys.argv[1])
file = sorted((root / "instance/Saved/Measurements").glob("*.csv"))[-1]
rows = list(csv.DictReader(file.open()))
for tool in ("slap", "punch", "tap", "push"):
    data = [r for r in rows if r["tool"] == tool]
    ids = sorted({int(r["contact_id"]) for r in data})
    assert len(ids) == 2, (tool, ids)
    a, b = ([r for r in data if int(r["contact_id"]) == i] for i in ids)
    peaks = [max(float(r["distance_cm"]) for r in x) * 10 for x in (a, b)]
    assert peaks[0] > 0.4 and abs(peaks[0] - peaks[1]) < 0.43, (tool, peaks)
    assert len({r["anchor_tri"] for r in data}) == 1
    assert {int(r["repeat_of"]) for r in b} == {ids[0]}
    print(tool, "first vs repeated", peaks)
print("PASS: repeat tap, pressure, slap and punch")
