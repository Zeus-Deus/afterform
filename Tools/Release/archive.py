"""Package the local Linux game, engine project and standalone plug-in separately.

The release assets are staged first, not rewritten in the working project.
Run `python Tools/Release/archive.py linux plugin source` after `stage.sh`.
"""

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

if not __debug__:
    raise SystemExit("Assertions must be enabled")

BASE = Path(__file__).resolve().parents[2]
STAGE = BASE / "Saved/Lab/PostProcess"
READY = BASE / "Saved/Lab/ReadyLinux"
DIST = BASE / "Dist"
if DIST.is_symlink():
    raise ValueError("Redirected distribution directory")
DIST.mkdir(exist_ok=True)
ENGINE = Path(os.environ.get("UE_ROOT", Path.home() / "Applications/UE_5.9"))
if not ENGINE.exists():
    ENGINE = Path.home() / "Downloads/UnrealEngine-5.9.0"
LIC = ENGINE / "Engine/Source/ThirdParty/Licenses"
notices = [
    "ICU_v78.1.license",
    "MsQuic_License.txt",
    "Onnxruntime_v1.24.1.license",
    "Freetype2.14.1_License.TXT",
    "Vulkan_License.txt",
    "SDL3_License.txt",
    "libPNG_v1.6.44_License.txt",
    "libjpeg-turbo_License.txt",
    "libOgg_v1.3.5.LICENSE.txt",
    "libvorbis_v1.3.7.LICENSE.txt",
    "Opus_v1.5.LICENSE",
    "curl-curl_v8.12.1.license",
    "madler_zlib_v1.3.1.license",
    "Vulkan Memory Allocator_v3.1.0-1.license",
]
EXCLUDED = {
    "Intermediate",
    "DerivedDataCache",
    "__pycache__",
    ".git",
    ".idea",
    ".env",
    ".ruff_cache",
    "Saved",
    "Developers",
    "Collections",
}


def tree(p):
    p = Path(p)
    assert p.is_dir(), p
    for f in p.rglob("*"):
        rel = f.relative_to(p)
        if (
            set(rel.parts) & EXCLUDED
            or not f.is_file()
            or f.name.endswith(
                ("~", ".pyc", ".pyo", ".log", ".blend1", ".debug", ".sym", ".swp", ".uasset.bak")
            )
        ):
            continue
        assert not f.is_symlink() and f.resolve().is_relative_to(p.resolve()), f
        yield str(rel), f


MODULES = {"Afterform" + n for n in ("Core", "Hair", "Cloth", "Dynamics", "Interaction", "Environment", "Extensions", "Motion", "Face")}


def private_path(rel):
    """Reject common credentials and editor residue even if included in a reviewed file list."""
    for component in Path(rel).parts:
        name = component.casefold()
        if (name in {".netrc", "_netrc", ".npmrc", ".pypirc", ".ssh", ".aws", "auth.json", "secrets.json"}
                or name.startswith((".env", "credentials.", "id_ed25519", "id_ecdsa", "id_rsa"))
                or name.endswith((".pem", ".key", ".pfx", ".p12", ".jks", ".bak", ".blend1", "~"))):
            return True
    return False


def reviewed_file(rel):
    disk = BASE / rel
    if not disk.is_file() or disk.resolve() != disk:
        raise ValueError("Missing or redirected file: " + rel)
    return disk


def reviewed_paths():
    """Use the reviewed index, never an indiscriminate working-tree walk."""
    if (BASE / ".git").exists():
        data = subprocess.check_output(["git", "ls-files", "-z", "--cached"], cwd=BASE)
        names = {os.fsdecode(n) for n in data.split(b"\0") if n}
        subprocess.run(["git", "diff", "--quiet", "--"], cwd=BASE, check=True)
    else:
        names = set(reviewed_file("Tools/Release/files.txt").read_text().splitlines())
    for rel in names:
        path = Path(rel)
        if (
            path.is_absolute()
            or private_path(rel)
            or ".." in path.parts
            or set(path.parts) & (EXCLUDED | {"Binaries", ".playrelay", "PlayRelay"})
            or "\\" in rel
            or any(c in rel for c in "\n\r")
        ):
            raise ValueError("Unexpected path in release inventory: " + rel)
        reviewed_file(rel)
    return names


