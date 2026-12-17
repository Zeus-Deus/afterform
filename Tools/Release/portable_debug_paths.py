"""Remove workstation names from *copies* of build-time metadata before distributing locally.
The shipping executable contains a NUL-terminated UE VFS debug mapping. The Lab FBX exporter
records the absolute Blender source in a length-prefixed provenance property. Only these
known metadata fields may be replaced. Do not edit the live executable or a signed image.
"""

from pathlib import Path
import os, sys, re

root = Path(__file__).resolve().parents[2]
if len(sys.argv) != 3:
    raise SystemExit("Specify paths to copies: portable_debug_paths.py staged-linux staged-project")
app, project = (Path(p).resolve() for p in sys.argv[1:])
assert (
    app != root
    and project != root
    and app.is_relative_to(root / "Saved")
    and project.is_relative_to(root / "Saved")
)
name = os.fsencode(str(Path.home())) + b"/"
exe = app / "Afterform/Binaries/Linux/Afterform-Linux-Shipping"
assert exe.read_bytes()[:4] == b"\x7fELF"


def change(p, old, new):
    assert len(old) == len(new) and old != new
    b = p.read_bytes()
    assert b.count(old) == 1, (p, b.count(old))
    output = b.replace(old, new)
    assert len(output) == len(b) and name not in output
    assert p.stat().st_nlink == 1 and not p.is_symlink()
    p.write_bytes(output)
    assert p.read_bytes() == output
    print("Clean metadata:", p.name)


def fixed(length, tail=b""):
    lead = b"/build/"
    assert len(lead) + len(tail) < length
    return lead + (b"_" * (length - len(lead) - len(tail))) + tail


buf = exe.read_bytes()
matches = re.findall(rb"/UEVFS/Root;[^;\0]+;/UEVFS/LinuxSDK;[^;\0]+;\x00", buf)
if name in buf:
    assert len(matches) == 1 and matches[0].count(name) == buf.count(name) == 2
    item = matches[0]
    change(exe, item, item.replace(name, fixed(len(name), b"/")))
del buf
for n in ("Mira", "Theo"):
    p = project / f"SourceArt/Lab/SK_{n}.fbx"
    data = p.read_bytes()
    assert data.startswith(b"Kaydara FBX Binary")
    if name not in data:
        continue
    old = os.fsencode(str(root / f"Saved/Lab/Cache/{n}.blend"))
    begin = data.index(old)
    assert data[begin - 5] == ord("S") and int.from_bytes(data[begin - 4 : begin], "little") == len(old)
    change(p, old, fixed(len(old), ("/SourceArt/Lab/SK_" + n + ".blend").encode()))

# Blender embeds the source filename in the Ogawa archive's description.
# This text is *not* an asset reference. Replace this field alone with an
# equal-width descriptive label, preserving every array, offset and width.
for n in ("Mira", "Theo"):
    p = project / f"SourceArt/Groom/GR_{n}.abc"
    data = p.read_bytes()
    assert data.startswith(b"Ogawa") and b"AbcGeom_Curve_v2" in data
    if name not in data:
        continue
    (match,) = re.findall(rb"_ai_Description=([^;\0]+);blender_version=", data)
    assert match.startswith(name) and match.endswith(("/SourceArt/Groom/GR_" + n + ".blend").encode())
    label = ("Afterform | SourceArt/Groom/GR_" + n + ".blend").encode()
    change(p, match, label.ljust(len(match), b" "))
