"""Exercise the exact released 0.7/0.8 installers and the preview on disposable projects only."""

import argparse
import hashlib
import io
import json
import os
import shutil
import subprocess as sp
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
CHECK = HERE / "checkpoint.py"
OLD = {
    "0.7.0": "b817918ab110b33ed4f885464045a6a8083045cd0af3c58befaaab4d3dc21de7",
    "0.8.0": "dfd02d7348cb010e8a7787defd2238abd145a0b825733f531c701f4845104801",
}
PREVIEW = "7943778197899bc1542f981e54722833a68eb108ff0d40b6777cef0e051ca8bd"


def unpack(archive, expected, target):
    assert archive.is_file() and not archive.is_symlink() and archive.stat().st_size <= 1_000_000
    data = archive.read_bytes()
    assert hashlib.sha256(data).hexdigest() == expected
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        package.extractall(target)
    return target / "Afterform-Kit"


def snapshot(folder):
    def fingerprint(p):
        if p.is_symlink():
            return ("link", os.readlink(p))
        if p.is_file():
            return ("file", p.stat().st_mtime_ns, p.stat().st_ino, p.read_bytes())
        return (p.lstat().st_mode, p.lstat().st_mtime_ns)

    return {p.relative_to(folder): fingerprint(p) for p in [folder, *folder.rglob("*")]}