def module_files(scope):
    for rel in sorted(scope):
        path = Path(rel)
        parts = path.parts
        if len(parts) < 3 or parts[0] != "Plugins" or parts[1] not in MODULES:
            continue
        if parts[2] not in ("Source", "README.md", "LICENSE", parts[1] + ".uplugin"):
            continue
        yield rel, reviewed_file(rel)


def kit():
    scope = reviewed_paths()
    inventory = {}
    for rel, disk in module_files(scope):
        _, name, member = rel.split("/", 2)
        inventory.setdefault(name, {})[member] = hashlib.sha256(disk.read_bytes()).hexdigest()
        yield rel, disk
    for rel in (
        "Docs/Integration.md",
        "Docs/Hydro.md",
        "Docs/Shallows.md",
        "Docs/Updates.md",
        "Docs/Notices/WaterRuntime.txt",
        "Examples/Extensions/estuary.json",
        "Examples/Water/Counterflow.cpp",
        "Examples/Water/FoamTrail.h",
        "Examples/Water/Bench.cpp",
        "Examples/Water/EngineWater/CoveWaterBridge.h",
        "Examples/Water/EngineWater/CoveWaterBridge.cpp",
        "Examples/Water/Web/Module.cpp",
        "Examples/Water/Web/Game.js",
        "Examples/Water/Web/Ballast.html.in",
        "Examples/Water/Web/Ballast.js",
        "Examples/Water/Web/Harbour.js",
        "Examples/Water/Web/FrameClock.js",
        "Examples/Water/Web/AfterformWater.d.mts",
        "Examples/Water/Web/Example.mjs",
        "Examples/Water/Web/README.md",
        "Tests/Shore/test_water_bundle.py",
        "Tests/Shore/test_water_clock.py",
        "Tests/Shore/test_ballast.py",
        "Examples/Water/Web/Runtime.js",
        "Examples/Water/Web/Surface.frag",
        "Examples/Water/Web/Station.html.in",
        "Examples/Water/Web/Station.js",
        "Tools/Water/build_web.py",
        "Tools/Water/counterflow.py",
        "Tests/Shore/test_counterflow.py",
        "Tests/Shore/test_counterflow_film.py",
        "Tests/Shore/test_update_layers.py",
        "Tests/Shore/test_update_release.py",
        "Tests/Shore/test_water_web.py",
        "Tests/Shore/test_water_game.py",
        "Tests/Shore/test_water_bench.py",
        "Tests/Shore/test_hydro.py",
        "Tests/Shore/Shallows.cpp",
        "Tests/Shore/consumer.py",
        "Tests/Shore/cloth_consumer.py",
        "Tests/Shore/test_consumer_inputs.py",
        *sorted(r for r in scope if Path(r).match("Tests/Shore/Water*.cpp") and r.startswith("Tests/Shore/")),
        *sorted(r for r in scope if Path(r).parent == Path("Tests/Shore/ConsumerFixtures") and Path(r).suffix in (".h", ".cpp")),
        "Docs/Extensions.md",
        "Docs/Garments.md",
        "Docs/Credits.md",
        "Docs/Waterline.md",
        "Tools/Shore/install.py",
        "Tools/Afterform/extensions.py",
        "Tools/Shore/blender_addon.py",
        "Tools/Shore/make_addon.py",
        "Tests/Shore/test_blender_addon.py",
        "Tools/Tissue/add_seat.py",
        "Tools/Tissue/seat_shapes.py",
        "Tools/Shore/export_garment.py",
        "Tools/Shore/pattern.py",
        "Tools/Shore/example_garment.py",
        "Tools/Shore/closed_example.py",
        "Tests/Shore/test_starter.py",
        "Tests/Shore/test_install_layers.py",
        "Tests/test_extensions.py",
        "Tests/Shore/test_transfer.py",
        "Tests/Shore/test_artist_cape.py",
        "Tests/Shore/test_artist_uv.py",
        "Tests/Shore/Drawcord.cpp",
        "Tests/Shore/Placket.cpp",
        "Tests/Shore/ClearCord.cpp",
        "Docs/Notices/Inter-OFL.txt",
        "Docs/Notices/ICT-FaceKit.txt",
        "Tools/Face/make_head.py",
        "Tools/Face/add_shapes.py",
        "Tools/Face/find_face.py",
        "Tests/Shore/test_add_shapes.py",
    ):
        if rel not in scope:
            raise ValueError("Missing reviewed kit member: " + rel)
        yield rel, BASE / rel
    if "Source/Afterform/Shoal.h" not in scope:
        raise ValueError("Missing renderer-independent station header")
    yield "Examples/Water/Shoal.h", BASE / "Source/Afterform/Shoal.h"
    for suffix in ("blend", "afw", "afu"):
        rel = ("SourceArt/Shore/" if suffix == "blend" else "Content/Motion/") + "TideCape." + suffix
        if rel not in scope:
            raise ValueError("Missing reviewed example: " + rel)
        yield "Examples/" + Path(rel).name, BASE / rel
    if "SourceArt/Shore/Crew.blend" not in scope:
        raise ValueError("Missing closed starter")
    yield "Examples/Crew.blend", BASE / "SourceArt/Shore/Crew.blend"
    if "Examples/Extensions/animal_fur.json" not in scope or "Examples/Extensions/seat_pressure.json" not in scope:
        raise ValueError("Missing extension examples")
    yield "Examples/Extensions/animal_fur.json", BASE / "Examples/Extensions/animal_fur.json"
    yield "Examples/Extensions/seat_pressure.json", BASE / "Examples/Extensions/seat_pressure.json"
    if "Tools/Release/Kit.md" not in scope:
        raise ValueError("Missing kit instructions")
    yield "README.md", BASE / "Tools/Release/Kit.md"
    # The installable add-on is built from exactly the same three scripts supplied loose.
    with tempfile.TemporaryDirectory(dir=DIST) as tmp:
        add = Path(tmp) / "Afterform-Blender.zip"
        subprocess.run([sys.executable, "-B", str(BASE / "Tools/Shore/make_addon.py"), str(add)], check=True)
        add.replace(DIST / add.name)
        index = Path(tmp) / "Afterform-SHA256.json"
        index.write_text(json.dumps(inventory, sort_keys=True, indent=2) + "\n")
        index.replace(DIST / index.name)
    yield "Plugins/" + index.name, DIST / index.name
    yield "Afterform-Blender.zip", DIST / "Afterform-Blender.zip"


