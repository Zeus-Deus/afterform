"""Exercise the published installer in an isolated source kit and UE project."""

import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
NAMES = ['Afterform' + layer for layer in ('Core', 'Dynamics', 'Hair', 'Cloth', 'Interaction', 'Environment', 'Extensions', 'Motion', 'Face')]


def snapshot(folder):
    return {p.relative_to(folder): p.read_bytes() for p in folder.rglob('*') if p.is_file()}


class Updates(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='Update test ')
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.kit = base / 'Kit'
        self.script = self.kit / 'Tools/Shore/install.py'
        self.script.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / 'Tools/Shore/install.py', self.script)
        # Model a source extraction, even when running this test from the plugin kit.
        self.descriptor = self.kit / 'Afterform.uproject'
        self.descriptor.write_text('{"FileVersion":3,"Modules":[{"Name":"Afterform","Type":"Runtime"}]}')
        for name in NAMES:
            src = ROOT / 'Plugins' / name
            dst = self.kit / 'Plugins' / name
            shutil.copytree(src / 'Source', dst / 'Source')
            shutil.copyfile(src / (name + '.uplugin'), dst / (name + '.uplugin'))
        self.release('0.8.0')
        self.game = base / 'Game'
        self.game.mkdir()
        self.u = self.game / 'Game.uproject'
        self.original = b'{"EngineAssociation":"5.9", "FileVersion":3}'
        self.u.write_bytes(self.original)
        self.plugins = self.game / 'Plugins'
        self.store = self.game / 'Saved/AfterformInstall'
        self.manifest = self.store / 'manifest.json'
        self.cli('hair', 'extensions', '--apply')
        self.release('0.10.0')

    def release(self, version):
        for desc in (self.kit / 'Plugins').glob('*/*.uplugin'):
            desc.write_text(json.dumps({**json.loads(desc.read_bytes()), 'VersionName': version}))

    def load_installer(self):
        spec = importlib.util.spec_from_file_location('installer', self.script)
        assert spec and spec.loader
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        return installer

    def cli(self, *args, ok=True):
        c = subprocess.run([sys.executable, '-B', self.script, self.u, *args], text=True, capture_output=True)
        self.assertNotIn('Traceback', c.stderr)
        self.assertEqual(c.returncode == 0, ok, (args, c.stdout, c.stderr))
        return c.stdout + c.stderr

    def customize(self):
        cfg = json.loads(self.u.read_bytes())
        cfg['Plugins'].append({'Name': 'MyProvider', 'Enabled': True})
        cfg['Description'] = 'Project-specific edits'
        self.u.write_bytes(b'\xef\xbb\xbf' + json.dumps(cfg).encode() + b'\r\n')
        for name in ('MyProvider', 'AfterformDynamics', 'AfterformWaterAdapter'):
            (self.plugins / name).mkdir()
            (self.plugins / name / 'mine.txt').write_bytes(b'unmanaged')

    def test_read_only_status(self):
        self.customize()
        before = snapshot(self.game)
        status = json.loads(self.cli('--status', '--json'))
        self.assertEqual(status['installed'], '0.8.0')
        self.assertEqual(status['kit'], '0.10.0')
        self.assertEqual(status['plugins'], ['AfterformCore', 'AfterformExtensions', 'AfterformHair'])
        self.assertTrue(status['descriptor_changed'])
        self.assertEqual(status['status'], 'update_available')
        self.assertIn('0.8.0', self.cli('--status'))
        self.cli('--status', '--apply', ok=False)
        self.assertEqual(snapshot(self.game), before)

    def blocked(self, *args):
        before = snapshot(self.game)
        status = json.loads(self.cli('--status', '--json', ok=False))
        self.assertEqual(status['status'], 'blocked')
        self.assertTrue(status['reason'])
        if args:
            self.cli(*args, '--apply', ok=False)
        self.assertEqual(snapshot(self.game), before)

    def test_receipt_identity_and_enabled_references(self):
        receipt = self.manifest.read_bytes()
        original = json.loads(receipt)
        for change in ({'plugins': {}}, {'file': 'Other.uproject'}, {'applied': '0' * 64}, {'plugins': []},
                       {'plugins': {'../Source': {}}}, {'plugins': {'AfterformCore': original['plugins']['AfterformCore']}},
                       {'rollback': {'directory': '../Other'}}, {'extra': []}):
            with self.subTest(change=change):
                self.manifest.write_text(json.dumps({**original, **change}))
                self.blocked()
        self.manifest.write_bytes(receipt[:-1] + b', "file": "Game.uproject"}')
        self.blocked()
        self.manifest.unlink()
        self.assertIn('unmanaged', self.cli('--status', ok=False).lower())
        self.manifest.write_bytes(receipt)
        config = json.loads(self.u.read_bytes())
        refs = config['Plugins']
        for changed in (refs[1:], refs + [refs[0]], [dict(refs[0], Enabled=1), *refs[1:]],
                        [dict(refs[0], Enabled=False), *refs[1:]], refs + [None]):
            self.u.write_text(json.dumps(dict(config, Plugins=changed)))
            self.blocked()
        self.u.write_text(json.dumps(config))
        (self.store / 'original.uproject.bak').write_bytes(b'{}')
        self.blocked()

    def test_release_integrity(self):
        self.release('0.6.10')
        self.blocked('--update')
        self.release('0.8.0')
        src = self.kit / 'Plugins/AfterformHair'
        extra = src / 'Source/edited.h'
        extra.write_text('same version with different sources')
        self.blocked('--update')
        extra.unlink()
        self.release('0.10.0')
        desc = src / 'AfterformHair.uplugin'
        valid = json.loads(desc.read_bytes())
        for change in ({'Modules': []}, {'Modules': [{'Name': 'Other', 'Type': 'Runtime'}]},
                       {'VersionName': '0.10.0-beta'}, {'VersionName': '1.0.0'}, {'VersionName': 5},
                       {'VersionName': '0.010.0'}, {'VersionName': '0.10'}, {'Plugins': []}):
            desc.write_text(json.dumps({**valid, **change}))
            self.blocked('--update')
        desc.write_text(json.dumps(valid))
        rule = next(src.rglob('*.Build.cs'))
        rule.unlink()
        self.blocked('--update')

    def test_local_changes_and_redirection(self):
        src = self.plugins / 'AfterformHair'
        edit = next(src.rglob('*.h'))
        old = edit.read_bytes()
        edit.write_bytes(b'local edits')
        self.blocked('--update')
        edit.unlink()
        self.blocked('--update')
        edit.write_bytes(old)
        extra = src / 'new.txt'
        extra.write_bytes(b'new')
        self.blocked('--update')
        extra.unlink()
        for link in (extra, self.kit / 'Plugins/AfterformHair/Source/link', src / 'Intermediate/link'):
            link.parent.mkdir(exist_ok=True)
            link.symlink_to(link.parent / 'missing')
            self.blocked('--update')
            link.unlink()
        for path in (self.manifest, self.store / 'original.uproject.bak', self.kit / 'Plugins', self.plugins, src):
            moved = path.with_suffix('.moved')
            path.rename(moved)
            path.symlink_to(moved)
            self.blocked('--update')
            path.unlink()
            moved.rename(path)

    def test_update_and_rollback_preserve_project(self):
        self.customize()
        original_receipt = self.manifest.read_bytes()
        before = snapshot(self.plugins)
        generated = self.plugins / 'AfterformHair/Binaries/old.dll'
        generated.parent.mkdir()
        generated.write_bytes(b'old build')
        descriptor = self.u.read_bytes()
        project = snapshot(self.game)
        self.cli('--update', '--app', ok=False)
        self.cli('--update', 'hair', '--apply', ok=False)
        self.cli('--update', '--undo', '--apply', ok=False)
        self.cli('--rollback', '--apply', ok=False)
        preview = self.cli('--update')
        self.assertIn('0.8.0', preview)
        self.assertIn('0.10.0', preview)
        self.assertEqual(snapshot(self.game), project)
        self.cli('--update', '--apply')
        self.assertEqual(self.u.read_bytes(), descriptor)
        self.assertFalse(generated.exists())
        self.assertTrue(list(self.store.rglob('old.dll')))
        status = json.loads(self.cli('--status', '--json'))
        self.assertEqual(status['status'], 'current')
        self.assertEqual(status['rollback'], '0.8.0')
        expected = dict(before)
        for name in status['plugins']:
            expected.update({Path(name) / p: data for p, data in snapshot(self.kit / 'Plugins' / name).items()})
        self.assertEqual(snapshot(self.plugins), expected)
        self.u.write_bytes(descriptor + b'  ')
        after = snapshot(self.game)
        self.cli('--undo', '--apply', ok=False)
        self.cli('--update', '--apply')
        self.assertIn('0.8.0', self.cli('--rollback'))
        self.assertEqual(snapshot(self.game), after)
        self.cli('--rollback', '--apply')
        self.assertEqual(self.manifest.read_bytes(), original_receipt)
        self.assertEqual(snapshot(self.plugins), before)
        self.assertEqual(self.u.read_bytes(), descriptor + b'  ')
        self.cli('--undo', '--apply', ok=False)
        self.cli('--rollback', '--apply', ok=False)

    def test_undo_after_update(self):
        self.cli('--update', '--apply')
        self.cli('--undo', '--apply')
        self.assertEqual(self.u.read_bytes(), self.original)
        self.assertEqual(snapshot(self.plugins), {})

    def test_provider_scan_distinguishes_source_folders_from_plugin_outputs(self):
        provider = self.plugins / 'Tools/Weather'
        provider.mkdir(parents=True)
        (provider / 'Weather.uplugin').write_text('{"FileVersion":3}')
        callback = 'bool UProvider::AdvanceAfterformExtension_Implementation(float Seconds)'
        expected = []
        for folder in ('Content', 'Binaries', 'Intermediate', 'Saved', 'DerivedDataCache'):
            for root in (self.game / 'Source/Game/Private', provider / 'Source/Weather/Private',
                         self.game, provider):
                path = root / folder / 'Provider.cpp'
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(callback)
                if root not in (self.game, provider):
                    expected.append(path.relative_to(self.game).as_posix())
        before = snapshot(self.game)
        info = json.loads(self.cli('--status', '--json'))
        self.assertEqual(info['legacy_providers'], sorted(expected))
        self.assertEqual(info['status'], 'migration_required')
        self.assertIn('--ack-legacy-provider', self.cli('--update', '--apply', ok=False))
        self.assertEqual(snapshot(self.game), before)

    def test_legacy_provider_is_not_silently_broken(self):
        paths = ['Source/Game/Solver.h', 'Plugins/Nested/Provider/Source/System.cpp']
        for path, code in zip(paths, ('virtual bool\n AdvanceAfterformExtension_Implementation(float Seconds) override;',
                                      'bool UProvider::AdvanceAfterformExtension_Implementation(float Seconds)')):
            p = self.game / path
            p.parent.mkdir(parents=True)
            p.write_text(code)
        before = snapshot(self.game)
        info = json.loads(self.cli('--status', '--json'))
        self.assertEqual(info['status'], 'migration_required')
        self.assertEqual(info['legacy_providers'], sorted(paths))
        plan = self.cli('--update')
        self.assertIn('CanAdvanceAfterformExtension', plan)
        self.assertIn('--ack-legacy-provider', plan)
        self.assertIn('--ack-legacy-provider', self.cli('--update', '--apply', ok=False))
        self.assertEqual(snapshot(self.game), before)
        self.cli('--update', '--apply', '--ack-legacy-provider')
        for path in paths:
            self.assertEqual((self.game / path).read_bytes(), before[Path(path)])
        info = json.loads(self.cli('--status', '--json'))
        self.assertEqual(info['status'], 'current')
        self.assertEqual(info['legacy_providers'], sorted(paths))
        status = self.cli('--status')
        self.assertIn('provider migration still required', status)
        for path in paths:
            self.assertIn(path, status)
        self.release('0.11.0')
        updated = snapshot(self.game)
        self.assertEqual(json.loads(self.cli('--status', '--json'))['status'], 'migration_required')
        self.assertIn('--ack-legacy-provider', self.cli('--update', '--apply', ok=False))
        self.assertEqual(snapshot(self.game), updated)
        self.cli('--rollback', '--apply')
        for path in paths:
            (self.game / path).write_text('bool CanAdvanceAfterformExtension_Implementation(float Seconds) const;\n'
                                          'void AdvanceAfterformExtension_Implementation(float Seconds);')
        self.cli('--update', '--apply')

    def test_receipt_cannot_expand_install_scope_or_weaken_undo(self):
        previous = json.loads(self.manifest.read_bytes())
        stray = self.plugins / 'AfterformHair/private.txt'
        stray.write_bytes(b'')
        previous['plugins']['AfterformHair']['private.txt'] = hashlib.sha256(b'').hexdigest()
        self.manifest.write_text(json.dumps(previous))
        self.blocked('--update')
        self.cli('--undo', '--apply', ok=False)
        self.assertTrue(stray.exists())
        self.manifest.write_text(json.dumps(dict(previous, plugins={})))
        self.cli('--undo', '--apply', ok=False)

    def test_recover_after_record_failure(self):
        installer = self.load_installer()
        self.customize()
        for operation in ('update', 'rollback'):
            if operation == 'rollback':
                self.cli('--update', '--apply')
            previous = self.manifest.read_bytes()
            before = snapshot(self.plugins)
            descriptor = self.u.read_bytes()
            atomic = installer.atomic
            def fail_once(path, data):
                if path == self.manifest and data != previous:
                    path.unlink()
                    raise OSError('injected failure')
                atomic(path, data)
            with patch.object(installer, 'atomic', fail_once), self.assertRaisesRegex(OSError, 'injected failure'):
                installer.run(self.u, [], True, False, **{operation: True})
            self.assertEqual(self.manifest.read_bytes(), previous)
            self.assertEqual(snapshot(self.plugins), before)
            self.assertEqual(self.u.read_bytes(), descriptor)
            self.cli('--status')

    def test_refuse_rollback_to_broken_history(self):
        self.cli('--update', '--apply')
        oldest = self.store / json.loads(self.manifest.read_bytes())['rollback']['directory']
        self.release('0.11.0')
        self.cli('--update', '--apply')
        shutil.rmtree(oldest)
        before = snapshot(self.game)
        self.assertIn('rollback backup', self.cli('--rollback', '--apply', ok=False))
        self.assertEqual(snapshot(self.game), before)
        self.blocked('--update')

    def test_recheck_older_backups_before_swapping_plugins(self):
        self.cli('--update', '--apply')
        oldest = self.store / json.loads(self.manifest.read_bytes())['rollback']['directory']
        self.release('0.11.0')
        self.cli('--update', '--apply')
        self.release('0.12.0')
        installer = self.load_installer()
        stage = installer.stage
        moved = oldest.with_name('offline')
        def move_backup(*args):
            stage(*args)
            oldest.rename(moved)
        before = snapshot(self.game)
        for operation in ('update', 'rollback'):
            with self.subTest(operation=operation):
                try:
                    with patch.object(installer, 'stage', move_backup), self.assertRaisesRegex(ValueError, 'rollback backup'):
                        installer.run(self.u, [], True, False, **{operation: True})
                finally:
                    moved.rename(oldest)
                self.assertEqual(snapshot(self.game), before)

    def test_backup_integrity(self):
        self.cli('--update', '--apply')
        receipt = self.manifest.read_bytes()
        link = json.loads(receipt)['rollback']
        backup = self.store / link['directory']
        source = next(backup.rglob('*.h'))
        for path in (backup / 'manifest.json', source, next(self.plugins.rglob('*.cpp'))):
            previous = path.read_bytes()
            path.write_bytes(previous + b' ')
            self.blocked('--rollback')
            path.write_bytes(previous)
        link_path = backup / 'AfterformHair/link'
        link_path.symlink_to(source)
        self.blocked('--rollback')
        link_path.unlink()
        extra = backup / 'AfterformOther'
        extra.mkdir()
        self.blocked('--rollback')
        extra.rmdir()
        self.cli('--rollback', '--apply')

    def test_mixed_install_and_interrupted_swap_fail_closed(self):
        desc = self.plugins / 'AfterformExtensions/AfterformExtensions.uplugin'
        old = desc.read_bytes()
        receipt = self.manifest.read_bytes()
        config = json.loads(receipt)
        desc.write_text(json.dumps({**json.loads(old), 'VersionName': '0.6.1'}))
        config['plugins']['AfterformExtensions'][desc.name] = hashlib.sha256(desc.read_bytes()).hexdigest()
        self.manifest.write_text(json.dumps(config))
        self.blocked('--update')
        desc.write_bytes(old)
        self.manifest.write_bytes(receipt)
        (self.store / 'updating').mkdir()
        self.blocked('--update')
        self.cli('--undo', '--apply', ok=False)

    def test_cannot_partially_update_an_unmanaged_dependency(self):
        self.cli('--undo', '--apply')
        self.release('0.8.0')
        core = self.plugins / 'AfterformCore'
        shutil.copytree(self.kit / 'Plugins/AfterformCore', core)
        self.u.write_text(json.dumps({'Plugins': [{'Name': core.name, 'Enabled': True}]}))
        self.cli('hair', '--apply')
        self.release('0.10.0')
        self.blocked('--update')

    def distribute(self):
        self.descriptor.unlink()
        plugins = self.kit / 'Plugins'
        index = plugins / 'Afterform-SHA256.json'
        inventory = {name: {p.as_posix(): hashlib.sha256(data).hexdigest()
                            for p, data in snapshot(plugins / name).items()} for name in NAMES}
        index.write_text(json.dumps(inventory))
        return index

    def test_missing_kit_inventory_blocks_install_and_update_not_recovery(self):
        index = self.distribute()
        before = snapshot(self.plugins)
        self.cli('--update', '--apply')
        self.assertEqual(json.loads(self.cli('--status', '--json'))['status'], 'current')
        index.unlink()
        with self.subTest(case='missing index alone'):
            self.blocked('--update')
        self.cli('--rollback', '--apply')
        self.assertEqual(snapshot(self.plugins), before)
        (index.parent / 'AfterformCore/Source/AfterformCore/Public/AFHydro.h').unlink()
        with self.subTest(case='missing index and header'):
            self.blocked('--update')
        self.cli('--undo', '--apply')
        self.assertEqual(self.u.read_bytes(), self.original)
        original = snapshot(self.game)
        for layer in ('hair', 'dynamics'):
            self.assertIn('inventory', self.cli(layer, '--apply', ok=False))
        self.assertEqual(snapshot(self.game), original)

    def test_distributed_kit_inventory(self):
        index = self.distribute()
        self.cli('--update')
        header = index.parent / 'AfterformCore/Source/AfterformCore/Public/AFHydro.h'
        original = header.read_bytes()
        header.unlink()
        self.blocked('--update')
        self.cli('--undo', '--apply')
        before = snapshot(self.game)
        for layer in ('hair', 'dynamics'):
            self.assertIn('inventory', self.cli(layer, '--apply', ok=False))
        self.assertEqual(snapshot(self.game), before)
        header.write_bytes(original + b' ')
        self.cli('hair', '--apply', ok=False)
        header.write_bytes(original)
        self.cli('hair', '--apply')
        self.assertFalse((self.plugins / index.name).exists())

    def test_reject_incomplete_or_malformed_kit(self):
        plugin = self.kit / 'Plugins/AfterformHair'
        desc = plugin / 'AfterformHair.uplugin'
        valid = json.loads(desc.read_bytes())
        for change in ({'Version': 0}, {'Version': True}, {'EnabledByDefault': True},
                       {'Plugins': valid['Plugins'] + [{'Name': 'Unrelated', 'Enabled': True}]}):
            desc.write_text(json.dumps({**valid, **change}))
            self.blocked('--update')
        desc.write_text(json.dumps(valid))
        rule = next(plugin.rglob('*.Build.cs'))
        rule.write_bytes(b'')
        self.blocked('--update')
        self.cli('--undo', '--apply')
        self.cli('hair', '--apply', ok=False)

    def test_exact_staging_and_failed_swap(self):
        installer = self.load_installer()
        before = snapshot(self.plugins)
        receipt = self.manifest.read_bytes()
        original = self.u.read_bytes()
        stage = installer.stage
        rename = Path.rename
        moved = []
        def corrupt_stage(*args):
            stage(*args)
            (args[1] / 'AfterformHair/unexpected').write_bytes(b'damaged')
        def observe(src, dest):
            if src.parent == self.plugins:
                moved.append(src)
            return rename(src, dest)
        with patch.object(installer, 'stage', corrupt_stage), patch.object(Path, 'rename', observe):
            with self.assertRaises(ValueError):
                installer.run(self.u, [], True, False, update=True)
        self.assertEqual(moved, [], 'corrupt staging must be caught before moving live directories')
        def inject(src, dest):
            if dest == self.plugins / 'AfterformHair' and not src.parent.name.startswith('update-'):
                raise OSError('injected rename failure')
            return rename(src, dest)
        with patch.object(Path, 'rename', inject), self.assertRaisesRegex(OSError, 'injected rename failure'):
            installer.run(self.u, [], True, False, update=True)
        self.assertEqual(snapshot(self.plugins), before)
        self.assertEqual(self.manifest.read_bytes(), receipt)
        self.assertEqual(self.u.read_bytes(), original)
        self.cli('--status')

    def test_all_layers_and_rollback_history(self):
        self.cli('--undo', '--apply')
        self.release('0.8.0')
        self.cli(*(name.removeprefix('Afterform') for name in NAMES), '--apply')
        for version in ('0.9.0', '0.10.0'):
            self.release(version)
            self.cli('--update', '--apply')
            info = json.loads(self.cli('--status', '--json'))
            self.assertEqual(info['plugins'], sorted(NAMES))
            self.assertEqual(info['installed'], version)
        for expected in ('0.9.0', '0.8.0'):
            self.cli('--rollback', '--apply')
            self.assertEqual(json.loads(self.cli('--status', '--json'))['installed'], expected)
        self.cli('--undo', '--apply')
        self.assertEqual(self.u.read_bytes(), self.original)


if __name__ == '__main__':
    unittest.main()
