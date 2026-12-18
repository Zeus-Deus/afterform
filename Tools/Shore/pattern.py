"""Portable AFW1 sewing patterns and optional AFU1 triangle-corner UVs."""

from pathlib import Path
import math, struct
from tempfile import NamedTemporaryFile


def _validate_topology(vertices, indices):
    """Mirror AFWeave::build in AFW1 centimetres, before checking derived normals."""
    if min(indices) < 0 or max(indices) >= len(vertices):
        raise ValueError("invalid index")
    # Fit sees float32 positions: a small edge can disappear on disk.
    points = []
    for point, *_ in vertices:
        if not all(map(math.isfinite, point)) or max(map(abs, point)) > 50000:
            raise ValueError("non-finite or excessive vertex")
        points.append(struct.unpack("<3f", struct.pack("<3f", *point)))
    minimum = struct.unpack("<f", struct.pack("<f", 1e-5))[0]
    edges = {}
    for start in range(0, len(indices), 3):
        a, b, c = indices[start : start + 3]
        if a == b or b == c or a == c:
            raise ValueError(f"Repair triangle {start // 3}: repeated vertex in {a}, {b}, {c}")
        for i, j, opposite in ((a, b, c), (b, c, a), (c, a, b)):
            edge = (i, j) if i < j else (j, i)
            if edge not in edges:
                if math.dist(points[i], points[j]) < minimum:
                    raise ValueError(f"Repair too-short edge {i}-{j} (minimum 0.00001 cm)")
                edges[edge] = opposite
                continue
            other = edges[edge]
            if other is None:
                raise ValueError(f"Repair non-manifold edge {i}-{j}: more than two triangles share it")
            if other == opposite:
                raise ValueError(f"Remove duplicate triangle at vertices {a}, {b}, {c}")
            if math.dist(points[other], points[opposite]) < minimum:
                raise ValueError(
                    f"Separate opposite vertices {other} and {opposite} across edge {i}-{j}: "
                    "bending constraint shorter than 0.00001 cm"
                )
            edges[edge] = None  # Any further triangle would be a third neighbour.


def _corner_stream(corners, count):
    if len(corners) != count:
        raise ValueError("AFU1 needs one UV per triangle index")
    data = bytearray(struct.pack("<4sI", b"AFU1", count))
    for u, v in corners:
        if not (math.isfinite(u) and math.isfinite(v)):
            raise ValueError("non-finite corner UV")
        try:
            data.extend(struct.pack("<ff", u, v))
        except OverflowError as exc:
            raise ValueError("corner UV out of float32 range") from exc
    return data


def _publish(path, data, uvs):
    sidecar = path.with_suffix(".afu")
    if path.suffix.lower() != ".afw" or path.is_symlink() or sidecar.is_symlink():
        raise ValueError("expected a regular .afw output and no linked sidecar")
    for dest, magic in ((path, b"AFW1"), (sidecar, b"AFU1")):
        if dest.exists():
            if not dest.is_file():
                raise ValueError(f"expected a regular file: {dest.name}")
            with dest.open("rb") as previous:
                if previous.read(4) != magic:
                    raise ValueError(f"refusing to replace an unrelated {dest.suffix} file")

    # Finish both writes before replacing either file. A subsequent continuous
    # unwrap must retire the old map even if the triangle count did not change.
    staged = {}
    try:
        for dest, payload in ((sidecar, uvs), (path, data)):
            if payload is not None:
                with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
                    staged[dest] = Path(tmp.name)
                    tmp.write(payload)
        if uvs is None:
            sidecar.unlink(missing_ok=True)
        for dest, tmp in staged.items():
            tmp.replace(dest)
    finally:
        for tmp in staged.values():
            tmp.unlink(missing_ok=True)


def write_pattern(path, vertices, indices, stitches, bones, *, corner_uvs=None):
    n = len(vertices)
    if (
        n < 3
        or n > 65535
        or not indices
        or len(indices) > 65535 * 12
        or len(indices) % 3
        or len(stitches) > n // 2
    ):
        raise ValueError("unsupported pattern dimensions")
    if not 1 <= len(bones) <= 255 or len(set(b.lower() for b in bones)) != len(bones):
        raise ValueError("expected 1–255 unique bone names")
    data = bytearray(struct.pack("<4s4I", b"AFW1", n, len(indices), len(stitches), len(bones)))
    for name in bones:
        text = name.encode("ascii")
        if not text or len(text) > 31 or not name.isprintable():
            raise ValueError("expected printable bone names of at most 31 bytes")
        data.extend(struct.pack("<32s", text))
    _validate_topology(vertices, indices)
    for point, normal, uv, pin, leash, gap, region, joints, weights in vertices:
        if not all(map(math.isfinite, (*normal, *uv, pin, leash, gap, *weights))):
            raise ValueError("non-finite or excessive vertex")
        if not (0 <= pin <= 1 and 0 <= leash <= 500 and 0 <= gap <= 100 and -1 <= region < 32):
            raise ValueError("invalid paint values")
        if (
            abs(math.hypot(*normal) - 1) > 0.01
            or min(joints) < 0
            or max(joints) >= len(bones)
            or min(weights) < 0
            or abs(sum(weights) - 1) > 0.0001
        ):
            raise ValueError("invalid rest normal or weights")
        data.extend(
            struct.pack("<11fi4B4f", *point, *normal, *uv, pin, leash, gap, region, *joints, *weights)
        )
    data.extend(struct.pack("<%dI" % len(indices), *indices))
    used = set()
    for a, b in stitches:
        if min(a, b) < 0 or max(a, b) >= n or a == b or a in used or b in used:
            raise ValueError("invalid stitch pair")
        used.update((a, b))
        data.extend(struct.pack("<II", a, b))
    uvs = None if corner_uvs is None else _corner_stream(corner_uvs, len(indices))
    _publish(Path(path), data, uvs)
