"""An independent, bounded height channel for knit, elastic and woven fabric. No inflated skin."""

from pathlib import Path
import numpy as np
from PIL import Image

R = Path(__file__).resolve().parents[1]
for n in ("Mira", "Theo"):
    for key in ("", "Short", "Race", "Swim"):
        name = n + "_" + key
        im = np.asarray(Image.open(R / ("SourceArt/Lab/Maps/" + name + "Optics.png")))
        assert im.shape == (2048, 2048, 4), "Missing fourth channel for fabric relief: " + name
        cloth = im[:, :, 1] == 0
        height = im[:, :, 3].astype(float) / 255.0 * 0.33
        assert np.all(height[~cloth] == 0), "Skin should not pick up a clothing offset"
        lift = height[cloth & (height > 0)]
        assert len(lift) > 110000
        assert 0.05 < float(np.median(lift)) < 0.21 and 0.16 < lift.max() < 0.328
        rim = lift > 0.145
        assert rim.sum() > 1500
        print(
            name,
            len(lift),
            "textile pixels. Median and peak lift in mm",
            np.round(np.array([np.median(lift), lift.max()]) * 10, 3),
        )
