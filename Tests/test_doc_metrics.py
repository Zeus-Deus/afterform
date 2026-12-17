"""Prevent stale mouse experiment numbers when making an independent capture on another host."""

from pathlib import Path
import sys, json, re

root = Path(__file__).resolve().parents[1]
path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else root / "Docs"
doc = (path / "Validation.md").read_text()
live = json.loads((path / "Validation/Live.json").read_bytes())
assert f"{live['held_samples']} held samples" in doc, "Stale number of samples in the live comparison"
for q, label in zip(live["contacts"], ("Original", "Enter repeat"), strict=True):
    row = f"| {label} | {q['firmness']} | {q['peak_mm']:.1f} mm | {q['below_mm_ms']} ms |"
    assert row in doc, f"Live contact table differs from measured data: {row}"
assert "Validation/TheoRim.json" in doc and "Validation/MiraWindow.json" in doc
assert "Images/Afterform-Photo.jpg" in doc and "test_return_hud.py" in doc
print("PASS: input samples, both live peaks and threshold times, lighting and HUD evidence links")
