"""Each of the ten example panels must retain the entire floating region callout, at a legible size."""

from pathlib import Path
import sys
import cv2 as cv
import numpy as np

R = Path(sys.argv[1])
board = Path(sys.argv[2])
sheet = cv.imread(str(board))
assert sheet is not None
for k, frame in enumerate((34, 125, 218, 318, 395)):
    for i, rec in enumerate(("Glove", "TouchTools")):
        src = cv.imread(str(R / rec / f"frame{frame:05d}.png"))
        assert src is not None
        crop = src[49:809, 368:1304]
        expected = cv.resize(crop, (548, 445), interpolation=cv.INTER_AREA)
        top = 172 + k * 490
        left = 350 + i * 568
        actual = sheet[top : top + 445, left : left + 548]
        assert actual.shape == expected.shape, (
            rec,
            k,
            "Each gesture needs a complete, legible callout and full pair of frames on its own row",
        )
        delta = cv.absdiff(
            cv.cvtColor(expected, cv.COLOR_BGR2GRAY), cv.cvtColor(actual, cv.COLOR_BGR2GRAY)
        ).mean()
        assert delta < 3.5, (rec, k, delta, "Missing part of the recorded scene or its callout")
print("PASS: all ten crops match real frames, with full region label, gesture guide and paired poses")
