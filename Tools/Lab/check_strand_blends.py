"""Reopen the authored native curves, verify coordinate mapping and width against the actual ABC."""

from pathlib import Path
import bpy as b, numpy as np

R = Path(__file__).resolve().parents[2]
for who in ("Mira", "Theo"):
    dest = R / "SourceArt/Groom" / ("GR_" + who)
    b.ops.wm.open_mainfile(filepath=str(dest.with_suffix(".blend")))
    (o,) = list(b.context.scene.objects)
    assert o.type == "CURVES" and o.name == "GR_" + who
    c = o.data
    count = len(c.curves)
    assert count > 26000
    assert len(c.points) == count * 20
    px = np.empty((len(c.points), 3), "f")
    c.position_data.foreach_get("vector", px.ravel())
    px = px.reshape((count, 20, 3))
    rad = np.empty(len(c.points), "f")
    c.attributes["radius"].data.foreach_get("value", rad)
    rad = rad.reshape((count, 20))
    assert np.isfinite(px).all() and np.isfinite(rad).all() and np.min(rad) > 0.0
    raw = dest.with_suffix(".abc").read_bytes()
    assert raw.startswith(b"Ogawa") and b"AbcGeom_Curve_v2" in raw
    for k in range(0, count, 4281):
        assert (px[k] * [1, -1, 1]).astype("<f").tobytes() in raw
        assert (rad[k] * 2).astype("<f").tobytes() in raw
    assert np.all(rad[:, -1] < rad[:, 4] * 0.55)
    assert len(c.materials) == 1 and len(c.materials[0].node_tree.nodes) > 0
    assert px[:, :, 2].min() > 148.0 and px[:, :, 2].max() < 187.0
    print("PASS: independent curve file", who, count, "strands, Alembic rest coordinates and widths")
