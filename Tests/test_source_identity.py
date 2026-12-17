"""Check every stored artwork hash and size before final distribution."""

from pathlib import Path
import hashlib, sys, zipfile, json, os

base = Path(__file__).resolve().parents[1]
path = Path(sys.argv[1]) if len(sys.argv) > 1 else base / "Dist/Afterform-0.6.0-UE59-source.zip"
with zipfile.ZipFile(path) as z:
    for sub in ("Tools", "Tests", "Source", "SourceArt", "Content", "Config", "Plugins/AfterformDynamics"):
        origin = base / "Saved/Lab/PostProcess" if sub in ("Content", "SourceArt") else base
        included = [p for p in z.namelist() if p.startswith("Afterform/" + sub + "/")]
        assert included, sub
        for k in included:
            p = origin / k[len("Afterform/") :]
            assert p.is_file() and not p.is_symlink() and p.stat().st_size == z.getinfo(k).file_size, p
            with p.open("rb") as f, z.open(k) as g:
                assert (
                    hashlib.file_digest(f, "sha256").digest() == hashlib.file_digest(g, "sha256").digest()
                ), k
        print(sub, len(included), "verified")
    for path in (
        "Afterform.uproject",
        "README.md",
        "Docs/Validation.md",
        "Docs/Contact.md",
        "Docs/Credits.md",
    ):
        assert z.read("Afterform/" + path) == (base / path).read_bytes()
    assert b"r.PSOPrecache.ProxyCreationStrategy=0" in z.read("Afterform/Config/DefaultEngine.ini")
    assert b"HairStrandsCore" in z.read("Afterform/Source/Afterform/Afterform.Build.cs")
    plugins = {
        k["Name"] for k in json.loads(z.read("Afterform/Afterform.uproject"))["Plugins"] if k["Enabled"]
    }
    assert {"HairStrands", "AlembicHairImporter", "AfterformDynamics"} <= plugins
    names = z.namelist()
    assert not any("GR_Probe" in p or "probe_import.py" in p for p in names)
    for who in ("Mira", "Theo"):
        report = json.loads(z.read("Afterform/Docs/Validation/" + who + "Light7.json"))
        assert report["strand_curves"] > 26000
        assert z.getinfo("Afterform/SourceArt/Groom/GR_" + who + ".abc").file_size > 10000000
print("PASS: archived sources, project, portable artwork and runtime config verified")
