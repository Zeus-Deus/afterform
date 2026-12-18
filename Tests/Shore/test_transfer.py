"""Exercise the authoring path in a factory-startup Blender, then inspect the wire format independently."""

from pathlib import Path
import subprocess, struct, os

R = Path(__file__).resolve().parents[2]
D = R / "Saved/Shore/ArtistTest/Transfer"
D.mkdir(exist_ok=True, parents=True)
exporter = R / "Tools/Shore/export_garment.py"
assert exporter.is_file(), "No adapter for third-party layered meshes"
script = """
import bpy as b, importlib.util,sys
from pathlib import Path
sys.dont_write_bytecode=True
out=Path(sys.argv[-1]);mod=Path(sys.argv[-2]);spec=importlib.util.spec_from_file_location('garment',mod);plugin=importlib.util.module_from_spec(spec);spec.loader.exec_module(plugin)
b.ops.wm.read_factory_settings(use_empty=True);b.context.scene.unit_settings.scale_length=.01
me=b.data.meshes.new('RainCape');v=[];t=[]
for panel in (0,1):
 for y in range(5):
  for x in range(5):
   i=len(v);v.append((x*(2 if panel else -2),-12,130-y*3))
   if x and y:t.append((i-6,i-5,i,i-1)if panel else (i-1,i,i-5,i-6))
me.from_pydata(v,[],t);me.update();ob=b.data.objects.new('RainCape',me);b.context.collection.objects.link(ob)
for name,ids in [('AF_Pin',list(range(5))+list(range(25,30))),('AF_SeamA',list(range(0,25,5))),('AF_SeamB',list(range(25,50,5))),('upper_chest',list(range(50)))]:
 ob.vertex_groups.new(name=name).add(ids,1.,'REPLACE')
plugin.export_object(ob,out/'RainCape.afw',bone_names=['upper_chest'])
assert not (out/'RainCape.afu').exists()
# Region is optional. Its values connect cloth contact to a caller's response slots.
region=me.attributes.new('AF_Region','INT','POINT')
for i in range(50):region.data[i].value=3 if i<25 else -1
region.data[5].value=32
try:plugin.export_object(ob,out/'Invalid.afw',bone_names=['upper_chest'])
except ValueError as exc:assert 'AF_Region' in str(exc)
else:raise AssertionError('unsupported body feedback slot silently ignored')
region.data[5].value=3
me.attributes.new('AF_Gap','FLOAT','POINT')
me.attributes.new('AF_Travel','FLOAT','POINT')
for i in range(50):
 me.attributes['AF_Gap'].data[i].value=.75 if i<25 else 1.5
 me.attributes['AF_Travel'].data[i].value=12. if i<25 else 18.
plugin.export_object(ob,out/'Pressure.afw',bone_names=['upper_chest'])
for name in ['AF_Region','AF_Gap','AF_Travel']:me.attributes.remove(me.attributes[name])
# Welded across row 2 physically; separate UV tiles either side of that row.
uv=me.uv_layers.new(name='Cloth')
for face in me.polygons:
 tile=1 if face.index%16>=8 else 0
 for loop in face.loop_indices:
  i=me.loops[loop].vertex_index
  uv.data[loop].uv=(i%5/8+tile,i%25//5/8-.25)
plugin.export_object(ob,out/'Islands.afw',bone_names=['upper_chest'])
# A path that doesn't follow height can be ordered explicitly on either side.
order=me.attributes.new('AF_Order','FLOAT','POINT')
for i in range(50):order.data[i].value=4-i%25//5
plugin.export_object(ob,out/'Reverse.afw',bone_names=['upper_chest'])
order.data[0].value=float('nan')
try:plugin.export_object(ob,out/'Invalid.afw',bone_names=['upper_chest'])
except ValueError as exc:assert 'AF_Order' in str(exc)
else:raise AssertionError('NaN sort key silently changed stitch order')
me.attributes.remove(order)
wrong=me.attributes.new('AF_Order','FLOAT','CORNER')
try:plugin.export_object(ob,out/'Invalid.afw',bone_names=['upper_chest'])
except ValueError as exc:assert 'AF_Order' in str(exc)
else:raise AssertionError('corner-domain seam order accepted as point-domain')
me.attributes.remove(wrong)
# A clean unwrap on the very same points should retire the sidecar on re-export.
plugin.export_object(ob,out/'Continuous.afw',bone_names=['upper_chest'])
assert (out/'Continuous.afu').is_file()
uv=me.uv_layers.active
for loop in me.loops:
 i=loop.vertex_index
 uv.data[loop.index].uv=(i%5/8,i%25//5/8)
plugin.export_object(ob,out/'Continuous.afw',bone_names=['upper_chest'])
assert not (out/'Continuous.afu').exists()
ob.vertex_groups['AF_SeamB'].remove([25]);
try:plugin.export_object(ob,out/'Invalid.afw',bone_names=['upper_chest'])
except ValueError:pass
else:raise AssertionError('unpaired seam accepted')
ob.vertex_groups['AF_SeamB'].remove(list(range(25,50,5)))
ob.vertex_groups['AF_SeamB'].add(list(range(1,25,5)),1.,'REPLACE')
try:plugin.export_object(ob,out/'Invalid.afw',bone_names=['upper_chest'])
except ValueError as exc:assert 'split' in str(exc).lower()
else:raise AssertionError('seam still held together by cloth faces')
print('PASS independent garment')
"""
env = {k: os.environ[k] for k in ("HOME", "TMPDIR", "LANG") if k in os.environ}
env.update(PATH="/usr/bin:/bin", ALSOFT_DRIVERS="null")
subprocess.run(
    [
        "blender",
        "-b",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "--python-expr",
        script,
        "--",
        str(exporter),
        str(D),
    ],
    check=True,
    env=env,
)
f = D / "RainCape.afw"
data = f.read_bytes()
assert struct.unpack_from("<4s4I", data) == (b"AFW1", 50, 192, 5, 1)
assert data[20:52].rstrip(b"\0") == b"upper_chest"
assert struct.unpack_from("<3f", data, 52) == (0.0, 12.0, 130.0)
assert struct.unpack_from("<10I", data, len(data) - 40) == (0, 25, 5, 30, 10, 35, 15, 40, 20, 45)
print("PASS arbitrary 50-vertex cape and paired stitches, cm, bone, seam, partial error")
islands = (D / "Islands.afw").read_bytes()
assert islands[:52] == data[:52] and islands[52 + 50 * 68 :] == data[52 + 50 * 68 :]
for i in range(50):
    start = 52 + 68 * i
    assert islands[start : start + 24] == data[start : start + 24]
    assert islands[start + 32 : start + 68] == data[start + 32 : start + 68]
