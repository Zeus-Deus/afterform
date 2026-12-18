"""Exercise the zipped add-on in an isolated Blender profile, not a sys.path copy."""

from pathlib import Path
import os, subprocess, sys, struct, tempfile, zipfile, shutil

root = Path(__file__).resolve().parents[2]
kit = root / "Examples/TideCape.blend"
if not kit.exists():
    kit = root / "SourceArt/Shore/TideCape.blend"
script = r"""
from pathlib import Path
import bpy,bmesh,sys,addon_utils,math
out=Path(sys.argv[-2]);addon=Path(sys.argv[-1]);src=bpy.data.objects['TideCape'];C=bpy.context
if bpy.context.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='DESELECT');src.select_set(True);C.view_layer.objects.active=src
assert 'FINISHED' in bpy.ops.preferences.addon_install(filepath=str(addon),overwrite=False)
mod=addon_utils.enable('afterform_garment',default_set=False,persistent=False)
assert mod and hasattr(bpy.types,'AFTERFORM_PT_garment'), 'not registered'
# Turn the editable sample back into a closed garment. Nothing is marked as a seam or pin.
for key in ['AF_SeamA','AF_SeamB','AF_Pin']:
    src.vertex_groups.remove(src.vertex_groups[key])
bm=bmesh.new();bm.from_mesh(src.data);bm.verts.ensure_lookup_table()
for row in range(19):
    bm.verts[row*49].co.x=bm.verts[row*49+48].co.x=0
bmesh.ops.remove_doubles(bm,verts=bm.verts[:],dist=.00001)
bm.to_mesh(src.data);bm.free();src.data.update();src.name='Crew'
assert len(src.data.vertices)==912 and len(src.data.polygons)==864
before=[tuple(v.co)for v in src.data.vertices];islands=[tuple(e.uv)for e in src.data.uv_layers.active.data]
assert src.find_armature()
bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_mode(type='VERT');bpy.ops.mesh.select_all(action='DESELECT')
bm=bmesh.from_edit_mesh(src.data)
for v in bm.verts:
    if v.co.z>1.464 and abs(v.co.x)>.04: v.select_set(True)
bmesh.update_edit_mesh(src.data)
assert 'FINISHED' in bpy.ops.afterform.mark_pins();assert 'AF_Pin' in src.vertex_groups
bpy.ops.mesh.select_mode(type='EDGE');bpy.ops.mesh.select_all(action='DESELECT')
bm=bmesh.from_edit_mesh(src.data)
front=[e for e in bm.edges if all(abs(v.co.x)<.00001 and v.co.y<-.08 for v in e.verts)]
assert len(front)==18,len(front)
# Partial cuts, loops and branches can't silently produce broken guides.
count=len(bpy.data.objects)
for e in front[1:-1]:e.select_set(True)
bmesh.update_edit_mesh(src.data)
try:result=bpy.ops.afterform.make_opening()
except RuntimeError as err:assert 'boundary' in str(err).lower(),err
else: assert 'CANCELLED' in result
assert len(bpy.data.objects)==count and C.object==src and C.mode=='EDIT_MESH'
bm=bmesh.from_edit_mesh(src.data)
for e in bm.edges:
    if all(abs(v.co.x)<.00001 and v.co.y<-.08 for v in e.verts):e.select_set(True)
bmesh.update_edit_mesh(src.data)
assert 'FINISHED' in bpy.ops.afterform.make_opening()
copy=C.object
assert copy!=src and copy.find_armature()==src.find_armature() and copy.data!=src.data
assert src.hide_get() and not copy.hide_get() and copy.hide_render
assert len(copy.data.vertices)==931 and len(copy.data.polygons)==864
assert all(k in copy.vertex_groups for k in ('AF_Pin','AF_SeamA','AF_SeamB','spine','chest'))
assert not any(k in src.vertex_groups for k in ('AF_SeamA','AF_SeamB'))
assert [tuple(v.co) for v in src.data.vertices]==before
assert [tuple(e.uv)for e in src.data.uv_layers.active.data]==islands
assert sorted(tuple(e.uv)for e in copy.data.uv_layers.active.data)==sorted(islands)
assert not copy.data.attributes.get('_AF_SOURCE')
a=copy.data.attributes['AF_Order'];assert a.domain=='POINT' and a.data_type=='FLOAT'
for key in ('AF_SeamA','AF_SeamB'):
    group=copy.vertex_groups[key].index
    nodes=sorted((int(a.data[v.index].value),v)for v in copy.data.vertices if any(g.group==group and g.weight>.5 for g in v.groups))
    assert [i for i,v in nodes]==list(range(19))
    assert all(abs(v.co.x)<1.e-6 and v.co.y<-.08 for i,v in nodes)
    assert nodes[0][1].co.z>nodes[-1][1].co.z
assert 'FINISHED' in bpy.ops.afterform.export_garment(filepath=str(out/'Crew.afw'))
print('PASS add-on installed, pins painted, bad path rejected, original intact, connected front split and exported')
# A collapsed edge on the working copy must not replace either valid stream.
files=[out/'Crew.afw',out/'Crew.afu']
previous=[f.read_bytes() for f in files]
i,j=copy.data.edges[0].vertices
copy.data.vertices[j].co=copy.data.vertices[i].co
copy.data.update()
try:result=bpy.ops.afterform.export_garment(filepath=str(files[0]))
except RuntimeError as err:assert 'too-short edge' in str(err).lower(),err
else:assert 'CANCELLED' in result
assert [f.read_bytes() for f in files]==previous and [tuple(v.co) for v in src.data.vertices]==before
print('PASS bad topology rejected without changing either stream or the source')
# Do not silently paint just one mesh from a multi-object selection.
src.hide_set(False);src.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
assert len(C.objects_in_mode)==2
assert not bpy.ops.afterform.make_opening.poll()
assert not bpy.ops.afterform.mark_pins.poll(), 'ambiguous multi-object pin selection'
bpy.ops.object.mode_set(mode='OBJECT')
addon_utils.disable('afterform_garment',default_set=False)
assert not hasattr(bpy.types,'AFTERFORM_PT_garment')
"""

