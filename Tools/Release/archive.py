"""Package the local Linux game, engine project and standalone plug-in separately.

The release assets are staged first, not rewritten in the working project.
Run `python Tools/Release/archive.py linux plugin source` after `stage.sh`.
"""

from pathlib import Path
import sys, stat, zipfile, os, shutil, subprocess

BASE = Path(__file__).resolve().parents[2]
STAGE = BASE / "Saved/Lab/PostProcess"
READY = BASE / "Saved/Lab/ReadyLinux"
DIST = BASE / "Dist"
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


def plugin():
    p = BASE / "Plugins/AfterformDynamics"
    for file in ("AfterformDynamics.uplugin", "README.md"):
        yield file, p / file
    for n, f in tree(p / "Source"):
        yield "Source/" + n, f


def source():
    subprocess.run([sys.executable, str(BASE / "Tests/test_distribution.py"), str(STAGE)], check=True)
    subprocess.run([sys.executable, str(BASE / "Tests/test_docs.py")], check=True)
    # The temporary import metadata helper is NOT a game module and is never linked here.
    for file in (
        "Afterform.uproject",
        "README.md",
        ".clang-format",
        ".gitignore",
    ):
        yield file, BASE / file
    for part in ("Tools", "Source", "Config", "Docs", "Tests", "Content", "SourceArt"):
        where = STAGE if part in ["Content", "SourceArt"] else BASE
        for n, f in tree(where / part):
            yield part + "/" + n, f
    for n, f in plugin():
        yield "Plugins/AfterformDynamics/" + n, f


def linux():
    for n, f in tree(READY):
        if n.startswith(("Afterform/", "Engine/")) or n in ("NOTICES.txt", "Afterform.sh"):
            yield n, f
    for file in ("Play.sh", "READ-ME.txt"):
        yield file, BASE / "Tools/Release" / file
    for file in ("Start.html", "Credits.md", "Notices/Inter-OFL.txt"):
        yield file, BASE / "Docs" / file
    for name in notices:
        yield "Notices/" + name, LIC / name


def pack(label, folder, entries):
    all_files = sorted(entries)
    assert len(set(rel for rel, _ in all_files)) == len(all_files)
    out = DIST / (label + ".zip")
    tmp = out.with_suffix(".partial")
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=5, allowZip64=True) as z:
        for rel, f in all_files:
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
    tmp.replace(out)
    subprocess.run([sys.executable, str(BASE / "Tests/test_release.py"), str(out)], check=True)
    print(label, len(all_files), "entries; bytes", out.stat().st_size, flush=True)


if __name__ == "__main__":
    for target in sys.argv[1:] or ("plugin", "linux", "source"):
        if target == "linux":
            pack("Afterform-0.6.1-Linux", "Afterform-Linux", linux())
        elif target == "plugin":
            pack("AfterformDynamics-0.6.0", "AfterformDynamics", plugin())
        elif target == "source":
            pack("Afterform-0.6.1-UE59-source", "Afterform", source())
        else:
            raise SystemExit("Use: archive.py [linux] [plugin] [source]")