def stage_descriptor():
    """Keep the working project intact, and exclude the local-only test adapter."""
    import json

    path = STAGE / "Afterform.uproject"
    if path.resolve() != path or STAGE == BASE or not STAGE.is_relative_to(BASE) or path.stat().st_nlink != 1:
        raise ValueError("Not an independent descriptor in staging")
    source = BASE / path.name
    if path.read_bytes() != source.read_bytes():
        raise ValueError("Descriptor did not match the reviewed project")
    desc = json.loads(path.read_bytes())
    desc["Plugins"] = [v for v in desc["Plugins"] if v["Name"] != "PlayRelay"]
    path.write_text(json.dumps(desc, indent=2) + "\n")


def staged_manifest_matches(rel, disk):
    """Ensure a post-scrub stage file has not changed after staging."""
    manifest_path = STAGE / ".afterform-stage-manifest.json"
    if not manifest_path.is_file():
        raise ValueError("Missing post-scrub staging manifest")
    manifest = json.loads(manifest_path.read_text())
    expected = manifest.get("files", {}).get(rel)
    if not expected:
        return False
    return hashlib.sha256(disk.read_bytes()).hexdigest() == expected


def source():
    art_root = STAGE if STAGE.exists() else BASE
    subprocess.run([sys.executable, str(BASE / "Tests/test_distribution.py"), str(art_root)], check=True)
    subprocess.run([sys.executable, str(BASE / "Tests/test_docs.py")], check=True)
    scope = reviewed_paths()
    selected = {
        n
        for n in scope
        if Path(n).parts[0]
        in (
            "Tools",
            "Source",
            "Config",
            "Docs",
            "Tests",
            "Content",
            "SourceArt",
            "Examples",
            "Web",
            "Portable",
            "Afterform.uproject",
            "README.md",
            ".clang-format",
            ".gitattributes",
            ".gitignore",
        )
    }
    # The browser kit builds the optional ferry module from its own reviewed sources.
    selected.update(n for n in scope if n.startswith("Companions/Keel/"))
    selected.discard("Tools/Release/files.txt")
    for rel in sorted(selected):
        folder = STAGE if STAGE.exists() and Path(rel).parts[0] in ("Content", "SourceArt", "Afterform.uproject") else BASE
        disk = folder / rel
        assert disk.is_file() and disk.resolve() == disk and not disk.is_symlink(), rel
        if rel == "Afterform.uproject":
            # The staged descriptor was stripped by stage_descriptor(). Refuse to
            # package a local adapter even if someone invokes archive.py directly.
            descriptor = json.loads(disk.read_text())
            expected = json.loads((BASE / rel).read_text())
            expected["Plugins"] = [v for v in expected.get("Plugins", []) if v.get("Name") != "PlayRelay"]
            if descriptor != expected:
                raise ValueError("Staged descriptor differs from reviewed project")
            if any(p.get("Name") == "PlayRelay" for p in descriptor.get("Plugins", [])):
                raise ValueError("Source archive still references local PlayRelay")
        elif (
            STAGE.exists()
            and Path(rel).parts[0] in ("Content", "SourceArt")
            and not staged_manifest_matches(rel, disk)
        ):
            raise ValueError("Staged bytes differ from post-scrub manifest: " + rel)
        yield rel, disk
    modules = list(module_files(scope))
    yield from modules
    manifest = DIST / "files.txt"
    with tempfile.TemporaryDirectory(dir=DIST) as scratch:
        inventory = Path(scratch) / manifest.name
        inventory.write_text("\n".join(sorted(selected | {n for n, _ in modules})) + "\n")
        inventory.replace(manifest)
    yield "Tools/Release/files.txt", manifest


