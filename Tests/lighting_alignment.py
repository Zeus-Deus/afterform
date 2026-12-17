"""Keep the image tests for the HUD and for the framed athlete independent."""

import cv2 as cv
import numpy as np

# LabHUD draws separate Outfit, Contact and Location panels. At 1440 × 810
# their vertical spacing exposes two strips of the relit room, not buttons.
WIDGETS = (np.s_[284:383, 1200:1402], np.s_[393:556, 1200:1402], np.s_[567:670, 1200:1402])
BACKDROP = (np.s_[383:393, 1200:1402], np.s_[556:567, 1200:1402])


def fixed_controls(before, after):
    assert before.shape == after.shape == (810, 1440, 3)
    for roi in WIDGETS:
        delta = np.abs(before[roi].astype("f") - after[roi])
        # Allow small shifts in the translucent panel background, not a
        # changed button, a missing glyph or motion of the panel itself.
        assert delta.mean() < 1.5 and np.max(delta) < 20, (roi, delta.mean(), delta.max())


def fixed_projection(before, after):
    """Detect motion of the paused subject independently of changing illumination."""

    def contrast(frame):
        grey = cv.cvtColor(frame.astype("f"), cv.COLOR_RGB2GRAY)
        high = grey - cv.GaussianBlur(grey, (0, 0), 3)
        return np.clip(high + 128, 0, 255).astype("uint8")

    a, b = contrast(before), contrast(after)
    mask = np.zeros_like(a)
    mask[90:695, 624:895] = 255
    points = cv.goodFeaturesToTrack(a, 140, 0.01, 8, mask=mask)
    assert points is not None and len(points) >= 70
    target, status, _ = cv.calcOpticalFlowPyrLK(a, b, points, None, winSize=(23, 23), maxLevel=1)
    delta = (target - points)[status.ravel().astype(bool), 0]
    assert len(delta) >= 0.9 * len(points)
    shift = np.linalg.norm(np.median(delta, axis=0))
    spread = np.percentile(np.linalg.norm(delta, axis=1), 75)
    assert shift < 0.5 and spread < 1.4, (shift, spread)
    return len(delta), round(float(shift), 3), round(float(spread), 3)
