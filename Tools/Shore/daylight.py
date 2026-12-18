"""Grade an outdoor sky for the hall windows. Optional authoring step, not a game dependency.
Shudu Lake, Poly Haven, CC0. Source asset credit in Docs/Credits.md.
"""

from pathlib import Path
import hashlib, urllib.request
import cv2 as cv
import numpy as np

R = Path(__file__).resolve().parents[2]
file = R / "Saved/Shore/lake.hdr"
file.parent.mkdir(exist_ok=True, parents=True)
if not file.exists():
    url = "https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/4k/shudu_lake_4k.hdr"
    data = urllib.request.urlopen(
        urllib.request.Request(url, headers={"User-Agent": "Afterform-materials/0.7"}), timeout=120
    ).read()
    assert hashlib.sha256(data).hexdigest() == "d1086c744b4c8b9afa4036fbaa6178554e8683cedcced13649e82f07e26a01a5"
    file.write_bytes(data)
assert hashlib.sha256(file.read_bytes()).hexdigest() == "d1086c744b4c8b9afa4036fbaa6178554e8683cedcced13649e82f07e26a01a5"
image = cv.imread(str(file), -1)
h, w = image.shape[:2]
image = np.roll(image, int(w * 0.05), axis=1)
image *= np.array([1.13, 1.05, 0.98], dtype="f")
# Preserve HDR headroom in the material. Remove the near-field boardwalk below the horizon.
scale = np.median(image[3 * h // 10 : 11 * h // 20])
image /= max(0.001, scale)
tex = (image / (image + 2.25)) ** (1 / 2.2)
tex[int(0.54 * h) :] = tex[int(0.54 * h) - 1]
out = R / "SourceArt/Shore/Lake.png"
assert cv.imwrite(str(out), np.uint8(255 * tex))
print(out.name, w, h, round(float(scale), 3))
