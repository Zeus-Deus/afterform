"""Reject an otherwise valid kit relabelled as a newer release; every file still matches the kit inventory."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
import zipfile
import hashlib

if not __debug__:
    raise SystemExit('Assertions must be enabled')

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('kit', type=Path)
args = parser.parse_args()


def verify(path, expect):
    for script in ('Tests/test_release.py', 'Tests/Shore/test_kit.py'):
        run = sp.run([sys.executable, '-IB', ROOT / script, path], capture_output=True, timeout=60)
        if expect:
            assert run.returncode == 0, (script, run.stderr[-250:])
        else:
            assert run.returncode != 0 and b'Version mismatch' in run.stderr, (script, run.returncode, run.stderr[-250:])


with tempfile.TemporaryDirectory() as d:
    verify(args.kit, True)
    copy = Path(d) / args.kit.name
    member = 'Afterform-Kit/Plugins/AfterformFace/AfterformFace.uplugin'
    manifest = 'Afterform-Kit/Plugins/Afterform-SHA256.json'
    with zipfile.ZipFile(args.kit) as src, zipfile.ZipFile(copy, 'x') as out:
        plug = json.loads(src.read(member))
        plug['VersionName'] = '0.0.1'
        changed = json.dumps(plug).encode()
        inventory = json.loads(src.read(manifest))
        inventory['AfterformFace']['AfterformFace.uplugin'] = hashlib.sha256(changed).hexdigest()
        overrides = {member: changed, manifest: json.dumps(inventory).encode()}
        for info in src.infolist():
            content = src.read(info)
            out.writestr(info, overrides.get(info.filename, content))
    verify(copy, False)
    # Never normalize duplicate separators into a different name at extraction.
    another = Path(d) / 'duplicate-separators'
    another.mkdir()
    alias = another / args.kit.name
    with zipfile.ZipFile(args.kit) as src, zipfile.ZipFile(alias, 'x') as out:
        for info in src.infolist():
            body = src.read(info)
            out.writestr(info, body)
        out.writestr('Afterform-Kit/Examples//Note.txt', b'Example only')
    for script in ('Tests/test_release.py', 'Tests/Shore/test_kit.py'):
        run = sp.run([sys.executable, '-IB', ROOT / script, alias], capture_output=True, timeout=60)
        assert run.returncode and b'Non-canonical archive member' in run.stderr, (script, run.stderr[-250:])
    # The native kit also ships a mixture of layers, without the .uplugin files.
    # Refuse a stale descriptor before reading any headers or replacing prior output.
    root = Path(d) / 'source'
    builder = root / 'Tools/Web/portable.py'
    builder.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / 'Tools/Web/portable.py', builder)
    with zipfile.ZipFile(copy) as stale:
        # Only trusted local names can select a target in the disposable project.
        for layer in ('Core', 'Cloth', 'Dynamics', 'Hair', 'Interaction', 'Motion', 'Face', 'Environment', 'Extensions'):
            plugin = 'Afterform' + layer
            rel = f'Plugins/{plugin}/{plugin}.uplugin'
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(stale.read('Afterform-Kit/' + rel))
    run = sp.run([sys.executable, '-IB', builder], capture_output=True, timeout=30)
    assert run.returncode and b'Mismatched version in AfterformFace' in run.stderr, run.stderr[-250:]
    assert not (root / 'Dist').exists()
print('PASS unmodified kit accepted and mixed versions rejected with matching internal checksums')
