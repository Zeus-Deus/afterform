"""Check exact archive scope, embedded code and an independently unpacked ES/TS consumer."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile
import zipfile

if not __debug__:
    raise SystemExit('Assertions must be enabled')

ROOT = Path(__file__).resolve().parents[2]
VERSION = json.loads((ROOT / 'Plugins/AfterformCore/AfterformCore.uplugin').read_bytes())['VersionName']
SOLVERS = 'Core Hair Dynamics Motion Face Cloth Environment'.split()
MODULES = SOLVERS + 'Extensions Render Three Steps Water Keel'.split()
PREFIX = 'Afterform-Web/'
NAME = f'Afterform-{VERSION}-Web.zip'


def verify(archive, dest, compiled):
    expected = {'README.md', 'Afterform.mjs', 'Afterform.d.mts', 'package.json', 'WaterRuntime.txt', 'WALKS.md',
                'LIPS.md', 'Example.mjs', 'Quickstart.mjs', 'station.wasm', 'Keel.html', 'Station.html',
                'Ballast.html', 'Tender.mjs', 'TideCape.afw', 'TideCape.afu'}
    for layer in MODULES:
        expected.update({layer + '.md', 'Afterform' + layer + '.mjs', 'Afterform' + layer + '.d.mts'})
    with zipfile.ZipFile(archive) as z:
        assert z.namelist() == sorted(PREFIX + x for x in expected | {'SHA256SUMS'}), z.namelist()
        assert all(m.external_attr >> 16 == 0o100644 for m in z.infolist()) and z.testzip() is None
        data = {n: z.read(PREFIX + n) for n in expected}
        hashes = ''.join(hashlib.sha256(data[n]).hexdigest() + '  ' + n + '\n' for n in sorted(data))
        assert hashes.encode() == z.read(PREFIX + 'SHA256SUMS')
        for name, value in data.items():
            assert value and value == (compiled / name).read_bytes(), name
            assert bytes(ROOT) not in value and bytes(dest.parent) not in value
        assert json.loads(data['package.json'])['version'] == VERSION
        assert f'/v{VERSION}/Afterform-{VERSION}-Web.tgz' in data['README.md'].decode()
        for name in sorted(p for p in data if p.endswith('.md')):
            for link in re.findall(r'\]\((?!https?://|#)([^)]+)\)', data[name].decode()):
                assert link.split('#')[0] in data, (name, link)
        for layer in SOLVERS:
            mod = data['Afterform' + layer + '.mjs']
            binary = re.findall(rb"const solverBinary = '([A-Za-z0-9+/=]+)'", mod)
            assert len(binary) == 1 and base64.b64decode(binary[0], validate=True) == (compiled / (layer + '.wasm')).read_bytes()
            assert not re.search(rb'\b(fetch|eval|XMLHttpRequest)\s*\(', mod)
            for notice in ['WaterRuntime.txt'] + {'Face': ['LIPS.md'], 'Motion': ['WALKS.md']}.get(layer, []):
                assert all(b'// | ' + line + b'\n' in mod for line in data[notice].splitlines())
        assert data['AfterformWater.mjs'] in data['Ballast.html']
        assert data['AfterformKeel.mjs'] in data['Keel.html']
        z.extractall(dest)
    return dest / 'Afterform-Web'


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sdk', type=Path, required=True)
    parser.add_argument('--tsc', type=Path, required=True)
    parser.add_argument('--compare', type=Path)
    parser.add_argument('--previous', type=Path, help='Previous official Web.zip')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='Web kit ') as d:
        temp = Path(d)
        out = temp / 'compiled'
        out.mkdir()
        unexpected = out / 'unrelated.txt'
        unexpected.write_bytes(b'Not a release input')
        cmd = [sys.executable, '-IB', ROOT / 'Tools/Web/build.py', '--sdk', args.sdk.resolve(), '--bundle', '--out']
        sp.run([*cmd, out], check=True, timeout=240)
        assert unexpected.read_bytes() == b'Not a release input'
        other = temp / 'second'
        sp.run([*cmd, other], check=True, timeout=240)
        primary = out / NAME
        assert primary.read_bytes() == (other / NAME).read_bytes(), 'Non-reproducible kit'
        assert primary.with_suffix('.tgz').read_bytes() == (other / NAME).with_suffix('.tgz').read_bytes()
        if args.compare:
            assert primary.with_suffix('.tgz').read_bytes() == args.compare.with_suffix('.tgz').read_bytes()
            assert primary.read_bytes() == args.compare.read_bytes(), 'Candidate differs from reviewed source'
        kit = verify(primary, temp / 'install', out)
        if args.previous:
            with zipfile.ZipFile(args.previous) as old:
                for name in ('AfterformWater.mjs', 'AfterformWater.d.mts', 'station.wasm'):
                    assert old.read(PREFIX + name) == (kit / name).read_bytes(), name
        for name in ('Quickstart.mjs', 'Example.mjs'):
            sp.run(['node', name], cwd=kit, check=True, timeout=30)
        installed = temp / 'game/node_modules/afterform'
        installed.parent.mkdir(parents=True)
        kit.rename(installed)
        game = installed.parents[1]
        shutil.copy(ROOT / 'Web/Client.mts', game)
        sp.run([args.tsc.resolve(), '--strict', '--module', 'nodenext', '--target', 'es2022', '--lib', 'es2022',
                '--noEmitOnError', 'Client.mts'], cwd=game, check=True, timeout=60)
        sp.run(['node', 'Client.mjs'], cwd=game, check=True, timeout=30)
        # A stale or redirected output must not overwrite previously usable files or a neighbour.
        guard = temp / 'guard'
        guard.mkdir()
        (guard / 'AfterformCore.mjs').symlink_to(unexpected)
        for bad in (guard, temp / 'linked'):
            if bad != guard:
                bad.symlink_to(guard, target_is_directory=True)
            trial = sp.run([*cmd[:-2], '--layer', 'Core', '--out', bad], capture_output=True, timeout=30)
            assert trial.returncode and b'symlink' in trial.stderr.lower() and not (guard / 'Core.wasm').exists()
            assert unexpected.read_bytes() == b'Not a release input'
        print('PASS reproducible Web kit, checksums, modules, declarations, notices and output isolation')


if __name__ == '__main__':
    run()