indices = struct.unpack_from("<192I", islands, 52 + 50 * 68)
afu = (D / "Islands.afu").read_bytes()
assert struct.unpack_from("<4sI", afu) == (b"AFU1", 192) and len(afu) == 8 + 8 * 192
corners = list(struct.iter_unpack("<ff", afu[8:]))
for k in range(0, len(indices), 3):
    tri = indices[k : k + 3]
    tile = int(min(i % 25 // 5 for i in tri) >= 2)
    assert corners[k : k + 3] == [(i % 5 / 8 + tile, 1.25 - i % 25 // 5 / 8) for i in tri]
assert len({uv for i, uv in zip(indices, corners) if i == 12}) == 2
print("PASS UV islands on welded cloth, per-index order, V flip and unchanged AFW1 topology")
reverse = (D / "Reverse.afw").read_bytes()
assert reverse[:-40] == islands[:-40] and (D / "Reverse.afu").read_bytes() == afu
assert struct.unpack("<10I", reverse[-40:]) == (20, 45, 15, 40, 10, 35, 5, 30, 0, 25)
print("PASS explicit AF_Order and invalid domain refusal")
continuous = (D / "Continuous.afw").read_bytes()
for i in range(50):
    assert struct.unpack_from("<ff", continuous, 52 + 68 * i + 24) == (i % 5 / 8, 1 - i % 25 // 5 / 8)
print("PASS continuous UVs in AFW1 alone after re-export")
pressure = (D / "Pressure.afw").read_bytes()
assert pressure[:52] == data[:52] and pressure[52 + 50 * 68 :] == data[52 + 50 * 68 :]
for i in range(50):
    pin, travel, gap, slot = struct.unpack_from("<3fi", pressure, 52 + i * 68 + 32)
    assert slot == (3 if i < 25 else -1) and gap == (0.75 if i < 25 else 1.5)
    assert travel == (1 - pin) * (12 if i < 25 else 18)
print("PASS independent garment: regional feedback, thickness allowance and painted travel")
