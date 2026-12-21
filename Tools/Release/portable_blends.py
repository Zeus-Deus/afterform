"""Clean saved file-browser panels, not just linked textures, in a staging copy."""

from pathlib import Path
import bpy, sys

project = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
assert project != Path(__file__).resolve().parents[2] and (project / "Afterform.uproject").is_file()
for p in (project / "SourceArt").rglob("*.blend"):
    bpy.ops.wm.open_mainfile(filepath=str(p), load_ui=True)
    bpy.context.preferences.filepaths.save_version = 0
    changed = False
    for s in bpy.data.screens:
        for area in s.areas:
            for space in area.spaces:
                params = getattr(space, "params", None)
                if space.type == "FILE_BROWSER" and params is not None and params.directory != b"//":
                    changed = True
                    # Fill the prior buffer first: Blender's saved fixed-width field can retain stale bytes.
                    params.directory = b"/" * 127
                    params.directory = b"//"
    # Do not let a Blender version bump rewrite already-portable examples. The
    # separate distribution gate still reads decompressed bytes, including stale data.
    if changed:
        bpy.ops.wm.save_as_mainfile(filepath=str(p), compress=True, relative_remap=False)
        print("Saved portable file", p.name)