class Checkpoint(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="Two projects ")
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name)
        self.stage = self.base / "Scratch folder"
        self.stage.mkdir()
        self.live = self.base / "Game with edits"
        self.live.mkdir()
        self.project = self.live / "ReservedName.uproject"
        self.project.write_bytes(b'{"EngineAssociation":"5.9","FileVersion":3}\n')
        self.fork = self.base / "Local build"
        self.other = self.fork / self.project.name
        self.kit = args.kit.absolute()

    def install(self, version, *layers):
        package = self.kit if version == "0.9.0" else getattr(args, "v" + version[2])
        kit = unpack(package, PREVIEW if version == "0.9.0" else OLD[version], self.base / version)
        sp.run(
            [sys.executable, "-IB", kit / "Tools/Shore/install.py", self.project, *layers, "--apply"],
            check=True,
            stdout=sp.PIPE,
            cwd=self.base,
        )
        cfg = json.loads(self.project.read_bytes())
        cfg["Plugins"].append({"Name": "GameSide", "Enabled": True})
        cfg["Description"] = "Never share this project description"
        self.project.write_bytes(b"\xef\xbb\xbf" + json.dumps(cfg).encode() + b"\r\n")
        self.local = self.live / "Plugins/GameSide/Source/GameSide/Private/Content/Local.cpp"
        self.local.parent.mkdir(parents=True)
        self.local.write_bytes(b"// Local work stays in this project.\n")
        (self.live / "Plugins/GameSide/GameSide.uplugin").write_bytes(b'{"FileVersion":3}')
        self.settings = self.live / "Config/DefaultGame.ini"
        self.settings.parent.mkdir()
        self.settings.write_bytes(b"[World]\nCurrent=5\n")
        self.source = self.live / "Source/Local.h"
        self.source.parent.mkdir()
        self.source.write_bytes(b"// game-owned header, never compile on preview\n")
        self.hand = self.live / ".afterform/extensions/test.json"
        self.hand.parent.mkdir(parents=True)
        self.hand.write_bytes(
            b'{"id":"game","version":1,"capabilities":["contact"],"providers":["ordinary"]}'
        )
        self.record = self.live / "Saved/AfterformInstall/manifest.json"

    def build_copy(self):
        shutil.copytree(self.live, self.fork, ignore=shutil.ignore_patterns("Saved"))
        return self.other

    def check(self, *extra, code=0, project=None, scratch=None, text=False):
        self.assertTrue(CHECK.is_file(), "Missing read-only update rehearsal")
        before = {p: snapshot(p) for p in (self.live, self.fork) if p.is_dir()}
        cmd = [
            sys.executable,
            "-IB",
            CHECK,
            project or self.project,
            "--kit",
            self.kit,
            "--scratch",
            scratch or self.stage,
            *extra,
        ]
        if not text:
            cmd.append("--json")
        response = sp.run(cmd, check=False, capture_output=True, text=True, timeout=30, cwd=self.base)
        self.assertEqual(list(self.stage.iterdir()), [], "scratch data left behind")
        self.assertEqual({p: snapshot(p) for p in before}, before, "an input was modified")
        for word in ("ReservedName", "Never share", str(self.base), "GameSide", "Local.cpp", "Traceback"):
            self.assertNotIn(word, response.stdout + response.stderr)
        self.assertEqual(response.returncode, code, response.stdout + response.stderr)
        self.assertEqual(response.stderr, "")
        if text:
            return response.stdout
        result = json.loads(response.stdout)
        self.assertEqual(result["schema"], 1)
        self.assertEqual(result["runtime"], "not_checked")
        self.assertFalse(result["writes_to_inputs"])
        return result

    def test_build_copy_is_not_the_managed_project(self):
        self.install("0.8.0", "core", "hair", "extensions", "environment", "dynamics")
        self.build_copy()
        self.assertFalse((self.fork / "Saved").exists())
        (self.fork / "Source/Local.h").write_bytes(b"// unpublished change\n")
        r = self.check("--copy", self.other, code=4)
        self.assertEqual(r["result"], "rehearsed")
        self.assertEqual(r["installed"], "0.8.0")
        self.assertEqual(r["kit"], "0.9.0")
        self.assertEqual(r["stock_files"], 40)
        self.assertEqual(
            r["layers"],
            [
                "AfterformCore",
                "AfterformDynamics",
                "AfterformEnvironment",
                "AfterformExtensions",
                "AfterformHair",
            ],
        )
        self.assertTrue(r["descriptor_changed"])
        self.assertEqual(r["manifests"], 1)
        self.assertEqual(r["copy"]["stock"], "matches_install")
        self.assertFalse(r["copy"]["has_receipt"])
        self.assertEqual(r["copy"]["game_differences"], 1)
        self.assertEqual(r["copy"]["areas"], {"source": 1})
        self.assertEqual(r["copy"]["stock_differences"], 0)
        self.assertEqual(r["copy"]["candidate_differences"], 26)
        self.assertEqual(r["changed_stock_files"], 26)
        self.assertEqual(r["next"], "preserve_copy_edits")
        self.assertEqual(
            r["rehearsal"],
            {
                "updated": "0.9.0",
                "restored": "0.8.0",
                "game_preserved": True,
                "receipt_restored": True,
                "modules_restored": True,
            },
        )
        self.assertIn("Preserve", self.check("--copy", self.other, code=4, text=True))

    def test_from_public_seven(self):
        self.install("0.7.0", "environment")
        r = self.check()
        self.assertEqual(r["result"], "rehearsed")
        self.assertEqual(r["layers"], ["AfterformCore", "AfterformEnvironment"])
        self.assertEqual(r["rehearsal"]["restored"], "0.7.0")
        self.assertGreater(r["changed_stock_files"], 0)
        self.assertEqual(r["next"], "review_at_checkpoint")

    def test_current_never_means_loaded(self):
        self.install("0.9.0", "extensions")
        self.build_copy()
        r = self.check("--copy", self.other)
        self.assertEqual(r["result"], "current")
        self.assertIsNone(r["rehearsal"])
        self.assertEqual(r["layers"], ["AfterformExtensions"])
        self.assertEqual(r["next"], "verify_runtime")
        self.assertEqual(r["changed_stock_files"], 0)
        self.assertEqual(r["copy"]["game_differences"], 0)
        self.assertEqual(self.check(project=self.other, code=2)["reason"], "missing_receipt")

    def test_game_plugin_needing_migration(self):
        self.install("0.8.0", "extensions")
        self.local.write_bytes(b"bool Fixture::AdvanceAfterformExtension_Implementation(float Seconds);\n")
        r = self.check(code=3)
        self.assertEqual(r["result"], "migration_required")
        self.assertEqual(r["next"], "review_provider")
        self.assertEqual(r["legacy_files"], 1)
        self.assertIsNone(r["rehearsal"])

        self.build_copy()
        (self.fork / "Config/DefaultGame.ini").write_bytes(b"[World]\nCurrent=6\n")
        r = self.check("--copy", self.other, code=3)
        self.assertEqual(r["result"], "migration_required")
        self.assertEqual(r["next"], "review_provider")
        self.assertIsNone(r["rehearsal"])
        self.assertEqual(r["copy"]["game_differences"], 1)
        self.assertEqual(r["copy"]["areas"], {"config": 1})

    def test_stale_copy(self):
        self.install("0.8.0", "core")
        self.build_copy()
        p = next((self.fork / "Plugins/AfterformCore/Source").rglob("*.h"))
        p.write_bytes(p.read_bytes() + b"// In this copy only.\n")
        r = self.check("--copy", self.other, code=4)
        self.assertEqual(r["copy"]["stock"], "different")
        self.assertEqual(r["copy"]["game_differences"], 0)
        self.assertEqual(r["next"], "review_copy_stock")
        self.assertIsNotNone(r["rehearsal"])
        p.write_bytes((self.live / p.relative_to(self.fork)).read_bytes())
        (self.fork / self.settings.relative_to(self.live)).write_bytes(b"[World]\nCurrent=6\n")
        self.assertEqual(self.check("--copy", self.other, code=4)["copy"]["game_differences"], 1)

    def test_copy_already_uses_kit_identified_not_applied(self):
        self.install("0.8.0", "hair")
        self.build_copy()
        x = unpack(self.kit, PREVIEW, self.base / "new")
        for name in ("AfterformHair", "AfterformCore"):
            shutil.copytree(x / "Plugins" / name, self.fork / "Plugins" / name, dirs_exist_ok=True)
        r = self.check("--copy", self.other, code=4)
        self.assertEqual(r["copy"]["stock"], "matches_kit")
        self.assertEqual(r["copy"]["candidate_differences"], 0)
        self.assertEqual(r["copy"]["stock_differences"], r["changed_stock_files"])
        self.assertEqual(r["next"], "review_copy_stock")

    def test_detect_unsaved_areas_without_paths(self):
        self.install("0.8.0", "core")
        self.build_copy()
        (self.fork / self.local.relative_to(self.live)).unlink()
        (self.fork / "Source/New.cpp").write_bytes(b"// Only on the other side.\n")
        (self.fork / self.settings.relative_to(self.live)).write_bytes(b"[World]\nCurrent=9\n")
        (self.fork / self.hand.relative_to(self.live)).unlink()
        self.other.write_bytes(self.project.read_bytes() + b"\n")
        r = self.check("--copy", self.other, code=4)
        self.assertEqual(
            r["copy"]["areas"], {"project": 1, "source": 1, "config": 1, "plugins": 1, "extensions": 1}
        )
        self.assertNotIn("New.cpp", json.dumps(r))
        self.assertEqual(r["copy"]["game_differences"], 5)

    def test_project_plugin_prefix_is_not_an_inventory(self):
        self.install("0.8.0", "core")
        plugin = self.live / "Plugins/AfterformGameBridge"
        (plugin / "Content").mkdir(parents=True)
        (plugin / "AfterformGameBridge.uplugin").write_bytes(b'{"FileVersion":3}')
        asset = plugin / "Content/Test.uasset"
        asset.write_bytes(b"not source")
        self.build_copy()
        (self.fork / asset.relative_to(self.live)).write_bytes(b"different asset")
        self.assertEqual(self.check("--copy", self.other)["copy"]["game_differences"], 0)
        (self.fork / plugin.relative_to(self.live) / "New.cpp").write_bytes(b"// copy only")
        self.assertEqual(self.check("--copy", self.other, code=4)["copy"]["areas"], {"plugins": 1})

    def test_inaccessible_extensions_are_not_absent(self):
        self.install("0.8.0", "core")
        self.build_copy()
        self.hand.unlink()
        blocked = self.fork / ".afterform"
        previous = blocked.stat().st_mode
        blocked.chmod(0)
        try:
            if os.access(blocked, os.X_OK):
                self.skipTest("requires an unprivileged user")
            response = sp.run(
                [
                    sys.executable,
                    "-IB",
                    CHECK,
                    self.project,
                    "--copy",
                    self.other,
                    "--json",
                    "--kit",
                    self.kit,
                    "--scratch",
                    self.stage,
                ],
                check=False,
                capture_output=True,
                timeout=30,
            )
            self.assertEqual(response.returncode, 2, response.stdout)
            self.assertEqual(json.loads(response.stdout)["result"], "blocked")
            self.assertEqual(response.stderr, b"")
            self.assertFalse(list(self.stage.iterdir()))
        finally:
            blocked.chmod(previous)

    def test_newer_install_is_not_a_broken_rollback(self):
        # Construct a later-version fixture from the real installer in disposable storage.
        kit = unpack(self.kit, PREVIEW, self.base / "later")
        inventory = kit / "Plugins/Afterform-SHA256.json"
        index = json.loads(inventory.read_bytes())
        for name, entries in index.items():
            descriptor = kit / "Plugins" / name / (name + ".uplugin")
            data = json.loads(descriptor.read_bytes())
            data["VersionName"] = "0.10.0"
            descriptor.write_bytes(json.dumps(data).encode())
            entries[descriptor.name] = hashlib.sha256(descriptor.read_bytes()).hexdigest()
        inventory.write_bytes(json.dumps(index).encode())
        sp.run(
            [sys.executable, "-IB", kit / "Tools/Shore/install.py", self.project, "core", "--apply"],
            cwd=self.base,
            check=True,
            stdout=sp.PIPE,
        )
        self.assertEqual(self.check(code=2)["reason"], "downgrade_refused")

    def test_existing_chain_and_protected_backup(self):
        self.install("0.7.0", "environment")
        kit = unpack(self.kit, PREVIEW, self.base / "new")
        sp.run(
            [sys.executable, "-IB", kit / "Tools/Shore/install.py", self.project, "--update", "--apply"],
            check=True,
            stdout=sp.PIPE,
            cwd=self.base,
        )
        current = self.check()
        self.assertEqual(current["result"], "current")
        self.assertEqual(current["rollback"], "0.7.0")
        saved = self.record.parent / json.loads(self.record.read_bytes())["rollback"]["directory"]
        (saved / "undescribed").mkdir()
        self.assertEqual(self.check(code=2)["reason"], "rollback_record_failed")
        (saved / "undescribed").rmdir()
        (saved / "manifest.json").write_bytes(b"{}")
        self.assertEqual(self.check(code=2)["reason"], "rollback_record_failed")

    def test_generated_libraries_do_not_determine_loaded_version(self):
        self.install("0.8.0", "environment")
        self.build_copy()
        for root, message in ((self.live, b"first"), (self.fork, b"second")):
            cache = root / "Plugins/AfterformCore/Binaries/Linux"
            cache.mkdir(parents=True)
            (cache / "build.note").write_bytes(message)
        r = self.check("--copy", self.other)
        self.assertEqual(r["copy"]["stock"], "matches_install")
        self.assertEqual(r["copy"]["game_differences"], 0)
        self.assertEqual(r["runtime"], "not_checked")

    def test_manual_edit_to_stock_never_approved(self):
        self.install("0.8.0", "environment")
        p = next((self.live / "Plugins/AfterformCore/Source").rglob("*.h"))
        p.write_bytes(p.read_bytes() + b"// locally edited\n")
        r = self.check(code=2)
        self.assertEqual(r["result"], "blocked")
        self.assertEqual(r["reason"], "local_stock_changes")

    def test_stop_on_interrupted_update_or_damaged_receipt(self):
        self.install("0.8.0", "core")
        m = self.record.parent / "updating"
        m.mkdir()
        self.assertEqual(self.check(code=2)["reason"], "update_in_progress")
        m.rmdir()
        self.record.write_bytes(b"not a matching receipt")
        self.assertEqual(self.check(code=2)["result"], "blocked")

    def test_dual_role_workdir_and_redirects(self):
        self.install("0.8.0", "core")
        self.build_copy()
        for path in (self.live, self.fork / "Source"):
            self.assertEqual(
                self.check("--copy", self.other, scratch=path, code=2)["reason"], "scratch_inside_project"
            )
        self.assertEqual(self.check("--copy", self.project, code=2)["reason"], "independent_copy_required")
        link = self.live / "Source/bad.h"
        link.symlink_to(self.base / "nothing")
        self.assertEqual(self.check(code=2)["result"], "blocked")
        link.unlink()
        fifo = self.live / "Source/socket.cpp"
        os.mkfifo(fifo)
        self.assertEqual(self.check(code=2)["result"], "blocked")

    def test_parent_navigation_must_not_select_a_different_game(self):
        self.install("0.8.0", "core")
        self.build_copy()
        marker = self.fork / "Inner"
        marker.mkdir()
        link = self.live / "Build"
        link.symlink_to(marker, target_is_directory=True)
        ambiguous = link / ".." / self.project.name
        # On disk this names an unmanaged working copy. A lexical abspath() points
        # at the managed game instead. Never report that the wrong project passed.
        self.assertEqual(ambiguous.resolve(), self.other)
        self.assertEqual(Path(os.path.abspath(ambiguous)), self.project)
        self.assertEqual(self.check(project=ambiguous, code=2)["result"], "blocked")
        ordinary = self.live / "Source" / ".." / self.project.name
        self.assertEqual(self.check(project=ordinary)["result"], "rehearsed")

    def test_cache_redirection_prevents_a_false_green(self):
        self.install("0.8.0", "core")
        cache = self.live / "Plugins/AfterformCore/Intermediate"
        cache.mkdir()
        (cache / "local-build").symlink_to(self.base / "removed")
        self.assertEqual(self.check(code=2)["result"], "blocked")

    def test_invalid_handoff_and_empty_subdir(self):
        self.install("0.8.0", "core", "extensions")
        self.hand.write_bytes(self.hand.read_bytes()[:-1] + b',"version":1}')
        self.assertEqual(self.check(code=2)["reason"], "invalid_manifest")
        self.hand.unlink()
        (self.hand.parent / "nested").mkdir()
        self.assertEqual(self.check(code=2)["reason"], "invalid_manifest")

    def test_wrong_kit_is_not_executed(self):
        self.install("0.8.0", "core")
        self.kit = args.v8.absolute()
        self.assertEqual(self.check(code=2)["reason"], "unexpected_kit")

    def test_bad_arguments_are_private(self):
        for extra in (
            (self.other,),
            ("--cop", self.other),
            ("--unknown=" + str(self.other),),
            ("--copy",),
            ("--apply",),
            ("--update",),
            ("--rollback",),
            ("--ack-legacy-provider",),
        ):
            with self.subTest(extra=extra):
                self.assertEqual(
                    self.check(*extra, code=2),
                    {
                        "schema": 1,
                        "result": "blocked",
                        "reason": "invalid_arguments",
                        "runtime": "not_checked",
                        "writes_to_inputs": False,
                    },
                )

    def test_no_live_install_flags(self):
        self.install("0.8.0", "core")
        before = snapshot(self.live)
        for flag in (self.other, "--apply", "--update", "--rollback", "--ack-legacy-provider"):
            result = sp.run(
                [sys.executable, "-IB", CHECK, self.project, "--kit", self.kit, flag],
                capture_output=True,
                check=False,
                timeout=30,
            )
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")
            self.assertEqual(result.stderr, b"Blocked: missing or unrecognized arguments. See --help.\n")
        self.assertEqual(before, snapshot(self.live))

    def test_standalone_usage_and_help(self):
        cmd = [sys.executable, "-IB", CHECK]
        for extra in (("--json",), ("--json", "--apply"), ("--copy", "--json")):
            result = sp.run([*cmd, *extra], cwd=self.base, capture_output=True, check=False, timeout=30)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stderr, b"")
            self.assertEqual(json.loads(result.stdout)["reason"], "invalid_arguments")
        help_text = sp.run([*cmd, "--help"], cwd=self.base, capture_output=True, check=True, timeout=30)
        self.assertIn(b"--copy", help_text.stdout)
        self.assertIn(b"--json", help_text.stdout)
        self.assertEqual(help_text.stderr, b"")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("kit", "v7", "v8"):
        parser.add_argument("--" + key, type=Path, required=True)
    args, selected = parser.parse_known_args()
    unittest.main(argv=[sys.argv[0], *selected])
