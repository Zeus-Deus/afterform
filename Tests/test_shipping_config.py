"""Check the actual Linux player built by UAT, not the editor's source configuration."""

import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def require(condition, reason):
    if not condition:
        raise SystemExit(reason)


def check(linux):
    engine = Path(os.environ.get("UE_ROOT", Path.home() / "Applications/UE_5.9"))
    if not engine.exists():
        engine = Path.home() / "Downloads/UnrealEngine-5.9.0"
    tool = engine / "Engine/Binaries/Linux/UnrealPak"
    pak = linux / "Afterform/Content/Paks/Afterform-Linux.pak"
    require(tool.is_file() and os.access(tool, os.X_OK), "Missing UE 5.9 Linux UnrealPak")
    require(pak.is_file() and not pak.is_symlink(), "Missing or redirected player configuration archive")
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        folder = root / "input"
        folder.mkdir()
        local = folder / pak.name
        local.symlink_to(pak.resolve())
        # UE 5.9's Linux extractor joins the final component with a literal backslash.
        # Support both spellings in this private directory, never in the release tree.
        (root / (folder.name + "\\" + pak.name)).symlink_to(local)
        output = root / "extracted"
        output.mkdir()
        result = subprocess.run(
            [str(tool), "-Extract", str(local), str(output), "-Filter=*.ini", "-unattended",
             "-NoAnalytics", "-NoCrashReports", "-NoSound", "-UserDir=" + str(root / "profile")],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False, timeout=120,
        )
        summary = re.search(rb"Finished extracting (\d+) \(including 0 errors\)", result.stdout)
        require(result.returncode == 0 and summary, "UnrealPak did not finish extracting player configuration")
        files = sorted(output.rglob("*.ini"))
        require(len(files) == int(summary[1]) and (output / "Engine/Config/BaseEngine.ini").is_file()
                and (output / "Afterform/Config/DefaultGame.ini").is_file(), "Incomplete player configuration")
        blocked = re.compile(
            r"(?im)^\s*\[\s*(?:/Script/MetaHumanSDKEditor\.MetaHuman(?:CloudServices|SDK)Settings"
            r"|StudioTelemetry\.Provider\.Horde)\s*\]|\b(?:ClientCredentialsSecret|APIKeyET)\s*="
        )
        violations = []
        for path in files:
            require(not path.is_symlink() and path.resolve().is_relative_to(output.resolve()), "Redirected config")
            data = path.read_bytes()
            encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
            if blocked.search(data.decode(encoding)):
                violations.append(path.name)
        # Do not log any matching line or value.
        require(not violations, "Editor service settings in cooked config: " + ", ".join(violations))
        print("PASS", len(files), "cooked INI files without editor cloud or telemetry settings")


if __name__ == "__main__":
    require(len(sys.argv) == 2, "Specify the Linux build directory")
    check(Path(sys.argv[1]))
