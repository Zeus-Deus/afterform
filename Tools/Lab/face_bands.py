"""Transfer frequency bands of the two synthetic face studies onto the dressed mesh.
Reference images provide surface information only. Runtime lighting, eyes, hair,
gaze, silhouette, expression and motion come from the character, not the plates.
"""

from pathlib import Path
import numpy as np
import cv2 as cv
from PIL import Image
from scipy.spatial import Delaunay
import mediapipe as mp
from textiles import raster, save, dest, cache, smooth

R = Path(__file__).resolve().parents[2]
pre = R / "Saved/Lab/Previews"
archive = R / "SourceArt/FaceDetail"
V = mp.tasks.vision


def blur(a, s):
    return cv.GaussianBlur(a, (0, 0), s)


def image(path):
    return np.asarray(Image.open(path).convert("RGB")).astype("f")


def points(path):
    l = tracker.detect(mp.Image.create_from_file(str(path))).face_landmarks
    assert len(l) == 1
    p = np.array([(k.x, k.y) for k in l[0]], "f")
    assert len(p) == 478 and abs(p[33, 1] - p[263, 1]) < 0.025
    return p


def remap(img, coords, inter=cv.INTER_LINEAR):
    return cv.remap(img, coords.astype("f"), None, inter, borderMode=cv.BORDER_REFLECT_101)


