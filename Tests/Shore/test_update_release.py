"""Optional offline upgrade round trip. Supply the original plugin ZIPs from 0.7 through 0.11."""

import argparse
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Pins cover the exact distributed installers and their original source. Neither
# a relabelled checkout nor an unrelated ZIP should ever run in this fixture.
PINS = {
    "66f2b0085fa31951390190d4177083658bb59d39409e889028305267ccce9974": "0.11.0",
    "6be14fb589bda387e0f37949d0681c9eaa1eaf9b4910fde8e98ed883f5f0fdfc": "0.10.0",
    "b817918ab110b33ed4f885464045a6a8083045cd0af3c58befaaab4d3dc21de7": "0.7.0",
    "dfd02d7348cb010e8a7787defd2238abd145a0b825733f531c701f4845104801": "0.8.0",
    "7943778197899bc1542f981e54722833a68eb108ff0d40b6777cef0e051ca8bd": "0.9.0",
}


def files(folder):
    return {f.relative_to(folder): f.read_bytes() for f in folder.rglob("*") if f.is_file()}


def verify(archive):
    if not archive.is_file() or archive.stat().st_size > 2_000_000:
        raise ValueError("Supply an original release plugin ZIP")
    data = archive.read_bytes()
    version = PINS.get(hashlib.sha256(data).hexdigest())
    if version is None:
        raise ValueError("Unrecognized release bytes; no installer executed")
    with tempfile.TemporaryDirectory(prefix="Afterform upgrade ") as td:
        base = Path(td)
        with zipfile.ZipFile(io.BytesIO(data)) as package:
            package.extractall(base)
        historical = base / "Afterform-Kit"
        layers = ["core", "cloth", "dynamics", "environment", "hair", "interaction"]
        if version != "0.7.0":
            layers.append("extensions")
        if version in ("0.10.0", "0.11.0"):
            layers.extend(("motion", "face"))
        expected = {"Afterform" + s.title() for s in layers}
        assert expected == {p.stem for p in (historical / "Plugins").glob("*/*.uplugin")}
        for selected in (["environment"], layers):
            game = base / ("Test" + str(len(selected)))
            game.mkdir()
            project = game / "Harbour.uproject"
            project.write_text('{"FileVersion":3,"EngineAssociation":"5.9"}')

            def run(*flags, kit=ROOT, project=project):
                result = subprocess.run(
                    [sys.executable, "-IB", kit / "Tools/Shore/install.py", project, *flags],
                    cwd=base,
                    capture_output=True,
                    text=True,
                    timeout=30,
                    check=False,
                )
                assert result.returncode == 0, (flags, result.stdout, result.stderr)
                return result.stdout

            run(*selected, "--apply", kit=historical)
            managed = {"AfterformCore", "AfterformEnvironment"} if len(selected) == 1 else expected
            plugins = game / "Plugins"
            assert {p.name for p in plugins.iterdir()} == managed
            original = files(plugins)
            assert original == {
                f: blob for f, blob in files(historical / "Plugins").items() if f.parts[0] in managed
            }
            # Typical game changes after installation, not inside a stock layer.
            source = plugins / "LocalTide/Source/LocalTide/Private/Content/Current.cpp"
            source.parent.mkdir(parents=True)
            source.write_bytes(b"// Owned by this game.\r\n")
            cfg = json.loads(project.read_bytes())
            cfg["Plugins"].append({"Name": "LocalTide", "Enabled": True})
            project.write_bytes((json.dumps(cfg, indent=3) + "\r\n").encode())
            before = files(game)
            info = json.loads(run("--status", "--json"))
            assert (
                info["installed"] == version
                and info["status"] == "update_available"
                and info["descriptor_changed"]
            )
            assert set(info["plugins"]) == managed and info["rollback"] is None
            assert "update_available" in run("--update") and files(game) == before
            run("--update", "--apply")
            now = json.loads(run("--status", "--json"))
            assert (
                now["status"] == "current"
                and now["installed"] == info["kit"]
                and now["rollback"] == version
            )
            assert set(now["plugins"]) == managed and {p.name for p in plugins.iterdir()} == managed | {
                "LocalTide"
            }
            current = {k: v for k, v in files(plugins).items() if k.parts[0] in managed}
            assert current != original and {k.parts[0] for k in current} == managed
            assert all((ROOT / "Plugins" / k).read_bytes() == v for k, v in current.items())
            assert source.read_bytes() == before[source.relative_to(game)]
            assert project.read_bytes() == before[project.relative_to(game)]
            updated = files(game)
            assert "rollback" in run("--rollback") and updated == files(game)
            run("--rollback", "--apply")
            assert json.loads(run("--status", "--json")) == info
            # Extra archived displaced folders are expected. Every pre-existing byte must match.
            after = files(game)
            assert all(after.get(f) == b for f, b in before.items())
            assert files(plugins) == {
                Path(*k.parts[1:]): v for k, v in before.items() if k.parts[0] == "Plugins"
            }
            print(
                "PASS",
                version,
                "->",
                now["installed"],
                "->",
                version,
                len(managed),
                "modules, exact rollback and preserved local plugin",
            )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zips", type=Path, nargs="+")
    for path in parser.parse_args().zips:
        verify(path)
