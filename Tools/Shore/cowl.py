"""Pack the cowl study for the sample: python cowl.py RIG.npz GARMENT.bin Content/Motion/Cowl.afd

RIG holds the mannequin, its weights and the reduced tissue. GARMENT is the settled dress with its
tailored rest lengths. CowlStudy.cpp reads the result and checks every count and index again.
"""

import struct
import sys

import numpy as np

MAGIC = 0x31444641


def garment(path):
    raw = open(path, "rb").read()
    ng, nl = struct.unpack_from("<2i", raw)
    at = 8

    def take(kind, n):
        nonlocal at
        a = np.frombuffer(raw, kind, n, at)
        at += a.nbytes
        return a

    points = take("<f4", ng * 3).reshape(-1, 3)
    mass = take("<f4", ng)
    links = take(np.dtype([("a", "<u4"), ("b", "<u4"), ("full", "<f4"), ("rest", "<f4"), ("give", "<f4"), ("bend", "<f4")]), nl)
    seams = []
    for _ in range(2):
        n = int(take("<i4", 1)[0])
        seams.append(take(np.dtype([("point", "<u4"), ("face", "<i4"), ("weight", "<f4", 3)]), n))
    assert at == len(raw), "trailing garment data"
    return points, mass, links, seams


def main(rig, dress, out):
    r = np.load(rig)
    points, mass, links, seams = garment(dress)
    v, w, quads, ids, cloth = r["v"], r["w"], r["quads"], r["ids"], r["F"]
    parent, names, head = r["parent"], [str(n) for n in r["bones"]], r["head"]
    assert all(p < i for i, p in enumerate(parent)), "parents must come first"
    assert len(points) == len(r["g"]) and np.isfinite(points).all()

    # Four strongest bones per point
    best = np.argsort(-w, axis=1)[:, :4]
    amount = np.take_along_axis(w, best, 1)
    lost = 1 - amount.sum(1) / w.sum(1)
    amount = amount / amount.sum(1, keepdims=True)

    # Same triangle order as the solver scene, because the shoulder grips index into it
    tri = np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]])
    small = np.full(len(v), -1)
    small[ids] = np.arange(len(ids))
    skin = small[tri]
    skin = skin[(skin >= 0).all(1)]
    shape = r["ps"][ids].transpose(0, 2, 1)
    modes = len(r["om"])

    head_row = [MAGIC, len(parent), len(v), len(tri), len(ids), len(skin), len(points), len(cloth), len(links), modes,
                len(r["near"]), len(r["sides"])]
    with open(out, "wb") as f:
        def put(a, kind):
            f.write(np.ascontiguousarray(a, kind).tobytes())

        put(head_row, "<i4")
        for p, n, h in zip(parent, names, head):
            f.write(struct.pack("<i24s3d", int(p), n.encode()[:24], *map(float, h)))
        put(v, "<f4")
        rows = np.zeros(len(v), np.dtype([("bone", "<i4", 4), ("amount", "<f4", 4)]))
        rows["bone"], rows["amount"] = best, amount
        f.write(rows.tobytes())
        put(tri, "<i4")
        put(ids, "<i4")
        put(skin, "<u4")
        put(r["fade"][ids], "<f4")
        put(points, "<f4")
        put(mass, "<f4")
        put(r["pin"], "<f4")
        put(cloth, "<u4")
        put(links["full"], "<f4")
        for q in links:
            f.write(struct.pack("<2I2fi", q["a"], q["b"], q["rest"], q["give"], int(q["bend"])))
        for seam in seams:
            f.write(struct.pack("<i", len(seam)))
            f.write(seam.tobytes())
        put(r["near"], "<i4")
        put(r["sides"], "<i4")
        put(r["om"], "<f8")
        put(shape, "<f4")
        put(r["lin"], "<f8")
        put(r["aff"], "<f8")
        put(r["O"], "<f8")
        size = f.tell()
    print("COWL", dict(zip("joints body tris skin skin_tris cloth cloth_tris links modes neck side".split(), head_row[1:])))
    print(f"{size} bytes, weight dropped by keeping four bones: worst {lost.max():.3f}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
