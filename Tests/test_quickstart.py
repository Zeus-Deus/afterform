"""The docs, offline guide and launch card must agree on first hover and inspection controls."""

from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
for rel in ("Docs/Manual.md", "Tools/Release/READ-ME.txt", "Tools/Release/Inspector.html.in"):
    text = (root / rel).read_text()
    plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text).replace("**", "")).lower()
    for key in (
        "0.6.1" if rel.endswith("Inspector.html.in") else "0.10.0",
        "bash play.sh",
        "f2",
        "f3",
        "f4",
        "f5",
        "f6",
        "f8",
        "f9",
        "ctrl",
        "enter",
        "wet",
        "1/30",
        "glove",
        "compact",
        "vulkan",
    ):
        assert key in plain, (rel, key)
    assert not any(
        token in plain
        for token in ("press f3 for the 3d glove", "press f3 to show the glove", "default compact view")
    ), ("Glove is the default at first hover", rel)
    assert re.search(r"(?:glove.{1,76}first launch|first launch.{1,76}glove)", plain), (rel, "default glove")
    assert not re.search(r"0\.4\.0\b", plain), rel
print("PASS: all three quick starts cover the default 3D glove, temporary hide, frame-step and wet finish")
