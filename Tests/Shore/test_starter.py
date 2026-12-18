"""Reopen the closed starter, operate the shipped add-on and inspect the new seam."""

from pathlib import Path
import sys, subprocess as sp, tempfile, os, struct, shutil

root = Path(__file__).resolve().parents[2]
file = root / "Examples/Crew.blend" if (root / "Examples/Crew.blend").is_file() else root / "SourceArt/Shore/Crew.blend"
if len(sys.argv) > 1:
    file = Path(sys.argv[1]).resolve()
assert file.exists(), "No artist-ready closed mesh"
raw = file.read_bytes()
if raw.startswith(bytes.fromhex("28b52ffd")):
    raw = sp.check_output(["zstd", "-qcd", str(file)])
for home in (b"/home/", b"/Users/", b"/.hermes/", b"AppData\\Local\\Temp"):
    assert home not in raw and home.decode().encode("utf-16le") not in raw
script = r"""
from pathlib import Path
import bpy,bmesh,sys,addon_utils
ctx=bpy.context;source=ctx.object
assert source.name=='Crew' and source.find_armature() and len(source.data.vertices)==912
assert all(k not in source.vertex_groups for k in ('AF_SeamA','AF_SeamB'))
assert 'AF_Pin' in source.vertex_groups and 'AF_Order' not in source.data.attributes
assert ctx.mode=='EDIT_MESH' and ctx.tool_settings.mesh_select_mode[1]
bm=bmesh.from_edit_mesh(source.data);path=[e for e in bm.edges if e.select]
assert len(path)==18 and all(e.is_contiguous and e.is_manifold for e in path)
assert all(abs(v.co.x)<1.e-6 and v.co.y<-.08 for e in path for v in e.verts)
assert 'FINISHED' in bpy.ops.preferences.addon_install(filepath=sys.argv[-1],overwrite=False)
assert addon_utils.enable('afterform_garment',default_set=False,persistent=False)
assert 'FINISHED' in bpy.ops.afterform.make_opening()
assert ctx.object.name=='Crew_AF' and source.hide_get() and len(ctx.object.data.vertices)==931
assert 'FINISHED' in bpy.ops.afterform.export_garment(filepath=sys.argv[-2])
"""
with tempfile.TemporaryDirectory(prefix="AF Starter ") as td:
    out = Path(td)
    afw = out / "Crew.afw"
    addon = root / "Afterform-Blender.zip"
    if not addon.is_file():
        addon = out / "Afterform-Blender.zip"
        sp.run([sys.executable, "-B", str(root / "Tools/Shore/make_addon.py"), str(addon)], check=True)
    env = dict(
        PATH="/usr/bin:/bin",
        HOME=td,
        TMPDIR=td,
        LANG="C.UTF-8",
        ALSOFT_DRIVERS="null",
        BLENDER_USER_RESOURCES=td + "/blender",
    )
    p = sp.run(
        [
            "blender",
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "--python-exit-code",
            "1",
            str(file),
            "--python-expr",
            script,
            "--",
            str(afw),
            str(addon),
        ],
        env=env,
        cwd=td,
        stdout=sp.PIPE,
        stderr=sp.STDOUT,
        text=True,
    )
    if p.returncode:
        raise RuntimeError(p.stdout[-1500:])
    assert struct.unpack_from("<4s4I", afw.read_bytes()) == (b"AFW1", 931, 5184, 19, 2)
    assert struct.unpack_from("<4sI", afw.with_suffix(".afu").read_bytes()) == (b"AFU1", 5184)
    if "AF_STARTER_OUTPUT" in os.environ:
        dst = Path(os.environ["AF_STARTER_OUTPUT"])
        dst.mkdir(parents=True, exist_ok=False)
        for f in (afw, afw.with_suffix(".afu")):
            shutil.copyfile(f, dst / f.name)
print(
    "PASS Crew.blend opens in edge mode, 18 selected edges -> 19 pairs on a copy, 931 points, 5184 UV corners"
)
