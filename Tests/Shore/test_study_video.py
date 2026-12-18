"""Validate frame provenance for the offline viewer, without relying on titles or the encoder."""

import csv, json, sys
from pathlib import Path
import cv2 as cv
import numpy as np

cv.setNumThreads(1)


def verify(movie, folders):
    tracks = [list(csv.DictReader((p / "layers.csv").open())) for p in folders]
    meta = [json.loads((p / "report.json").read_text()) for p in folders]
    n = len(tracks[0])
    assert all(m["frames"] == len(a) == n for m, a in zip(meta, tracks))
    assert len(tracks) in (1, 2)
    for key in ("lighting", "width", "height", "athletes", "quality", "shore_mode"):
        assert len({m[key] for m in meta}) == 1, key
    if len(tracks) == 2:
        for k in (
            "time_s",
            "head_x",
            "head_y",
            "head_z",
            "root_x",
            "root_y",
            "root_z",
            "camera_x",
            "camera_y",
            "camera_z",
            "fov_deg",
        ):
            assert all(a[k] == b[k] for a, b in zip(*tracks)), ("mismatched view or animation", k)
    assert movie.exists(), "No shipping comparison film"
    vid = cv.VideoCapture(str(movie))
    assert vid.isOpened()
    fps = round(n / float(tracks[0][-1]["time_s"]))
    assert abs(vid.get(cv.CAP_PROP_FPS) - fps) < 0.001 and vid.get(cv.CAP_PROP_FRAME_COUNT) == n
    w0, h0 = meta[0]["width"], meta[0]["height"]
    cropw = w0 if len(folders) == 1 else int(w0 * 0.552) if movie.stem == "Bring-your-own" else w0 // 2
    w, h = cropw & ~1, h0 & ~1
    x0 = (w0 - w) // 2
    maxima = [0.0] * len(folders)
    for i in range(n):
        ok, frame = vid.read()
        assert ok and frame.shape[:2] == (h + 172, 36 + len(folders) * (w + 12))
        gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
        for j, f in enumerate(folders):
            x = 24 + j * (w + 12)
            original = cv.imread(str(f / f"frame{i:05}.png"), cv.IMREAD_GRAYSCALE)
            assert original.shape == (h0, w0)
            delta = cv.absdiff(gray[88 : 88 + h, x : x + w], original[:h, x0 : x0 + w])
            maxima[j] = max(maxima[j], float(delta.mean()))
            assert delta.mean() < 4 and np.mean(delta > 40) < 0.012, (movie, i, j, delta.mean())
            assert (gray[39:82, x : x + w] > 163).sum() > 240 and (
                gray[94 + h : h + 138, x : x + w] > 160
            ).sum() > 135
    assert not vid.read()[0]
    vid.release()
    print(
        "PASS",
        movie.name,
        n,
        "frames",
        fps,
        "fps; every crop verified, worst mean luma difference",
        np.round(maxima, 3),
    )


if __name__ == "__main__":
    verify(Path(sys.argv[1]), list(map(Path, sys.argv[2:])))
