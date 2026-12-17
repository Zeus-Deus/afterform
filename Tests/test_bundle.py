"""64-bit Linux distribution verification: the program cannot contain staging helpers.
While the archive is being read, check metadata and source-only files do not sneak in.
"""

from pathlib import Path
import sys, zipfile, hashlib

D = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("Dist")
ver = "0.6.0"
player = D / f"Afterform-{ver}-Linux.zip"
source = D / f"Afterform-{ver}-UE59-source.zip"
plug = D / f"AfterformDynamics-{ver}.zip"
for f in (player, source, plug):
    assert f.is_file() and zipfile.is_zipfile(f), f
with zipfile.ZipFile(player) as g, zipfile.ZipFile(source) as s, zipfile.ZipFile(plug) as p:
    assert (
        s.read("Afterform/Docs/Start.html")
        == g.read("Afterform-Linux/Start.html")
        == (D / "Afterform-Guide.html").read_bytes()
    )
    assert s.read("Afterform/Docs/Credits.md") == g.read("Afterform-Linux/Credits.md")
    assert "ProjectVersion=" + ver in s.read("Afterform/Config/DefaultGame.ini").decode()
    assert ver in p.read("AfterformDynamics/AfterformDynamics.uplugin").decode()
    for key in p.namelist():
        assert p.read(key) == s.read("Afterform/Plugins/" + key), key
    assert not any(
        "/Source/Afterform/AfterformArtTools" in k or "/Source/Afterform/AfterformAxisCheck" in k
        for k in s.namelist()
    )
    stage = "Afterform-Linux/Engine/Config/StagedBuild_Afterform.ini"
    assert g.read(stage).decode("utf-8-sig").strip() == ""
    assert not any(
        k.endswith((".py", ".uproject", ".uasset", ".log", ".pdb", ".sym", ".ini", ".blend", ".fbx", ".auth"))
        for k in g.namelist()
        if k != stage
    )
    for who in ("Mira", "Theo"):
        for suffix in ("blend", "fbx"):
            assert "Afterform/SourceArt/Pool/SM_" + who + "Cap." + suffix in s.namelist()
    for suffix in ("blend", "fbx"):
        assert "Afterform/SourceArt/Touch/SK_StudioGlove." + suffix in s.namelist()
    assert "Afterform/Content/Lab/Touch/SK_StudioGlove.uasset" in s.namelist()
    exe = g.read("Afterform-Linux/Afterform/Binaries/Linux/Afterform-Linux-Shipping")
    for term in ("AfterformArtTools", "AfterformAxisCheck", "AfterformAgent", str(Path.home()) + "/"):
        assert term.encode() not in exe and term.encode("utf-16le") not in exe
    print("PASS: matching offline guides, complete plugin, released version, editor helpers excluded")
