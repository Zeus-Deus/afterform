"""AFU1 must never silently go stale on a repeat export to the same basename."""

from pathlib import Path
import struct
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "Tools/Shore"))
from pattern import write_pattern

points = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]
vertices = [(p, (0, 0, 1), p[:2], 1, 0, 1, -1, [0] * 4, [1, 0, 0, 0]) for p in points]
indices = [0, 1, 2, 0, 2, 3]
corners = [(0, 0), (1, 0), (1, 1), (2, 0), (3, 1), (2, 1)]

with tempfile.TemporaryDirectory() as tmp:
    afw = Path(tmp) / "Panel.afw"
    afu = afw.with_suffix(".afu")
    args = afw, vertices, indices, [], ["root"]
    write_pattern(*args)
    original = afw.read_bytes()
    write_pattern(*args, corner_uvs=corners)
    expected = struct.pack("<4sI", b"AFU1", 6) + b"".join(struct.pack("<ff", *uv) for uv in corners)
    assert afw.read_bytes() == original and afu.read_bytes() == expected

    for bad in (
        corners[:-1],
        corners + [(0, 1)],
        [(float("nan"), 0)] + corners[1:],
        [(0, float("inf"))] + corners[1:],
        [(1e60, 0)] + corners[1:],
    ):
        try:
            write_pattern(*args, corner_uvs=bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Accepted invalid AFU1: {bad}")
        assert afw.read_bytes() == original and afu.read_bytes() == expected

    # Check the solver's actual links, not just index bounds. A failed plain
    # re-export must not retire the previous valid UV islands.
    for coords, faces, message in (
        (points, [0, 1, 0], "repeated"),
        (points, [0, 1, 2, 2, 1, 0], "duplicate triangle"),
        (points + [(0, 0, 1)], indices + [2, 0, 4], "non-manifold edge"),
        ([points[0], (1e-6, 0, 0), *points[2:]], indices, "too-short edge"),
        # Distinct in Python, coincident when written as AFW1 float32.
        ([(1024, 0, 0), (1024.00002, 0, 0), *points[2:]], indices, "too-short edge"),
        (points[:3] + [(1, 0, 1e-6)], indices, "bending constraint"),
    ):
        rows = [(point, *vertices[0][1:]) for point in coords]
        try:
            write_pattern(afw, rows, faces, [], ["root"])
        except ValueError as exc:
            assert message in str(exc).lower(), (message, exc)
        else:
            raise AssertionError(f"Accepted {message}: {faces}")
        assert afw.read_bytes() == original and afu.read_bytes() == expected

    write_pattern(*args)
    assert afw.read_bytes() == original and not afu.exists(), "stale AFU1 survived a plain export"
    afu.write_bytes(b"not Afterform data")
    try:
        write_pattern(*args, corner_uvs=corners)
    except ValueError:
        pass
    else:
        raise AssertionError("overwrote unrelated sidecar")
    assert afu.read_bytes() == b"not Afterform data"
    afu.write_bytes(expected)
    afw.write_bytes(b"not Afterform data")
    try:
        write_pattern(*args)
    except ValueError as exc:
        assert "unrelated .afw" in str(exc), exc
    else:
        raise AssertionError("overwrote unrelated pattern")
    assert afw.read_bytes() == b"not Afterform data" and afu.read_bytes() == expected
    source = Path(tmp) / "Source.blend"
    source.write_bytes(b"artist source file")
    try:
        write_pattern(source, *args[1:], corner_uvs=corners)
    except ValueError:
        pass
    else:
        raise AssertionError("export accepted a .blend output")
    assert source.read_bytes() == b"artist source file" and not source.with_suffix(".afu").exists()

print("PASS AFU1 validation, AFW1 byte stability, stale sidecar cleanup and collision refusal")
