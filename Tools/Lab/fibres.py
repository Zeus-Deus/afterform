"""Draw brow fibres in the actual UV arches and optically balance the cutout eye layers.
Rebuilds from the MPFB maps, never reapplies a colour transform to its own output.
"""

from pathlib import Path
from PIL import Image
import cv2 as cv
import numpy as np
from scipy.ndimage import gaussian_filter1d

R = Path(__file__).resolve().parents[2]
dest = R / "SourceArt/Lab/Maps"
D = R / "Saved/Lab/MPFB/extensions/.user/user_default/mpfb/data"


def img(path):
    return np.array(Image.open(D / path).convert("RGBA"))


def save(n, k, x):
    Image.fromarray(np.uint8(np.round(x).clip(0, 255))).save(dest / (n + "_" + k + ".png"))


def smooth(a, b, t):
    q = np.clip((t - a) / (b - a), 0, 1)
    return q * q * (3 - 2 * q)


def eyes(n):
    female = n == "Mira"
    a = img("eyes/materials/" + ("grey" if female else "brown") + "_eye.png")
    h, w = a.shape[:2]
    y, x = np.mgrid[:h, :w].astype("f")
    out = a[:, :, :3].astype("f")
    # The source already has a pupil and radial colour detail. Keep the two-layer eye UV cutout unchanged.
    for cx, cy in [(724.0, 303.0), (300.0, 719.0)]:
        u = x - cx
        v = y - cy
        r = np.hypot(u, v)
        radial = np.arctan2(v, u)
        dilate = 1.0 + (0.085 if female else 0.055) * smooth(175, 106, r)
        z = cv.remap(
            a[:, :, :3].astype("f"),
            x + u * (dilate - 1),
            y + v * (dilate - 1),
            cv.INTER_CUBIC,
            borderMode=cv.BORDER_REFLECT_101,
        )
        # Scleral taper and subtle upper eyelid shade, keeping the whites off neutral grey.
        sclera = z * np.array([1.0, 0.945, 0.907])
        shadow = (1.0 - 0.24 * smooth(-9, -115, v)) * (1.0 - 0.19 * smooth(128, 235, r))
        sclera = sclera * shadow[:, :, None]
        d = r * dilate
        g = z.mean(2)
        grain = (
            3 * np.sin(104 * radial + np.sin(0.12 * d))
            + 4 * np.sin(79 * radial + 0.025 * d)
            + 3 * np.sin(237 * radial - 0.04 * d)
        )
        tint = np.array([0.78, 0.885, 0.80] if female else [1.0, 0.765, 0.56])
        core = np.array([64, 63, 40] if female else [79, 52, 32])
        pigment = (np.clip((g - (123 if female else 34)) * 0.60, -37, 43) + grain)[:, :, None] + np.array(
            [81, 91, 77] if female else [78, 54, 38]
        )
        pigment = pigment * 0.76 + g[:, :, None] * tint * 0.24
        center = smooth(75, 35, d)[:, :, None]
        pigment = pigment * (1.0 - 0.59 * center) + core * 0.59 * center
        # A feathered limbal edge instead of the black ring that survives mip reduction.
        pigment *= ((1.0 - (0.285 if female else 0.35) * smooth(83, 109, d)) * (1.0 - 0.32 * smooth(0, -95, v)))[:, :, None]
        pupil = smooth(40, 34, d)[:, :, None]
        pigment = pigment * (1.0 - pupil) + pupil * np.array([9.0, 10.0, 10.0])
        iris = smooth(118, 101, d)[:, :, None]
        # Bring back a warmer iris edge; leave the central pupil dark.
        fleck = smooth(34.,56.,d)*smooth(108.,85.,d)
        pigment += fleck[:,:,None] * np.array([8.,9.,6.] if female else [17.,13.,8.])
        if not female:
            # Fibre fans in the brown iris subtend several texels at the
            # portrait mip. Cross-modulation breaks the graphic starburst.
            fan=radial+.043*np.sin(7*radial+.023*d)+.024*np.sin(17*radial-.05*d)
            streak=8.7*np.sin(36*fan)+6.4*np.sin(65*fan+.048*d)+3.6*np.cos(123*fan-.071*d)
            pigment+=fleck[:,:,None]*(np.array([10.4,8.2,5.6])+streak[:,:,None]*np.array([1.13,1.04,.84]))
        color = pigment * iris + sclera * (1.0 - iris)
        edge = smooth(265, 202, r)[:, :, None]
        out = out * (1.0 - edge) + color * edge
    save(n, "Eyes", np.dstack((out, a[:, :, 3])))


