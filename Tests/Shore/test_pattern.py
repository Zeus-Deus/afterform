"""Validate the rest pose, seam continuity and skin weights independent from the exporter."""

from pathlib import Path
import struct, numpy as np

root = Path(__file__).resolve().parents[2]
for who in ("Mira", "Theo"):
    f = root / "Content/Motion" / (who + ".afw")
    assert f.is_file(), f"Missing a separate tailored layer for {who}"
    with f.open("rb") as s:
        magic, n, m, k, b = struct.unpack("<4s4I", s.read(20))
        assert magic == b"AFW1" and 800 < n < 4000 and m % 3 == 0
        bones = [s.read(32).rstrip(b"\0") for _ in range(b)]
        assert b"chest" in bones and b"pelvis" in bones
        a = np.fromfile(
            s,
            dtype=[
                ("point", "<f4", 3),
                ("normal", "<f4", 3),
                ("uv", "<f4", 2),
                ("pin", "<f4"),
                ("leash", "<f4"),
                ("gap", "<f4"),
                ("region", "<i4"),
                ("joints", "u1", 4),
                ("weights", "<f4", 4),
            ],
            count=n,
        )
        t = np.fromfile(s, "<u4", m).reshape(-1, 3)
        q = np.fromfile(s, "<u4", k * 2).reshape(-1, 2)
        assert not s.read(1)
    assert k >= 22 and len(set(q.flatten())) == k * 2 and len(set(t.flatten())) == n and t.max() < n
    # A shoulder opening should not turn into a hook at the armpit. Compare
    # each side's depth along the nine yoke rows, before pose and simulation.
    for u in (12 / 64, 20 / 64, 44 / 64, 52 / 64):
        pick = (
            (np.abs(a["uv"][:, 0] - u) < 1.0e-6) & (a["uv"][:, 1] >= 0) & (a["uv"][:, 1] <= 9 / 28 + 1.0e-5)
        )
        yoke = a["point"][pick][:10, 1]
        assert len(yoke) == 10
        assert np.max(np.abs(np.diff(yoke, n=2))) < 3.1, (who, u, yoke)
    assert np.min(a["uv"]) >= 0 and np.max(a["uv"]) <= 1, "shoulder bridge incorrectly wraps to the hem"
    side = f.with_suffix(".afu")
    assert side.is_file(), "need UV islands isolating the shoulder bridges"
    data = side.read_bytes()
    assert struct.unpack_from("<4sI", data) == (b"AFU1", m)
    corner = np.frombuffer(data, "<f4", offset=8).reshape(-1, 3, 2)
    assert np.all((corner >= 0) & (corner <= 1))
    assert np.abs(np.diff(corner, axis=1)).max() < 0.09, "bridge stretches across the atlas"
    assert a["pin"].max() == 1 and a["pin"].min() == 0 and a["joints"].max() < b
    assert np.abs(a["weights"].sum(1) - 1).max() < 1.0e-5 and (a["weights"] >= 0).all()
    v = a["point"]
    assert np.isfinite(v).all() and np.abs(np.linalg.norm(a["normal"], axis=1) - 1).max() < 0.01
    seam = v[q]
    assert (np.diff(seam[:, 0, 2]) < 0).all()
    assert np.linalg.norm(seam[:, 0] - seam[:, 1], axis=1).max() < 0.36
    edges = np.sort(np.vstack([t[:, [i, (i + 1) % 3]] for i in range(3)]), axis=1)
    e, c = np.unique(edges, axis=0, return_counts=True)
    assert c.max() == 2
    r = np.linalg.norm(v[e[:, 1]] - v[e[:, 0]], axis=1)
    assert r.min() > 0.10 and r.max() < 9.0, (r.min(), r.max())
    tri = v[t]
    ar = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1) / 2
    assert ar.min() > 0.045, ar.min()
    print(
        who,
        n,
        len(t),
        k,
        "sewn pairs; edge cm",
        r.min(),
        r.max(),
        "total cm2",
        ar.sum(),
        "fixed",
        sum(a["pin"] == 1),
    )
