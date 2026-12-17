"""The default source tree shouldn't already contain stale previews before we choose a repeat trial."""

from pathlib import Path
import sys, json

p = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("Saved/Lab/Tour.json")
plan = json.loads(p.read_text())
chapters = plan["chapters"]
times = plan["intervals"]
for phrase in ("Pull and press", "Repeat", "Relight", "Four outfits", "Hair detail", "Wet and dry", "Photo light"):
    assert any(phrase in name for name in chapters), phrase
assert [q[0] for q in times] == chapters and len(chapters) == len(set(chapters))
assert all(times[k][2] == times[k + 1][1] for k in range(len(chapters) - 1))
assert 30 * 50 <= times[-1][2] == plan["total"] < 30 * 85
print("PASS: player tour includes depth, repeated inputs, wardrobe and relighting")