def eyebrows(n):
    female = n == "Mira"
    slot = "eyebrow006" if female else "eyebrow010"
    src = img(f"eyebrows/{slot}/{slot}.png")
    mask = src[:, :, 3]
    rng = np.random.default_rng(873 if female else 934)
    rgb = np.zeros((512, 512, 4), np.uint8)
    rgb[:, :, :3] = [71, 48, 37] if female else [61, 43, 33]
    for j, (y0, y1) in enumerate([(130, 260), (300, 444)] if female else [(216, 375), (375, 512)]):
        # Measure the actual UV centreline; preserve the fitted arc of each brow card.
        sl = mask[y0:y1].astype(float)
        x = (sl.max(0) > 27).nonzero()[0]
        ys = (sl[:, x] * np.arange(len(sl))[:, None]).sum(0) / sl[:, x].sum(0) + y0
        if j == 1:
            x = x[::-1]
            ys = ys[::-1]
        v = np.linspace(0, 1, len(x))
        cx = lambda t: x[0] + t * (float(x[-1]) - x[0])
        f = np.polynomial.Polynomial.fit(v, ys, 7)
        cy = lambda t: f(t) + (0.0 if not female else np.sin(np.pi * t) * 8.3)

        def width(t):
            return (
                (13.45 if female else 16.25)
                * (0.92 + 0.19 * np.sin(np.pi * t))
                * smooth(-0.06, 0.08, t)
                * smooth(1.055, 0.43, t) ** 0.52
            )

        # A soft root bed underneath many individually varied, tapered strokes. No solid paint silhouette.
        for k in range(163 if female else 182):
            t = rng.uniform(-0.007, 0.99)
            l = rng.uniform(0.035, 0.104)
            base = rng.normal(0.22, 0.62)
            base = np.clip(base, -0.95, 1.08)
            s = np.linspace(0, 1, 7)
            u = t + l * (s**1.5 if t < 0.24 else s)
            taper = smooth(0.3, 0, t)
            bottom = base * width(t)
            tip = bottom - rng.uniform(3, 10) - taper * 8
            extra = np.sin(s * np.pi) * rng.uniform(0.2, 4.0)
            line = (
                np.column_stack((cx(u), cy(u) + bottom * (1 - s) + tip * s - extra)).round().astype(np.int32)
            )
            shade = rng.normal(67 if female else 58, 17)
            tone = tuple(
                int(a)
                for a in np.clip(
                    [shade + 7, shade * 0.73 + 3, shade * 0.56 + 2, rng.uniform(128, 248)], 18, 255
                )
            )
            cv.polylines(rgb, [line], False, tone, 1 if k % 12 else 2, cv.LINE_AA)
    # Fine strokes alone disintegrate in the reduced texture levels. Follow the actual
    # stroke centroid in each arch, keeping the undershadow narrower than the hairs.
    for y0, y1 in ([(130,260),(300,444)] if female else [(216,375),(375,512)]):
        cut=rgb[y0:y1,:,3].astype('f')
        y=np.arange(y1-y0)[:,None]
        w=cut.sum(0)
        centre=gaussian_filter1d((cut*y).sum(0),10)/np.maximum(1,gaussian_filter1d(w,10))
        envelope=np.clip(gaussian_filter1d(w,11)/1350,0.,1.)*np.clip(gaussian_filter1d(w,4)/630,0.,1.)
        root=124.*np.exp(-.5*((y-centre)/(3.32 if female else 3.12))**2)*envelope
        rgb[y0:y1,:,3]=np.maximum(cut,root).round().astype('uint8')
        # Light passing through the spaces between fine strokes affects
        # color as well as silhouette, especially toward the outer tips.
        softness=np.clip((134.-cut)/116.,0.,1.)*(.54+.46*np.minimum(1.,np.abs((y-centre)/10.)))
        grain=cv.GaussianBlur(rng.normal(size=cut.shape).astype('f'),(0,0),1.35)
        tint=softness[:,:,None]*np.array([41.,31.,24.])+grain[:,:,None]*12
        rgb[y0:y1,:,:3]=np.clip(rgb[y0:y1,:,:3]+tint,0,255).astype('uint8')
    save(n, "Eyebrows", rgb)


def hair(n):
    f = n == "Mira"
    slot = "ponytail01" if f else "short02"
    a = img(f"hair/{slot}/{slot}_diffuse.png").astype("f")
    c = a[:, :, :3]
    c *= np.array([0.63, 0.66, 0.67] if f else [0.63, 0.60, 0.565])
    a[:, :, 3] = 255 * np.minimum(1, (a[:, :, 3] / 255) ** (1.03 if f else 1.14) * 1.02)
    g = cv.cvtColor(c, cv.COLOR_RGB2GRAY)
    hi = np.clip(g - cv.GaussianBlur(g, (0, 0), 3.7), -34, 34)
    c += (0.66 if f else 0.89) * hi[:, :, None]
    save(n, "Hair", a)
    # Directional texture from high-frequency strand structure, not the broad highlights in the source.
    h = hi + 0.35 * (g - cv.GaussianBlur(g, (0, 0), 1.2))
    dx = -cv.Sobel(h, -1, 1, 0) * 0.00245
    dy = -cv.Sobel(h, -1, 0, 1) * 0.00245
    normal = np.dstack((dx, dy, np.ones_like(h)))
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    save(n, "HairN", (normal + 1.0) * 127.5)


if __name__ == "__main__":
    for name in ["Mira", "Theo"]:
        eyes(name)
        eyebrows(name)
        hair(name)
