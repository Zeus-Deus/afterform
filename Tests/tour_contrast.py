"""Check caption ink independently of screenshot-to-film similarity, even after compression."""

import numpy as np


def check_ink(frame, k, last_chapter):
    h, w = frame.shape[:2]
    assert (w, h) in ((1280, 720), (1920, 1080))
    scale = h / 1080
    # Ignore the left title and right statistic. Search only for actual light
    # neutral glyphs over dark slate, not a few antialiased or saturated edges.
    regions = (
        [(520, 999, 1128, 1050)] if k < last_chapter else [(43, 987, 301, 1020), (1006, 987, 1263, 1020)]
    )
    for box in regions:
        left, top, right, bottom = (round(v * scale) for v in box)
        q = frame[top:bottom, left:right].astype(np.int16)
        readable = (q.min(2) >= 122) & (np.ptp(q, axis=2) < 70)
        assert readable.mean() > 0.019 and np.median(q) < 50, (
            "Unreadable caption",
            k,
            box,
            q.max(axis=(0, 1)).tolist(),
            float(readable.mean()),
        )
