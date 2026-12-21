"""Draw a diagnostic plate and short silent film from Counterflow.cpp's measured fields.

Usage: python Tests/Shore/test_counterflow.py fields.bin
       python Tools/Water/counterflow.py fields.bin output-folder
Dependencies: NumPy, OpenCV, Pillow, ffmpeg, DejaVu Sans or Adwaita Sans.
"""

import argparse
import subprocess
from functools import lru_cache
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1440, 810
PAPER = "#f4f3ec"
INK = "#14262c"
LABEL = "#466064"
TEAL = "#056d70"


@lru_cache(None)
def font(size, weight=480, mono=False):
    try:
        f = ImageFont.truetype("AdwaitaMono-Regular.ttf" if mono else "AdwaitaSans-Regular.ttf", size)
        if not mono:
            f.set_variation_by_axes([min(32, max(14, size)), weight])
        return f
    except OSError:
        return ImageFont.truetype(
            "DejaVuSans" + ("Mono" if mono else "") + ("-Bold" if weight > 590 else "") + ".ttf", size
        )


def make_field(wave, distance, points, px, py):
    # False colour: surface displacement, slopes and simulated foam. Particles track the input current.
    a = cv.resize(wave, (650, 650), interpolation=cv.INTER_CUBIC)[115:535]
    h = a[:, :, 0]
    dy, dx = np.gradient(h)
    contour = np.cos(23 * h) ** 12
    structure = np.tanh(14 * dx + 21 * dy)
    v = np.tanh(h * 2.35)
    foam = np.maximum(0, a[:, :, 2])
    gloss = np.clip(structure, 0.0, 1.0) ** 3
    col = np.stack(
        [
            20 + 17 * v + 9 * contour + 22 * structure + 65 * gloss,
            88 + 51 * v + 16 * contour + 32 * structure + 32 * gloss,
            105 + 47 * v + 16 * contour + 22 * structure + 29 * gloss,
        ],
        axis=2,
    )
    col += foam[:, :, None] * np.array([175, 155, 126], np.float32)
    col *= (1 - 0.08 * ((px / 325) ** 2 + (py / 210) ** 2))[:, :, None]
    out = np.uint8(np.clip(col, 0, 255))
    cx = (points[:, 0] + distance * 650 / 644) % 650
    cy = points[:, 1]
    for i, (u, vv) in enumerate(zip(cx, cy)):
        x, y = int(u), int(vv)
        bright = i % 7 == 0
        cv.line(
            out,
            (x - 7 if bright else x - 2, y),
            (x, y),
            (119, 186, 181) if bright else (55, 128, 134),
            1,
            cv.LINE_AA,
        )
    return out


def render(raw, out):
    out.mkdir(parents=True, exist_ok=True)
    records = np.memmap(raw, mode="r", dtype="=f4").reshape(240, 7 + 2 * 161 * 161 * 3)
    field = records[:, 7:].reshape(240, 2, 161, 161, 3)
    assert np.isfinite(records).all() and np.allclose(records[:, 0], np.arange(1, 241) / 30)
    assert np.max(field[:135, 1]) == 0 and np.max(field[:135, 0]) > 0
    cv.setNumThreads(1)
    py, px = np.mgrid[-210:210, -325:325].astype("f")
    rng = np.random.default_rng(42)
    points = rng.random((620, 2)) * np.array([650, 420])
    p = subprocess.Popen(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-n",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{W}x{H}",
            "-r",
            "30",
            "-i",
            "pipe:0",
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "15",
            "-threads",
            "4",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(out / "Counterflow.mp4"),
        ],
        stdin=subprocess.PIPE,
    )
    assert p.stdin is not None
    try:
        for k, r in enumerate(records):
            clock, flow, travel = r[:3]
            im = Image.new("RGB", (W, H), PAPER)
            d = ImageDraw.Draw(im)

            def label(x, y, t, size=21, ink=INK, weight=480, align="lm", mono=False, d=d):
                d.text((x, y), t, font=font(size, weight, mono), fill=ink, anchor=align)

            label(56, 44, "AFTERFORM   /   WATER LAB", 19, TEAL, 650, mono=True)
            label(1384, 44, "01      RELATIVE MOTION", 19, LABEL, 500, "rm", True)
            label(54, 99, "Same current, different wakes", 50, INK, 690)
            label(1384, 102, f"{flow / 100:.2f} m/s   →", 25, TEAL, 550, "rm", True)
            d.line((56, 142, 1384, 142), "#b2c7c1", 1)
            for i, (left, name) in enumerate([(56, "Held in place"), (734, "Drifting with the flow")]):
                label(left, 176, name, 27, INK, 630)
                label(left + 650, 176, f"{10 * r[3 + i]:5.1f} mm", 23, TEAL, 590, "rm", True)
                col = make_field(field[k, i], travel + 192, points, px, py)
                im.paste(Image.fromarray(col), (left, 206))
                cx = left + 325 + (travel * (650 / 644) if i else 0)
                cy = 416
                for rad, fill in [(20, "#153f4d"), (18, "#ffb351"), (14, "#f67926"), (6, "#ffe9b0")]:
                    d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill)
                d.line((left + 30, 592, left + 131, 592), "#b5e3d8", 2)
                for j in (left + 30, left + 131):
                    d.line((j, 586, j, 598), "#b5e3d8", 2)
                label(left + 144, 592, "1 m", 17, "#d7f0e4", 500)
            for x in (56, 734):
                d.line((x, 657, x + 650, 657), "#c3d0c7", 2)
                d.line((x, 657, x + 650 * (k + 1) / len(records), 657), TEAL, 3)
            caption = (
                "Two identical sections in still water."
                if k < 15
                else "Water flows past the fixed section. The other moves with it."
                if k < 135
                else "The current stops."
                if k < 150
                else "An equal impact now sends waves through both pools."
            )
            label(56, 703, caption, 29, INK, 560)
            label(1384, 703, f"{clock:05.2f} s", 24, LABEL, 500, "rm", True)
            label(
                56,
                761,
                "Peak absolute height  /  false-colour CPU fields  /  orange markers show the contact positions",
                21,
                LABEL,
                460,
            )
            if k in (47, 150, 166):
                im.save(out / f"Counterflow-{k}.png")
            p.stdin.write(im.tobytes())
    finally:
        p.stdin.close()
        if p.wait() != 0:
            raise RuntimeError("Film encoding failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    render(args.raw, args.out)
