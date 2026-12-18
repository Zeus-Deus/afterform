"""A recording of real X input must also show the expected live grab tools and contact travel."""

from pathlib import Path
import sys, json, csv

root = Path(sys.argv[1])
assert (root / "live.json").is_file(), "No input record from the running game"
data = json.loads((root / "live.json").read_text())
events = data["events"]
assert data["size"] == [1440, 810] and all(x["t"] < y["t"] for x, y in zip(events, events[1:]))
assert [v["label"] for v in events if v["kind"] == "down"] == ["cord", "fabric"]
assert [v["label"] for v in events if v["kind"] == "up"] == ["cord", "fabric"]
assert len(data["snaps"]) >= 4 and (root / "window.mkv").stat().st_size > 10000
files = sorted((root / "instance/Saved/Measurements").glob("Waterline_*.csv"))
assert len(files) >= 3
with files[-1].open() as f:
    rows = list(csv.DictReader(f))
assert {r["closure"] for r in rows[-10:]} == {"1"}
assert any(r["driver"] == "3" and r["closed"] == "0" and int(r["tail_side"]) >= 0 for r in rows)
assert {int(r["closed"]) for r in rows} >= {0, 29}
grab = [r for r in rows if r["driver"] == "1"]
assert len(grab) > 5 and len({r["vertex"] for r in grab}) == 1
initial = float(grab[0]["grab_delta_cm"])
peak = max(float(r["grab_delta_cm"]) for r in grab)
assert peak > initial + 2 and rows[-1]["driver"] == "0"
print(
    "PASS two live mouse grips, latch release and fabric ID",
    grab[0]["vertex"],
    "offset from guide %.2f -> %.2f cm" % (initial, peak),
)
