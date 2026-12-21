"""Linux editor: a disposable local project, two rejected lab entries and a retry or clean Escape.

Run after building the Editor target. Requires the Desktop.py dependencies, cp with
--reflink=auto, Xvfb (or XVFB) and a Vulkan GPU. UE may be set to the Editor binary.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--evidence", type=Path, help="Create a new folder for the private test screenshots")
a = parser.parse_args()
if not __debug__:
    parser.error("Assertions must be enabled")
if a.evidence:
    a.evidence.mkdir(exist_ok=False, parents=True)
asset = root / "Content/Motion/Mira.afm"
original = asset.read_bytes()
assert len(original) > 8 and (root / "Binaries/Linux/libUnrealEditor-Afterform.so").is_file()
engine = Path(os.environ.get("UE_ROOT", Path.home() / "Applications/UE_5.9")) / "Engine"
editor = Path(os.environ.get("UE", engine / "Binaries/Linux/UnrealEditor")).resolve()
assert editor.is_file()
engine = editor.parents[2]
paths = [Path(p) for p in ("Afterform.uproject", "Config", "Content", "Tools/view.sh")]
paths.extend(Path("Binaries/Linux") / p for p in ("UnrealEditor.modules", "libUnrealEditor-Afterform.so"))
for plugin in sorted((root / "Plugins").glob("*/*.uplugin")):
    if plugin.stem.startswith("Afterform") or plugin.stem == "PlayRelay":
        paths.extend([plugin.relative_to(root), plugin.parent.relative_to(root) / "Binaries/Linux"])
for path in paths:
    source = root / path
    assert source.exists() and source.resolve() == source
    assert not any(p.is_symlink() for p in source.rglob("*")), path
with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR"), prefix="afterform-room-") as temp:
    data = Path(temp).resolve()
    copy = data / "Fixture/Afterform"
    copy.mkdir(parents=True)
    subprocess.run(["cp", "-a", "--reflink=auto", "--parents", *paths, copy], cwd=root, check=True)
    broken = copy / asset.relative_to(root)
    assert broken.resolve() == broken and broken.read_bytes() == original and not broken.samefile(asset)
    broken.rename(data / "held.afm")
    broken.touch(exist_ok=False)
    for case in ("missing", "repair"):
        folder = data / case
        env = {
            k: v
            for k, v in os.environ.items()
            if k
            not in {
                "DISPLAY",
                "WAYLAND_DISPLAY",
                "XAUTHORITY",
                "SDL_VIDEODRIVER",
                "SDL_VIDEO_DRIVER",
                "PYTHONPATH",
                "AF_TEST_LAUNCH",
                "AF_USER_DIR",
            }
        }
        # A local Editor build has RPATHs relative to its original checkout.
        # Resolve the fixture's plugins explicitly after moving it to a new depth.
        libs = [*sorted(copy.glob("Plugins/*/Binaries/Linux"))]
        libs.extend(
            engine / "Plugins/Runtime" / p / "Binaries/Linux"
            for p in ("HairStrands", "ProceduralMeshComponent")
        )
        assert libs and all(p.is_dir() for p in libs)
        search = [str(p) for p in libs]
        if env.get("LD_LIBRARY_PATH"):
            search.append(env["LD_LIBRARY_PATH"])
        env.update(
            AF_QA=str(folder),
            AF_TEST="shoal_entry",
            AF_ROOM_TEST=case,
            AF_LAYOUT="us",
            UE=str(editor),
            LD_LIBRARY_PATH=os.pathsep.join(search),
        )
        run = subprocess.run(
            [sys.executable, "-IB", root / "Tests/Desktop.py", copy / "Tools/view.sh"], env=env, check=False
        )
        assert not (folder / "local.auth").exists() and asset.read_bytes() == original
        if a.evidence:
            target = a.evidence / case
            target.mkdir()
            for path in folder.glob("Budget*.png"):
                shutil.copyfile(path, target / path.name)
        log = (folder / "game.log").read_text(errors="replace")
        if run.returncode:
            print(
                [
                    s[-185:]
                    for s in log.splitlines()
                    if any(
                        token in s
                        for token in (
                            "SHOAL room:",
                            "SHOAL CLOSED",
                            "AF Missing motion data",
                            "dlopen failed",
                            "Fatal error",
                        )
                    )
                ][-8:],
                flush=True,
            )
        assert run.returncode == 0, (case, run.returncode)
        assert log.count("SHOAL room: missing lab data") == 2 and "LogExit: Exiting." in log, case
        assert not any(
            m in log
            for m in (
                "Fatal X11",
                "Ensure condition failed",
                ": Error:",
                "null PlayerInput",
                "Failed to compile Material",
            )
        )
        assert log.count("AF READY: two athletes") == int(case == "repair")
        assert broken.read_bytes() == (original if case == "repair" else b"")
        print("PASS", case, "two refused returns, retained coast and clean shutdown", flush=True)
assert asset.read_bytes() == original
