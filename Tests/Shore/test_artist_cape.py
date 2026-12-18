"""Generate an editable source, exercise its rig, reopen and re-export through the public CLI."""

from collections import Counter, defaultdict
import math
import os
from pathlib import Path
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "Tools/Shore"
ENV = {k: os.environ[k] for k in ("HOME", "TMPDIR", "LANG") if k in os.environ}
ENV.update(PATH="/usr/bin:/bin", ALSOFT_DRIVERS="null")


def blender(*args):
    result = subprocess.run(
        ["blender", "-b", "--factory-startup", "--python-exit-code", "1", *args],
        cwd=ROOT,
        env=ENV,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    if result.returncode:
        raise RuntimeError(result.stdout.replace(str(ROOT), ".").replace(str(Path.home()), "~"))
    for line in result.stdout.splitlines():
        if line.startswith(("Afterform:", "PASS")):
            print(line)


# Leave the chest posed for export: AFW must still get the bind mesh, not a deformed copy.
POSE = """
import bpy
from mathutils import Quaternion
cape = bpy.data.objects['TideCape']
rig = cape.find_armature()
assert rig and rig.type == 'ARMATURE'
assert set(('AF_Pin', 'AF_SeamA', 'AF_SeamB')) <= set(cape.vertex_groups.keys())
rig.pose.bones['chest'].rotation_quaternion = Quaternion((1, 0, 0), 0.3)
posed = cape.evaluated_get(bpy.context.evaluated_depsgraph_get())
assert max((a.co-b.co).length for a,b in zip(posed.data.vertices,cape.data.vertices)) > 0.02
print('PASS editable armature deforms the saved cape')
"""

with tempfile.TemporaryDirectory(prefix="Cape Round Trip ") as tmp:
    base = Path(tmp) / "Example"
    generator = TOOLS / "example_garment.py"
    assert generator.is_file(), "Missing editable cape generator"
    blender("-P", generator, "--", base)
    source = base / "TideCape.blend"
    assert source.is_file()
    payload = source.read_bytes()
    if payload[:4] == bytes.fromhex("28b52ffd"):
        payload = subprocess.check_output(["zstd", "-qcd", source])
    assert all(k not in payload for k in (b"/home/", b"/Users/", b"AppData\\Local")), (
        "saved file-browser directory in cape"
    )
    blender(
        source,
        "--python-expr",
        POSE,
        "-P",
        TOOLS / "export_garment.py",
        "--",
        "TideCape",
        base / "Repeat.afw",
    )
    for suffix in (".afw", ".afu"):
        assert source.with_suffix(suffix).read_bytes() == (base / ("Repeat" + suffix)).read_bytes()
    pattern = source.with_suffix(".afw").read_bytes()
    uv = source.with_suffix(".afu").read_bytes()

magic, n, m, k, b = struct.unpack_from("<4s4I", pattern)
assert magic == b"AFW1" and b == 2 and n > 100 and k > 5
assert [pattern[20 + 32 * i : 52 + 32 * i].rstrip(b"\0") for i in range(b)] == [b"spine", b"chest"]
start = 20 + 32 * b
end = start + 68 * n
verts = list(struct.iter_unpack("<11fi4B4f", pattern[start:end]))
assert {0.0, 1.0} <= {p[8] for p in verts} and any(0 < p[8] < 1 for p in verts)
assert all(abs(sum(p[-4:]) - 1) < 1e-5 and max(p[12:16]) < b for p in verts)
assert any(0 < p[-3] < 1 for p in verts)
indices = struct.unpack_from(f"<{m}I", pattern, end)
assert set(indices) == set(range(n))
seam = list(struct.iter_unpack("<II", pattern[end + 4 * m :]))
assert len(seam) == k and len({i for pair in seam for i in pair}) == 2 * k
assert all(verts[a][2] > verts[c][2] for (a, _), (c, _) in zip(seam, seam[1:]))
assert all(
    math.dist(verts[a][:3], verts[b][:3]) < 0.3 and verts[a][8] < 1 and verts[b][8] < 1 for a, b in seam
)
assert struct.unpack_from("<4sI", uv) == (b"AFU1", m) and len(uv) == 8 + 8 * m
islands = defaultdict(set)
for i, coord in zip(indices, struct.iter_unpack("<ff", uv[8:])):
    islands[i].add(coord)
assert any(len(s) > 1 for s in islands.values())
edges = Counter()
for offset in range(0, m, 3):
    a, b, c = indices[offset : offset + 3]
    for i, j in ((a, b), (b, c), (c, a)):
        assert math.dist(verts[i][:3], verts[j][:3]) > 0.1
        edges[tuple(sorted((i, j)))] += 1
assert max(edges.values()) == 2
assert all(tuple(sorted(pair)) not in edges for pair in seam)
for side in zip(*seam):
    assert all(edges[tuple(sorted(edge))] == 1 for edge in zip(side, side[1:]))
print(f"PASS CLI round trip: {n} points, {m // 3} triangles, {k} free stitches, {m} UV corners")