def paint(name):
    female = name == "Mira"
    h = 1152
    path = archive / (name + ".png")
    src = image(path)
    photo = points(path)
    front = points(pre / (name + "_registration.png"))
    a = front[:468]
    b = photo[:468]
    keep = np.r_[np.arange(468), [468, 473]]
    # Interior landmarks. Guard the oval and eye sockets; never paint in a second pair of eyes or brows.
    a = front[keep]
    b = photo[keep]
    tri = Delaunay(a)
    yy, xx = np.mgrid[:h, :h].astype("f") / h
    coords = np.stack((xx, yy), 2).reshape(-1, 2)
    ind = tri.find_simplex(coords)
    ok = ind >= 0
    sample = coords.copy()
    mat = tri.transform[ind[ok]]
    w = np.einsum("ijk,ik->ij", mat[:, :2, :], coords[ok] - mat[:, 2, :])
    weights = np.c_[w, 1.0 - w.sum(1)]
    sample[ok] = np.einsum("ij,ijk->ik", weights, b[tri.simplices[ind[ok]]])
    sample = sample.reshape(h, h, 2)
    src = remap(src, sample * len(src), cv.INTER_CUBIC)
    mask = np.uint8(ok.reshape(h, h))
    feat = V.FaceLandmarksConnections

    def poly(layer, connections, value):
        indices = np.array(sorted({j for c in connections for j in (c.start, c.end)}))
        outline = cv.convexHull(np.int32(front[indices] * h))
        cv.fillConvexPoly(layer, outline, value)

    def poly_mask(connections, pad=8, fall=13):
        f = np.ones((h, h), np.uint8)
        poly(f, connections, 0)
        d = cv.distanceTransform(f, cv.DIST_L2, 5)
        return 1 - smooth(pad, pad + fall, d)

    eyes = poly_mask(feat.FACE_LANDMARKS_LEFT_EYE, 4, 15) + poly_mask(feat.FACE_LANDMARKS_RIGHT_EYE, 4, 15)
    brows = poly_mask(feat.FACE_LANDMARKS_LEFT_EYEBROW, 1, 16) + poly_mask(
        feat.FACE_LANDMARKS_RIGHT_EYEBROW, 1, 16
    )
    lips = poly_mask(feat.FACE_LANDMARKS_LIPS, 1, 19)
    edge = smooth(7, 72, cv.distanceTransform(mask, cv.DIST_L2, 5))
    face = edge * (1 - eyes) * (1 - 0.9 * brows) * smooth(0.199, 0.287, yy)
    # Estimate diffuse pigment under flat illumination. Chroma and microstructure survive;
    # low-frequency shadows and glossy spots are suppressed to avoid double lighting.
    anchor = np.mean(src[(abs(xx - 0.5) > 0.074) & (abs(xx - 0.5) < 0.131) & (yy > 0.552) & (yy < 0.625)], 0)
    tone = np.array([207, 154, 132] if female else [187, 124, 99], dtype="f")
    src *= np.clip(tone / anchor, 0.69, 1.38)
    seed = np.clip(np.abs(src - tone).mean(2) / 95, 0, 1)
    valid = face * (1.0 - 0.84 * seed) * (1 - lips * 0.94)
    low = blur(src * valid[:, :, None], 33) / np.maximum(0.001, blur(valid, 33)[:, :, None])
    low = np.where((blur(valid, 33) > 0.08)[:, :, None], low, tone)
    local = src - low
    sub = src - blur(src, 2.1)
    fine = blur(src, 1.65) - blur(src, 8.5)
    luma = (0.213 * local[:, :, 0] + 0.715 * local[:, :, 1] + 0.072 * local[:, :, 2])[:, :, None]
    balance = 0.91 * (local - luma) + luma * 0.79 + (low - tone) * 0.44 + sub * 0.31 + fine * 0.22
    ref = np.clip(tone + balance, [54, 26, 21], [239, 208, 187]).astype("f")
    # Build the same orthographic projection used by face_study.py, by rasterizing 3-D
    # positions into the original UV topology. Interior faces are culled against surface normals.
    a = np.load(cache / (name + "_atlas.npz"))
    d = np.load(cache / (name + "_contact.npz"))
    assert np.array_equal(a["tris"], d["triangles"])
    f = a["fields"].copy()
    f[:, :3] = d["position"]
    tmp = cache / (name + "_detail_atlas.npz")
    np.savez(tmp, uvt=a["uvt"], tris=a["tris"], fields=f)
    data, ok, dist, idx = raster(tmp)
    tmp.unlink()
    v = data[ok]
    z0 = 158.3 if female else 171.4
    span = 31.3 if female else 33.6
    x, y, z = v[:, :3].T
    u = 0.5 + x / span
    w = 0.5 - (z - z0) / span
    points2 = np.column_stack((u, w)) * h
    pos = points2[idx].astype("f")
    # Outside the finite camera gate cv.remap can wrap or reflect a feature onto a leg.
    # Reject by position before looking up imagery, then assert complete garment exclusion.
    face_gate = (w > 0.12) & (w < 0.93) & (u > 0.19) & (u < 0.81) & (z > z0 - 13.0) & (z < z0 + 12.0)
    blend = (
        remap(face, pos)
        * smooth(0.12, 0.61, -v[:, 4])[idx]
        * smooth(-8.8, -11.6, y)[idx]
        * smooth(5.0, 1.0, dist)
        * face_gate[idx]
    )
    skin = np.asarray(Image.open(dest / (name + "_Optics.png")))[:, :, 1] > 20
    assert not np.any((blend > 0.02) & ~skin), "facial pigment over a garment"
    blend *= 0.85 if female else 0.89
    blend = np.clip(blend, 0, 0.91)
    assert 14000 < np.count_nonzero(blend > 0.1) < 130000
    detail = remap(ref, pos, cv.INTER_CUBIC)
    m = blend[:, :, None]
    # The upper gate of the registered portrait fades into the ungraded colour of the
    # base mesh. Gradually match its local pigment and reduce the forehead/temple sheen.
    fhz = (z - (158.837 if female else 172.235))[idx]
    fhx = np.abs(x[idx])
    frontal = smooth(-6.7,-11.2,y[idx]) * smooth(7.7,5.25,fhx) * smooth(5.,1.,dist)
    browfade = smooth(1.47, 4.12, fhz)
    scalp = smooth(8.15 if female else 6.50,5.5 if female else 4.55,fhz)
    temple = frontal*browfade*scalp*skin
    assert not np.any((temple>.001)&~skin)
    if not female:
        # A soft, registered root bed beneath the crew cut. Use head-space rather
        # than UV distance so the temple joins up around the unwrap seam.
        from fittings import hair_edge
        dx=x[idx]
        hd=z[idx]-hair_edge(dx)
        swirl=dx+.47*hd+.07*np.sin(2.1*dx+5.0*hd)
        tufts=.059*np.sin(64.7*swirl+1.15*np.sin(22.8*swirl))+.038*np.sin(126*swirl)
        bed=.73*smooth(-.46,1.01,hd+tufts)*smooth(2.5,1.40,hd)*frontal*skin
        assert 90<np.count_nonzero(bed>.15)<32000
    mask_lip = remap(lips, pos)
    # Preserve the pore-scale variation under dynamic light, not just in albedo.
    hi = (sub.mean(2) + fine.mean(2) * 0.38).clip(-38, 38)
    field = remap(hi, pos, cv.INTER_CUBIC) * blend
    hx = -cv.Sobel(field, -1, 1, 0, ksize=3) * 0.0023
    hy = -cv.Sobel(field, -1, 0, 1, ksize=3) * 0.0023
    for kit in ["", "Short", "Race", "Swim"]:
        prefix = name + "_" + kit
        old = np.asarray(Image.open(dest / (prefix + "Base.png"))).copy()
        col = old[:, :, :3].astype("f")
        target = col * (1 - m) + m * detail
        keep = blend > 0.72
        print(
            prefix,
            "pixels",
            np.count_nonzero(keep),
            "face mean",
            np.mean(col[keep], 0).round(1),
            "->",
            np.mean(target[keep], 0).round(1),
            "delta",
            round(float(abs(target - col)[keep].mean()), 2),
        )
        assert np.allclose(target[blend == 0], col[blend == 0])
        pigment = np.array([10.3,14.7,11.8] if female else [14.4,20.8,16.3])
        target -= temple[:,:,None]*pigment
        if not female:
            shade=np.array([50.,37.,31.])+tufts[:,:,None]*85.
            target+=(np.minimum(target,shade)-target)*bed[:,:,None]
        old[:, :, :3] = np.uint8(np.clip(target, 0, 255))
        save(prefix + "Base", old)
        normal = image(dest / (prefix + "N.png")) / 127.5 - 1
        normal[:, :, 0] += hx
        normal[:, :, 1] += hy
        normal /= np.linalg.norm(normal, axis=2, keepdims=True).clip(0.01)
        save(prefix + "N", np.rint((normal + 1) * 127.5))
        rough = np.asarray(Image.open(dest / (prefix + "Rough.png"))).astype("f")
        rough += np.clip(-0.88 * field - 0.06 * mask_lip * blend * 255, -17, 18)
        rough+=temple*14.5
        # A T-zone is more reflective than lateral cheeks. Vary reflection
        # strength with the pores, rather than baking a highlight onto albedo.
        inside = frontal * smooth(-9.,-6.,fhz)*smooth(5.3,4.,fhz)*skin
        bridge = smooth(1.81,.69,fhx)*smooth(-4.4,-3.15,fhz)*smooth(1.76,.62,fhz)
        fore = smooth(.8,2.4,fhz)*smooth(4.7,3.54,fhz)*smooth(6.15,3.74,fhx)
        cheeks = smooth(1.68,3.23,fhx)*smooth(-.32,-1.62,fhz)*smooth(-6.,-4.25,fhz)
        irregular = np.clip(.52*(rough-blur(rough,1.7))+.41*field,-14.,14.)
        rough+=inside*(2.5+17.*cheeks-9.*fore-11.*bridge+.16*irregular)
        optics=np.array(Image.open(dest/(prefix+'Optics.png')))
        scatter=optics[:,:,1].astype('f')
        gloss=optics[:,:,2].astype('f')
        scatter*=(1.-inside*(.20+.046*cheeks))
        gloss+=inside*(14.*bridge+3.4*fore-9.*cheeks-2.7-1.11*irregular)
        optics[:,:,1]=np.rint(scatter).clip(0,255).astype('uint8')
        optics[:,:,2]=np.rint(gloss).clip(0,255).astype('uint8')
        save(prefix+'Optics',optics)
        if not female:
            rough+=(205.-rough)*bed
        save(prefix + "Rough", rough)
    # Modify only the small colored iris patches; preserve the authored alpha cutout.
    eye = np.array(Image.open(dest / (name + "_Eyes.png"))).astype("f")
    hy, hx = np.mgrid[:1024, :1024].astype("f")
    uv = np.stack((hx, hy), 2)
    for cx, cy in [(724, 303), (300, 719)]:
        r = np.hypot(hx - cx, hy - cy)
        s = (1 - smooth(112, 170, r)) * (0.105 if female else 0.055)
        grad = uv - np.array([cx, cy])
        q = remap(eye, uv + grad * s[:, :, None], cv.INTER_CUBIC)
        ink = 1 - smooth(96, 114, r)
        q[:, :, :3] *= 1 - ink[:, :, None] * np.array(
            [0.205, 0.184, 0.198] if female else [0.05, 0.018, 0.032]
        )
        eye = q
    save(name + "_Eyes", eye)
    save_preview = np.hstack(
        (
            image(pre / (name + "_registration.png")),
            src,
            ref * face[:, :, None] + (1 - face[:, :, None]) * 100,
        )
    )
    Image.fromarray(np.uint8(save_preview.clip(0, 255))).resize((1380, 460)).save(
        pre / (name + "-bands.jpg"), quality=94
    )


if __name__ == "__main__":
    opts = V.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(cache / "face_landmarker.task")), num_faces=1
    )
    with V.FaceLandmarker.create_from_options(opts) as tracker:
        for n in ("Mira", "Theo"):
            paint(n)
