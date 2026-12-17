"""Assess the eye-height camera, a real user return and UI-free portraits via X input."""

from pathlib import Path
import sys
import cv2 as cv
import numpy as np

R = Path(sys.argv[1])
load = lambda name: cv.imread(str(R / (name + ".png")))
wide, head, back, button, man, side, returned, pair = map(
    load,
    [
        "wholeBody",
        "headMira",
        "wideAgain",
        "headButton",
        "headTheo",
        "profileTheo",
        "fullTheo",
        "comparisonFromHead",
    ],
)


def diff(a, b):
    return float(np.mean(cv.absdiff(a, b)[85:710, 417:1120]))


assert diff(wide, head) > 29.0, "No headshot on F8"
print(
    "Mira return, button parity, profile and return differences",
    np.round([diff(wide, back), diff(head, button), diff(man, side), diff(man, returned)], 2),
)
assert (
    diff(wide, back) < 4.0 and diff(head, button) < 4.0 and diff(man, side) > 18 and diff(man, returned) > 29
)
assert diff(pair, returned) > 10
photos = sorted((R / "instance/Saved/Stills").glob("*.png"))
assert len(photos) == 2
for name, img, photo in zip(("Mira", "Theo"), (head, man), photos):
    frame = cv.imread(str(photo))
    assert frame.shape == (810, 1440, 3)
    assert np.mean(cv.absdiff(img, frame)[160:590, 50:301]) > 8
    b, g, r = img.astype("i").transpose(2, 0, 1)
    skin = (r > 85) & (r > g + 18) & (g > b + 3) & (r > b + 28)
    hd = skin[92:493, 523:990]
    cover = hd.mean()
    print(name, "visible face skin fraction", round(cover, 3))
    assert 0.155 < cover < 0.85
    assert skin[140:424, 710:825].mean() > 0.55
    # The upper margin must contain backdrop and no cropped forehead.
    assert skin[0:30, 561:971].mean() < 0.015
print("PASS: front and profile close-up, room switch and UI-free stills, F8 and button, X return and compare")