def linux():
    for n, f in tree(READY):
        if n.startswith(("Afterform/", "Engine/")) or n in ("NOTICES.txt", "Afterform.sh"):
            yield n, f
    yield "Film.py", BASE / "Tools/Water/film.py"
    yield "Shoal.md", BASE / "Docs/Shoal.md"
    for file in ("Play.sh", "READ-ME.txt"):
        yield file, BASE / "Tools/Release" / file
    for file in ("Waterline.html", "Waterline.md", "Start.html", "Credits.md", "Notices/Inter-OFL.txt"):
        yield file, BASE / "Docs" / file
    for name in notices:
        yield "Notices/" + name, LIC / name


def pack(label, folder, entries):
    all_files = sorted(entries)
    assert len({rel for rel, _ in all_files}) == len(all_files)
    out = DIST / (label + ".zip")
    # Validate a complete archive under its real filename before replacing a good build.
    with tempfile.TemporaryDirectory(dir=DIST) as scratch:
        tmp = Path(scratch) / out.name
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=5, allowZip64=True) as z:
            for rel, f in all_files:
                if private_path(rel):
                    raise ValueError("Unexpected archive member: " + rel)
                assert (
                    f.is_file() and not f.is_symlink() and not rel.startswith("/") and ".." not in Path(rel).parts
                )
                info = zipfile.ZipInfo(folder + "/" + rel, (2026, 1, 1, 0, 0, 0))
                info.create_system = 3
                executable = rel.endswith((".sh", ".so", ".2", ".24", "-Shipping"))
                info.external_attr = (stat.S_IFREG | (0o755 if executable else 0o644)) << 16
                info.compress_type = (
                    zipfile.ZIP_STORED
                    if f.suffix.lower() in (".png", ".jpg", ".mp4", ".blend", ".npz", ".ucas", ".pak", ".zip")
                    else zipfile.ZIP_DEFLATED
                )
                with f.open("rb") as src, z.open(info, "w") as dst:
                    shutil.copyfileobj(src, dst, length=1024**2)
        check = subprocess.run(
            [sys.executable, str(BASE / "Tests/test_release.py"), str(tmp)],
            capture_output=True, text=True, check=False,
        )
        if check.returncode:
            raise ValueError("Archive rejected: " + check.stderr.strip())
        print(check.stdout, end="")
        tmp.replace(out)
    print(label, len(all_files), "entries; bytes", out.stat().st_size, flush=True)


if __name__ == "__main__":
    for target in sys.argv[1:] or ("plugin", "linux", "source"):
        if target == "descriptor":
            stage_descriptor()
        elif target == "linux":
            pack("Afterform-0.12.0-Linux", "Afterform-Linux", linux())
        elif target == "plugin":
            pack("Afterform-0.12.0-Plugins", "Afterform-Kit", kit())
        elif target == "source":
            pack("Afterform-0.12.0-UE59-source", "Afterform", source())
        else:
            raise SystemExit(
                "Use: archive.py [linux] [plugin] [source] or archive.py descriptor during staging"
            )
