"""Bake original integrated performance wear and detail maps at authoring time. No skin material exists below the suit."""

from pathlib import Path
import sys, os
import numpy as np
import cv2 as cv
from PIL import Image

R = Path(__file__).resolve().parents[2]
cache = R / "Saved/Lab/Cache"
dest = R / "SourceArt/Lab/Maps"
dest.mkdir(exist_ok=True)
D = Path(os.environ.get("MPFB_PROFILE", R / "Saved/Lab/MPFB")) / "extensions/.user/user_default/mpfb/data"
N = 2048


def raster(file):
    arr = np.load(file)
    uv = arr["uvt"] * np.array([N, -N], dtype="f") + np.array([-0.5, N - 0.5], dtype="f")
    lo = np.floor(uv.min(1)).astype(int)
    hi = np.ceil(uv.max(1)).astype(int)
    wh = hi - lo + 1
    count = wh[:, 0] * wh[:, 1]
    F = np.column_stack((arr["fields"], np.load(file.with_name(file.name.split("_")[0] + "_ao.npy"))))
    T = arr["tris"]
    dst = np.zeros((N, N, F.shape[1]), dtype="f")
    good = np.zeros((N, N), np.uint8)
    for i in range(0, len(count), 1000):
        n = count[i : i + 1000]
        idx = np.repeat(np.arange(len(n)) + i, n)
        k = np.arange(len(idx)) - np.repeat(np.cumsum(n) - n, n)
        x = lo[idx, 0] + (k % wh[idx, 0])
        y = lo[idx, 1] + (k // wh[idx, 0])
        a = uv[:, 0]
        v = uv[:, 1] - a
        w = uv[:, 2] - a
        dx = x - a[idx, 0]
        dy = y - a[idx, 1]
        det = (v[:, 0] * w[:, 1] - v[:, 1] * w[:, 0])[idx]
        det[np.abs(det) < 1e-8] = 1e-8
        b = (dx * w[idx, 1] - dy * w[idx, 0]) / det
        c = (v[idx, 0] * dy - v[idx, 1] * dx) / det
        ok = (b >= -0.001) & (c >= -0.001) & (b + c <= 1.001)
        x = x[ok]
        y = y[ok]
        idx = idx[ok]
        b = b[ok, None]
        c = c[ok, None]
        ii = T[idx]
        dst[y, x] = F[ii[:, 0]] * (1 - b - c) + F[ii[:, 1]] * b + F[ii[:, 2]] * c
        good[y, x] = 1
    dist, ids = cv.distanceTransformWithLabels(1 - good, cv.DIST_L2, 5, labelType=cv.DIST_LABEL_PIXEL)
    return dst, good > 0, dist, ids - 1


def save(name, img):
    Image.fromarray(np.uint8(np.clip(img, 0, 255))).save(dest / (name + ".png"), compress_level=4)


def tex(name):
    return np.array(Image.open(D / name), dtype=np.float32)


def smooth(a, b, x):
    q = np.clip((x - a) / (b - a), 0, 1)
    return q * q * (3 - 2 * q)


def bell(q):
    return np.exp(-q * q)


def line(q, w):
    return 1 - smooth(w * 0.65, w * 1.25, abs(q))


def build(name):
    f = name == "Mira"
    rng = np.random.default_rng(42 + int(f))
    data, ok, dist, ind = raster(cache / (name + "_atlas.npz"))
    print("UV coverage", name, ok.mean(), flush=True)
    X, Y, Z, nx, ny, nz, arm, leg, u, q, t, l, dx, dy, dz, collar, crevice, cavity = data[ok].T
    x = abs(X)
    foot = l
    side = np.sign(X)
    front = smooth(-0.04, -0.11, Y)
    back = smooth(0.018, 0.056, Y)
    sleeve = arm > 0.28
    top = (q > 0.164) | (sleeve)
    skin = (sleeve & (u > 0.56)) | ((collar > 0) & (x < 0.149) & (q > 1.035))
    # tonal panels, bonded seams, woven trim and folded cuffs in 3D pattern coordinates
    teal = [34, 118, 123] if f else [53, 76, 103]
    accent = [166, 246, 209] if f else [255, 170, 88]
    dark = [25, 39, 50]
    bottom = [37, 47, 63] if f else [38, 44, 55]
    A = np.empty((len(x), 3), "f")
    A[:] = bottom
    A[top] = teal
    he = np.zeros_like(x)
    rough = np.full_like(x, 178)

    def tint(mask, col, weight=1):
        a = (np.asarray(mask, dtype="f") * weight)[:, None]
        A[:] += a * (np.asarray(col, dtype="f") - A)

    def tape(d, w, mask, col, depth=0.42):
        profile = line(d, w) * mask
        tint(profile, col)
        he[:] += depth * profile
        he[:] -= 0.28 * depth * line(abs(d) - w, 0.0012) * mask

    # curved side yoke and raglan sleeve
    under = smooth(0.14, 0.37, q) * smooth(1.055, 0.90, q) * smooth(0.3, 0.05, arm)
    border = x - (0.096 + 0.039 * (q - 0.52) ** 2 + 0.018 * bell((q - 0.82) / 0.2))
    panel = smooth(-0.002, 0.002, border) * under
    tint(panel, dark, 0.58)
    tape(border, 0.0011, under, [148, 186, 188], 0.27)
    raglan = x - 0.065 - (1.14 - q) * 0.245
    rMask = top * smooth(0.77, 0.94, q) * smooth(1.23, 1.08, q)
    tint(smooth(-0.005, 0.005, raglan) * rMask, [23, 46, 57], 0.32)
    tape(raglan, 0.0018, rMask, [25, 56, 66])
    tape(raglan - 0.005, 0.00085, rMask, accent)
    sleeveC = (u - 0.56) * 0.25
    tape(sleeveC + 0.012, 0.011, sleeve, dark)
    tape(sleeveC + 0.019, 0.0016, sleeve, accent)
    collarMask = top * (x < 0.14) * (q > 1.012)
    tape(collar * 0.43 + 0.008, 0.0085, collarMask, dark)
    tape(collar * 0.43 + 0.0165, 0.0011, collarMask, accent)
    # Belt, shorts, knee articulation, sock area and fine reflective strips.
    belt = (q - 0.162) * 0.43
    tape(belt - 0.013, 0.012, ~sleeve, [29, 42, 50])
    tape(belt - 0.023, 0.0012, ~sleeve, [115, 133, 137])
    tape(belt + 0.021, 0.021, ~sleeve, [26, 34, 48])
    tape(belt + 0.034, 0.0009, ~sleeve, [75, 90, 104])
    tape(belt - 0.002, 0.001, ~sleeve, accent)
    hem = (t - 0.54) * 0.405 + 0.014 * nx * side
    sideleg = smooth(0.18, 0.75, side * nx)
    low = ~top
    shorts = (hem < 0) & low & (q < 0.085)
    tint(shorts, [34, 43, 59] if f else [40, 51, 66])
    tint(low * (1 - shorts), [43, 55, 70] if f else [34, 41, 52], 0.93)
    tape(hem, 0.006, low, [25, 37, 48])
    tape(hem + 0.009, 0.0013, low, [111, 133, 148])
    stripe = Y + 0.032 - 0.017 * np.cos((q - 0.08) * 5.5)
    tint(smooth(-0.015, 0.009, stripe) * sideleg * low, [17, 23, 37], 0.44)
    tape(stripe, 0.0026, sideleg * low * (t < 0.53), accent)
    tape(stripe + 0.005, 0.001, sideleg * low, [90, 122, 133])
    knee = (t - 1.11) * 0.4 - 0.043 * ny
    tape(knee, 0.0016, low, [24, 35, 46])
    tape(knee + 0.006, 0.0009, low, [74, 91, 104])
    tint(smooth(0.018, 0.0, abs(stripe)) * sideleg * low * (t > 0.57), teal, 0.68)
    tape(stripe, 0.0016, low * sideleg * (t > 0.59) * (l < 0.6), [165, 185, 198])
    for j in range(3):
        tape(
            (l - 0.44) * 0.35 - 0.35 * dy - j * 0.009, 0.0023, low * sideleg * (abs(dy) < 0.036), accent, 0.2
        )
    # Small inclined three-bar logotype, chest and back.
    for sx, sy, ss, mask in [(0.071, 0.925, 1, front), (0, 0.99, 0.75, back)]:
        logoX = (X - sx) * ss
        logoY = (q - sy) * 0.43 * ss
        for i in range(3):
            tape(
                logoX - 0.39 * logoY - (i - 1) * 0.0085,
                0.00245,
                mask * (np.abs(logoY) < (0.0055 + 0.002 * i)),
                [218, 246, 239] if i != 2 else accent,
                0.32,
            )
    # Fabric gathers & alternating knit. Geometry carries broad creases, map carries microstructure.
    rip = bell((q - 0.293) / 0.137) * (1 - arm) * np.sin(183 * Z + 7 * np.sin(X * 11 + Y * 15)) * 0.105
    rip += (
        0.051
        * bell((q - 0.84) / 0.245)
        * (1 - arm)
        * np.sin(185 * (x + 0.024 * np.sin(Z * 12 + Y * 27)))
        * smooth(0.048, 0.15, x)
    )
    rip += 0.045 * bell((t - 1) / 0.23) * np.sin(199 * Z + 31 * Y)
    ypixel, xpixel = np.nonzero(ok)
    knit = np.sin(xpixel * 2.7 + ypixel * 0.79) * np.cos(ypixel * 2.2)
    noise = rng.normal(size=len(A)).astype("f")
    A *= np.clip(
        (
            1
            + rip
            + 0.027 * noise
            + 0.035 * knit
            + 0.03 * np.sin(xpixel * 0.25) * np.sin(ypixel * 0.43) * panel
        )[:, None],
        0.55,
        1.34,
    )
    he += 0.72 * rip + 0.049 * knit + 0.009 * noise
    rough += noise * 4 + knit * 8
    # Only exposed hands, distal arms and head receive skin data.
    part = "female" if f else "male"
    albedo = tex(f"skins/young_caucasian_{part}/young_lightskinned_{part}_diffuse.png")
    rgba = albedo[ok].copy()
    rgba *= np.array([0.99, 0.968, 0.965] if f else [0.92, 0.885, 0.856])
    rgba += noise[:, None] * 1.3
    # Soft scalp under alpha-tested hair cards, avoiding the face.
    topz = Z.max()
    scalpdelta = topz - Z
    ns = smooth(0.043, 0.075, x)
    fc = smooth(-0.057, -0.132, Y)
    hairdepth = (
        0.113 - 0.076 * fc + 0.039 * back - 0.025 * ns if f else 0.122 - 0.07 * fc + 0.038 * back - 0.032 * ns
    )
    alpha = smooth(hairdepth + 0.008, hairdepth - 0.014, scalpdelta)
    # subtle beard shadow below jaw, leaving lips clear
    if not f:
        beard = (
            smooth(0.159, 0.211, scalpdelta)
            * smooth(0.277, 0.218, scalpdelta)
            * front
            * (0.45 + 0.55 * smooth(0.012, 0.049, x))
        )
        rgba *= 1 - beard[:, None] * (0.145 + 0.034 * noise[:, None])
    rgba = (
        rgba * (1 - alpha[:, None])
        + (np.array([50, 32, 28] if f else [39, 30, 26]) + noise[:, None] * 4.3) * alpha[:, None]
    )
    # Regional pigment, pore scale and specular response at game resolution.
    ec = 0.107 if f else 0.111
    lid = bell((x - 0.030) / 0.019) * bell((scalpdelta - ec) / 0.013) * front
    cheek = bell((x - 0.037) / 0.022) * bell((scalpdelta - 0.135) / 0.021) * front
    lip = bell((scalpdelta - (0.164 if f else 0.174)) / 0.009) * bell(x / 0.021) * front
    nose = bell(x / 0.011) * bell((scalpdelta - 0.136) / 0.029) * front
    rgba *= np.array([0.958, 0.967, 0.973])
    rgba += (cheek + 0.37 * nose)[:, None] * np.array([5, -2, -1])
    rgba += lid[:, None] * np.maximum(0, (142 - rgba)) * 0.23
    rgba += (np.clip(noise - 1.42, 0, 1.3) * cheek)[:, None] * np.array([-18, -20, -17])
    rgba += lip[:, None] * np.array([4, -3, -1])
    rgba += noise[:, None] * 1.3
    # Soft neckline occlusion, no texture reveal outside the garment pattern.
    skinrough = (
        138 - 26 * nose - 18 * lip - 12 * lid + 5 * noise - 12 * bell((scalpdelta - 0.061) / 0.019) * front
    ).clip(70, 182)
    # Counter the even matte response of the face without adding painted highlights.
    temple = bell((scalpdelta - .067) / .028) * front * (1.-ns*.84)
    face_center = smooth(.275, .145, scalpdelta) * front
    skinrough -= 9.*temple + 9.*nose + 7.*lip + 3.*cheek + 2.5*face_center
    skinheight = (
        noise * (0.011 + 0.016 * cheek + 0.025 * nose)
        + np.mean(rgba, axis=1) * 0.00115
        + 0.012 * lip * np.sin(2400 * X)
    )

    # Millimetre-scale variation: muted vascular warmth, cool chin, tiny sun spots and vertical lip ridges.
    # AO is independently ray-tested on the clothed surface, never extracted from an unrelated photograph.
    def bandnoise(size):
        return cv.resize(rng.standard_normal((size, size), dtype="f"), (N, N), interpolation=cv.INTER_CUBIC)[
            ok
        ]

    mottling = bandnoise(126) * 1.3 + bandnoise(348) * 0.95 + bandnoise(51) * 0.65
    face = smooth(0.238, 0.204, scalpdelta) * front * (1 - ns * 0.38)
    spot = bandnoise(811)
    sun = np.maximum(0, (spot - 1.96)) * smooth(0.24, 0.73, cheek + 0.68 * nose)
    rgba += mottling[:, None] * np.array([2.35, 0.61, 0.32]) * (0.61 + 0.56 * face[:, None])
    rgba -= sun[:, None] * np.array([20, 34, 32])
    relief = np.clip(0.76 * crevice + 0.42 * cavity, 0, 0.85)
    rgba *= np.clip(1.0 - relief[:, None] * np.array([0.22, 0.31, 0.38]), 0.66, 1.0)
    rgba += (
        np.array([-2.4, -5.7, -5.4]) * lip[:, None]
        + np.array([2.4, -1.7, -1.6]) * (nose + cheek * 0.85)[:, None]
    )
    if f:
        lash = smooth(0.041, 0.032, abs(x - 0.032)) * bell((scalpdelta - 0.105) / 0.006) * front
        rgba *= 1.0 + 0.048 * lash[:, None]
    skinrough = (skinrough - 4 * cheek + 10 * relief + 5 * spot + 5 * mottling).clip(72, 174)
    skinheight += (
        noise * 0.018
        + mottling * 0.027
        + spot * 0.016
        + 0.055 * (np.sin(2236 * X + 5 * Y) + 0.44 * np.sin(3500 * X)) * lip
    )

    def pack(key, c, hh, rr, visible, trainers):
        c = c.copy()
        hh = hh.copy()
        rr = rr.copy()
        swim = key in ('Race','Swim','Halter')
        # Fold generators are functions of reference-space coordinates, not screen UV.
        # Asymmetric ripples originate at high-tension zones, fading into the centre panels.
        cloth = ~visible
        at_waist = ((q - .185) * .435 - .028*np.cos(13.1*X+2.6*Y) + .008*np.sin(21.3*X))
        axial = at_waist + .135*Y + side*.0037
        sidefold = smooth(.025,.118,x) * (1.-arm) * bell((q-.297)/.198)
        crease = lambda d,w: bell(d/w) - .56*bell((d+w*1.16)/(.74*w))
        ridges = sidefold*(.91*crease(axial-.015,.0056) + .66*crease(axial-.039-.07*Y,.0052)
                          + .53*crease(axial-.058+.14*X,.0045) - .23*crease(axial-.079,.004))
        armhole = (x-.126) + .18*(q-.804) + .008*np.sin(Y*24.+q*13.)
        at_shoulder = smooth(.059,.122,x)*bell((q-.827)/.169)*smooth(.69,.13,arm)
        ridges += at_shoulder*(.67*crease(armhole+.024,.0048) + .51*crease(armhole+.007,.0058)
                              + .27*crease(armhole-.019,.0039))
        knee_back = smooth(.02,.84,ny)*bell((t-1.026)/.22)*leg
        bended = (t-1.)*.39 + .15*X + .029*ny
        ridges += .55*knee_back*(crease(bended,.006)+.56*crease(bended+.017,.004))
        ridges *= np.where(cloth, .56 if swim else 1., 0.)
        weave= .64*knit+.21*noise+.15*np.sin(153.*Z-17.5*X+4*Y)
        rubber = smooth(.145,.435,hh)
        panel = smooth(.035,.145,x) * smooth(.65,.04,arm)
        # Cover the weave under elastic trims. Slightly damper specular lobe for pool fabric.
        rr += (-23 if swim else -7) - 13*rubber + 5.2*weave - 6.*panel + 8.5*ridges
        rr = np.clip(rr, 76 if swim else 99, 202)
        cloth_spec = (.326 if swim else .232) + .058*rubber + .055*weave + .025*panel
        c *= (1. + .090*ridges + .018*weave + .011*panel)[:,None]
        hh += .254*ridges + .026*weave + .061*rubber
        # Fold the edge of each opening and give its margin a small occlusion shadow.
        # Pad the topology first, then evaluate distance: avoid outlining UV island cuts.
        fabric = cloth[ind].astype('uint8')
        edge_dist = cv.distanceTransform(fabric,cv.DIST_L2,5)[ok]
        outer = cv.distanceTransform(1-fabric,cv.DIST_L2,5)[ok]
        ring = bell((edge_dist-2.8)/1.98)*cloth
        seam_ao = .175*bell((outer-.65)/2.0)*visible
        hh += .16*ring
        c *= (1.+.069*ring-.112*bell((edge_dist-.52)/.96)*cloth)[:,None]
        # Vertex shader reads this alpha as millimetres of textile, never as transparency.
        # Keep the contact proxy coincident to within three millimetres at bindings.
        lift = (.82 if swim else 1.24) + .86*ring + .73*rubber + .45*ridges + .05*weave
        lift = np.where(cloth,np.clip(lift,.39,3.10)/3.3,0.)
        c[visible] = rgba[visible]*(1.-seam_ao[visible,None])
        rr[visible] = skinrough[visible]
        hh[visible] = skinheight[visible]
        # Alpha masks only the foot inside a shoe. All swim and training garments are opaque.
        alpha2 = np.where((Z < 0.178) & trainers, 0, 255).astype("uint8")
        col = c[ind]
        height = hh[ind]
        r = rr[ind]
        col[dist > 24] = [40, 50, 62]
        height[dist > 24] = 0
        r[dist > 24] = 160
        save(name + "_" + key + "Base", np.dstack((col, alpha2[ind])))
        save(name + "_" + key + "Rough", r)
        scatter = np.where(visible, 0.62 + 0.16 * cheek + 0.12 * lip - 0.24 * relief, 0.0).clip(0, 1)
        spec = np.where(
            visible,
            0.331 + 0.084 * nose + 0.117 * lip + 0.029 * cheek + .038*temple - 0.045 * crevice,
            cloth_spec,
        )
        optics = np.column_stack(((1.0 - relief * 0.91 - seam_ao).clip(0.21, 1.0), scatter, spec, lift))
        save(name + "_" + key + "Optics", optics[ind] * 255.0)
        sx = -cv.Sobel(height, -1, 1, 0, ksize=3) * 0.255
        sy = -cv.Sobel(height, -1, 0, 1, ksize=3) * 0.255
        normal = np.stack([sx, sy, np.ones_like(sx)], axis=-1)
        normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
        save(name + "_" + key + "N", 127.5 * normal + 127.5)

    if '--halter' in sys.argv:
        from halter import sew
        assert f
        sew(X,Y,q,arm,knit,noise,pack,dest,ok,ind,smooth)
        return
    pack("", A, he, rough, skin, True)
    # Four looks share one rig, but the pattern, visible coverage, piping, logos and roughness vary.
    for key in ["Short", "Race", "Swim"]:
        shorts = key == "Short"
        race = key == "Race"
        paired = key == "Swim"
        if shorts:
            base, other, edge, trim = (
                ([163, 78, 73], [71, 35, 47], [255, 204, 154], [97, 44, 59])
                if f
                else ([39, 113, 102], [24, 46, 57], [183, 247, 193], [25, 71, 77])
            )
        elif race:
            base, other, edge, trim = (
                ([31, 54, 94], [21, 35, 58], [139, 242, 210], [26, 142, 153])
                if f
                else ([24, 71, 112], [18, 37, 66], [255, 170, 57], [49, 121, 174])
            )
        else:
            base, other, edge, trim = (
                ([22, 114, 128], [20, 70, 91], [250, 228, 183], [33, 154, 158])
                if f
                else ([121, 47, 45], [55, 38, 53], [254, 195, 102], [159, 72, 61])
            )
        # Opaque athletic vest, race one-piece, or sport bikini top. No unclothed texture is exported.
        aWidth = (0.126 if f else 0.146) - (0.015 if paired else 0.004) + 0.041 * smooth(0.98, 0.80, q)
        neck = 0.920 if paired else (0.97 if race else 0.935)
        if not f and not shorts:
            # A high-neck racing vest and a lower-cut, sleeveless practice guard.
            neck = 1.078 if race else .900
        nline = neck + 0.205 * (x / (0.085 if f else 0.097)) ** 2 - 0.036 * back
        armEdge = (x - aWidth) + 0.014 * arm
        upperLimit = np.minimum((nline - q) * 0.43, np.maximum(-armEdge, (0.845 - q) * 0.43))
        upperLimit = np.minimum(upperLimit, (0.52 - arm) * 0.15)
        lowline = (0.459 if paired else 0.355) if f else (0.137 if shorts else (0.092 if race else 0.124))
        if not f and paired:
            lowline = .255
        cropEdge = (q - lowline) * 0.43
        waist = (0.153 if shorts else (0.069 if paired else 0.126)) + 0.024 * sideleg
        shortHem = (q + (0.47 if f else 0.55)) * 0.44 - 0.010 * sideleg
        # A rounded race leg with additional seat coverage; a knee-length jammer option.
        swimHem = (
            q + 0.317 - 0.22 * smooth(0.046, 0.18, x) + 0.018 * back - 0.029 * front * smooth(0.06, 0.14, x)
        ) * 0.44
        if not f:
            swimHem = (q + 0.312 - 0.185 * smooth(0.052, 0.185, x)) * 0.44
        opening = shortHem if shorts else ((q + 0.845) * 0.43 if race and not f else swimHem)
        waistLine = (waist - q) * 0.43
        if race and f:
            covered = (upperLimit > 0) & (opening > 0) & (arm < 0.53)
            lower = q < 0.25
            cropEdge = np.ones_like(q)
        else:
            covered = ((cropEdge > 0) & (upperLimit > 0) & (arm < 0.53)) | (
                (waistLine > 0) & (opening > 0) & (arm < 0.15)
            )
            lower = waistLine > 0
        # Persist broad coverage at all sizes: the pattern deforms with the mesh.
        core = ((q > 0.52) & (q < 0.848) & (arm < 0.1) & (x < 0.138) & (Y < -0.063)) | (
            (q < 0.045) & (q > -0.255) & (x < 0.045) & (arm < 0.12)
        )
        assert np.all(covered[core]), (name, key, int(np.sum(core & ~covered)))
        A = np.full((len(x), 3), base, dtype="f")
        # Continuous colour gradient on the single-piece racing garment; no false waistband.
        if f and race:
            blend = smooth(.68,-.08,q)[:,None]
            A[:] += blend*(np.asarray(other,dtype='f')+np.array([6,9,16])-A)
        else:
            A[lower] = other
        he = noise * 0.012 + knit * 0.048
        rough = noise * 5 + knit * 6 + (164 if shorts else 137)
        sideLine = x - (0.106 if f else 0.113) - 0.018 * np.sin(7 * q + 0.34)
        if race:
            stream = np.cos(74 * X - 18 * q + 1.4 * np.sin(q * 15))
            tint(smooth(-0.02, 0.04, sideLine), trim, 0.72)
            tint(smooth(0.4, 0.98, stream) * smooth(-0.02, 0.04, sideLine), edge, 0.19)
            if f:
                tint(smooth(-0.01, 0.04, sideLine) * smooth(0.28, 0.11, q), trim, 0.55)
        else:
            tint(smooth(-0.004, 0.003, sideLine), trim, 0.65)
            tape(sideLine, 0.00135, covered, edge, 0.34)
        tape(upperLimit - 0.004, 0.0038, (q > 0.74), edge, 0.48)
        tape(upperLimit - 0.010, 0.00095, (q > 0.74), other, 0.27)
        if not (race and f):
            tape(cropEdge - 0.012, 0.011, (q > lowline) & (arm < 0.5), other, 0.51)
            tape(cropEdge - 0.0225, 0.0014, q > lowline, edge, 0.35)
            tape(waistLine - 0.012, 0.012, q < waist, trim, 0.4)
            tape(waistLine - 0.021, 0.0012, q < waist, edge, 0.35)
        tape(opening - 0.004, 0.0036, lower, edge, 0.46)
        tape(opening - 0.0085, 0.0009, lower, trim, 0.3)
        for i in range(3):
            locx = X - 0.056 - (q - 0.817) * 0.18 - (i - 1) * 0.0085
            mask = (np.abs(q - 0.817) < 0.015 + i * 0.004) * front
            tape(locx, 0.0026, mask, [231, 244, 238], 0.33)
        if not shorts:
            # Lines echo the pool lanes. The trims, elastic and torso yoke use different
            # reflectances but are always solid, even under the smallest shape preset.
            band = (q-.674)*.438 + .067*x + .018*np.sin(18.*X+.64) - .028*sideleg
            yoke = (q>.56)&(q<1.17)&(arm<.33)
            if not f and race:
                tint(smooth(-.004,.003,band)*yoke, [35,85,130], .48)
                tape(band,.0026,yoke,edge,.24)
                tape(band-.0064,.0014,yoke,other,.13)
                zip_mask = (q>.826) & (q<1.095) & (front>.65)
                tape(X,.0038,zip_mask,other,.49)
                tape(X,.0015,zip_mask,[137,155,164],.35)
                tape(X,.0031,(q>.993)&(q<1.037)&(front>.65),edge,.54)
            for stripe in range(3):
                tape(sideLine+.004*stripe+.007,.00083+(stripe*.00024),
                     lower*smooth(-.01,.035,q+.21),edge if stripe==0 else base,.27)
        seam = line(abs(sideLine) - 0.004, 0.0011) * (np.sin(1950 * Z) > 0) * 0.20
        he += seam + 0.04 * rip
        A *= np.clip((1 + 0.020 * noise + 0.038 * knit + 0.23 * rip + 0.07 * seam)[:, None], 0.65, 1.27)
        pack(key, A, he, rough, ~covered, shorts)
        print("kit", name, key, "coverage", round(float(covered.mean()), 4), flush=True)
    # Color grade accessories, keep alpha channel for UE alpha test.
    hair = "ponytail01" if f else "short02"
    h = tex(f"hair/{hair}/{hair}_diffuse.png")
    h[..., :3] *= [0.66, 0.61, 0.59] if f else [0.49, 0.485, 0.5]
    h[..., 3] = 255 * np.minimum(1, (h[..., 3] / 255) ** 0.88 * 1.07)
    save(name + "_Hair", h)
    for k, path in [
        ("Eyebrows", "eyebrow006" if f else "eyebrow010"),
        ("Eyelashes", "eyelashes02" if f else "eyelashes01"),
    ]:
        src = tex(f"{k.lower()}/{path}/{path}.png")
        src[..., :3] = np.maximum(
            src[..., :3] * 0.71, np.array([43, 31, 26] if k == "Eyebrows" else [46, 32, 28])
        )
        src[..., 3] = 255 * np.minimum(
            1,
            (src[..., 3] / 255) ** (1.05 if k == "Eyebrows" else 1.65) * (0.94 if k == "Eyebrows" else 0.74),
        )
        save(name + "_" + k, src)
    iris = "grey" if f else "brown"
    eye = tex(f"eyes/materials/{iris}_eye.png")
    eye[..., :3] *= 0.93
    uy, ux = np.mgrid[:1024, :1024].astype("f")
    for cx, cy in [(724, 303), (300, 719)]:
        rad = np.hypot(ux - cx, uy - cy)
        irisMask = smooth(117, 106, rad)
        rgb = eye[:, :, :3]
        # Preserve the source radial iris detail. Add catchlights and a deeper limbal edge.
        rgb[:] = rgb * (1 - 0.22 * bell((rad - 109) / 8)[:, :, None])
        hot = 0.74 * bell(np.hypot(ux - cx + 36, uy - cy + 43) / 14) + 0.51 * bell(
            np.hypot(ux - cx - 48, uy - cy + 39) / 7
        )
        rgb[:] = rgb + (255 - rgb) * hot[:, :, None]
    save(name + "_Eyes", eye)
    shoes = tex("clothes/shoes05/shoes05_diffuse.png")
    m = shoes[..., 1] > shoes[..., 0] * 1.09
    shoes[m, :3] = np.array(accent) * 0.83
    save(name + "_Shoes", shoes[..., :3])
    print("AF baked", name, flush=True)


def micro():
    rng = np.random.default_rng(2027)
    r = 512

    def smoothfield(scale):
        a = rng.standard_normal((r, r), dtype="f")
        a = cv.GaussianBlur(np.pad(a, 10, mode="wrap"), (0, 0), scale)[10:-10, 10:-10]
        return a / (a.std() + 1.0e-6)

    base = smoothfield(1.11)
    c = np.clip(-base - 0.76, 0, 2.7)
    h = base * 0.027 - c * 0.079 + smoothfield(1.85) * 0.035 + smoothfield(0.55) * 0.018
    x = np.roll(h, 1, 1) - np.roll(h, -1, 1)
    y = np.roll(h, 1, 0) - np.roll(h, -1, 0)
    d = np.stack((x, y, np.ones_like(h)), axis=2)
    d /= np.linalg.norm(d, axis=2, keepdims=True)
    save("WeaveSkin", 127.5 + 127.5 * d)


if __name__ == "__main__":
    if sys.argv[1:] == ['--halter']:
        build('Mira')
    else:
        micro()
        for n in sys.argv[1:] or ["Mira", "Theo"]:
            build(n)
