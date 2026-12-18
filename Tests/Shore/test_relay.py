"""Read a PlayRelay --check receipt. This is a live engine check, not an adapter unit test."""

import sys, json

assert len(sys.argv) == 2
r = json.load(open(sys.argv[1]))
assert r["engine"].startswith("Unreal 5.9") and r["game"] == "Afterform" and r["ready"] and r["ticks"] > 0
m = {a["name"]: a for a in r["actions"] if a["mechanic"] == "afterform.lab"}
assert "studio" in m and "lab_view" in m, "No lab mechanics registered in live UE session"
assert all(a["permission"] == "player" for a in m.values())
for name, values in {
    "study": ["exit", "fasteners", "hair", "pressure", "stride", "return"],
    "seam": ["zip", "tie", "tear", "pull", "reset"],
    "profile": ["lite", "balanced", "hero"],
    "pattern": ["vest", "cape"],
    "layers": [
        "animation",
        "live",
        "transmission",
        "cloth",
        "guides",
        "water",
        "tissue",
        "wind",
        "soak",
        "feedback",
        "shell",
        "debug",
    ],
    "lens": ["front", "side", "rear", "detail", "face", "follow", "surface"],
}.items():
    assert name in m and set(values) <= set(m[name].get("choices", [])), (
        name,
        "not registered with PlayRelay",
    )
print("PASS PlayRelay connected to", r["game"], r["engine"], "live ticks", r["ticks"], "actions", list(m))