with tempfile.TemporaryDirectory(prefix="AF Garment Tools ") as tmp:
    out = Path(tmp)
    addon = out / "Afterform-Blender.zip"
    if len(sys.argv) > 1:
        shutil.copyfile(Path(sys.argv[1]), addon)
    else:
        builder = root / "Tools/Shore/make_addon.py"
        assert builder.exists(), "No distributable authoring add-on"
        subprocess.run([sys.executable, "-B", str(builder), str(addon)], check=True)
    with zipfile.ZipFile(addon) as z:
        assert sorted(z.namelist()) == [
            "afterform_garment/" + n for n in ("__init__.py", "export_garment.py", "pattern.py")
        ]
        assert z.testzip() is None
    args = [
        "blender",
        "-b",
        "--factory-startup",
        "--disable-autoexec",
        "--python-exit-code",
        "1",
        str(kit),
        "--python-expr",
        script,
        "--",
        str(out),
        str(addon),
    ]
    env = dict(
        PATH="/usr/bin:/bin",
        HOME=str(out),
        TMPDIR=str(out),
        LANG="C.UTF-8",
        ALSOFT_DRIVERS="null",
        BLENDER_USER_RESOURCES=str(out / "blender"),
    )
    res = subprocess.run(args, env=env, cwd=out, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if res.returncode:
        raise RuntimeError(res.stdout[-1550:])
    print(*[s for s in res.stdout.splitlines() if s.startswith("PASS")], sep="\n")
    afw = (out / "Crew.afw").read_bytes()
    assert struct.unpack_from("<4s4I", afw) == (b"AFW1", 931, 5184, 19, 2)
    assert (out / "Crew.afu").read_bytes()[:4] == b"AFU1"
    pairs = list(struct.iter_unpack("<II", afw[-19 * 8 :]))
    assert len(set(i for pair in pairs for i in pair)) == 38
    for a, b in pairs:
        start = 20 + 32 * 2
        assert afw[start + a * 68 : start + a * 68 + 12] == afw[start + b * 68 : start + b * 68 + 12]
    if "AF_TEST_OUTPUT" in os.environ:
        target = Path(os.environ["AF_TEST_OUTPUT"])
        target.mkdir(parents=True, exist_ok=False)
        for suffix in ("afw", "afu"):
            shutil.copyfile(out / ("Crew." + suffix), target / ("Crew." + suffix))
print("PASS one original closed, skinned mesh: 912 -> 931 points, 19 contiguous pairs, 5,184 UV corners")
