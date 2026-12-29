"""Build the self-contained Tidewalk example from the Web kit, one reviewed GLB and stock project maps."""

import argparse
import base64
import gzip
import hashlib
from html import escape
import io
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / 'Web/Tidewalk'


def encoded(data):
    return base64.b64encode(data).decode('ascii')


def read(file):
    if file.resolve() != file or not file.is_file():
        raise ValueError(f'Missing or redirected input: {file.name}')
    return file.read_bytes()


def art(file, width, mask):
    # Re-encode pixels only. Never transfer author, thumbnail or profile metadata to the game.
    with Image.open(io.BytesIO(read(file))) as im:
        im = im.convert('RGBA' if mask else 'RGB')
        im.thumbnail((width, width), Image.Resampling.LANCZOS)
        fresh = Image.frombytes(im.mode, im.size, im.tobytes())
    stream = io.BytesIO()
    fresh.save(stream, 'WEBP', quality=91, method=5)
    return 'data:image/webp;base64,' + encoded(stream.getvalue())


def build(kit, modules, model, target):
    sp.run([sys.executable, '-IB', ROOT / 'Tools/Web/test_model.py', model], check=True)
    for dep, version in (('three','0.188.0'), ('esbuild','0.28.2')):
        if json.loads(read(modules / dep / 'package.json'))['version'] != version:
            raise ValueError(f'Use {dep} {version}')
    with tempfile.TemporaryDirectory() as d:
        basedir = Path(d)
        (basedir / 'node_modules').symlink_to(modules, target_is_directory=True)
        for name in ('Game.mjs', 'Lake.mjs', 'Runner.mjs'):
            (basedir / name).write_bytes(read(SAMPLE / name))
        for name in ('Motion', 'Face', 'Hair', 'Dynamics', 'Core', 'Cloth', 'Environment', 'Extensions', 'Render', 'Three'):
            path = kit / f'Afterform{name}.mjs'
            (basedir / path.name).write_bytes(read(path))
        sp.run([modules / '.bin/esbuild', 'Game.mjs', '--bundle', '--minify', '--legal-comments=none',
                '--format=iife', '--target=es2022', '--outfile=game.js'], cwd=basedir, check=True, timeout=60)
        code = (basedir / 'game.js').read_text(encoding='utf-8')
    maps = ROOT / 'SourceArt/Lab/Maps'
    textures = {}
    for kind, width in [('Base',2048), ('Eyes',512), ('Eyebrows',256), ('Eyelashes',256), ('Hair',1024), ('Shoes',512)]:
        key = 'Mira_' + kind
        textures[key] = art(maps / (key + '.png'), width, kind not in ('Base', 'Shoes'))
    textures['sky'] = art(ROOT / 'SourceArt/Shore/Lake.png', 3072, False)
    textures['knit'] = art(ROOT / 'SourceArt/Shore/Knit.png', 512, False)
    assets = {'images': textures, 'model': encoded(gzip.compress(read(model), compresslevel=8, mtime=0))}
    # After esbuild to keep the large immutable blobs out of the bundler. No runtime import or fetch.
    code = 'const TIDE_ASSETS=' + json.dumps(assets, separators=(',',':')) + ';\n' + code
    if '</script' in code.lower():
        raise ValueError('Unsafe inline module')
    notices = '\n\n'.join(read(path).decode('utf-8') for path in (
        SAMPLE / 'Credits.txt', modules / 'three/LICENSE', ROOT / 'Docs/Notices/ICT-FaceKit.txt',
        kit / 'WALKS.md', kit / 'LIPS.md', kit / 'WaterRuntime.txt'))
    html = read(SAMPLE / 'Tidewalk.html.in').decode('utf-8')
    for key, value in (('HASH', encoded(hashlib.sha256(code.encode()).digest())), ('NOTICES',escape(notices)), ('CODE',code)):
        marker = '@@' + key + '@@'
        if html.count(marker) != 1:
            raise ValueError(f'Invalid template: {marker}')
        html = html.replace(marker,value)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        page = Path(tmp) / 'Tidewalk.html'
        page.write_bytes(html.encode())
        page.replace(target)
    print(target.name, len(html.encode()), 'bytes, offline WebGL 2 sample')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kit', type=Path, help='Extracted Afterform-Web folder')
    parser.add_argument('node_modules', type=Path, help='Local game dependencies')
    parser.add_argument('model', type=Path, help='GLB from export_model.py')
    parser.add_argument('out', type=Path, help='Output HTML file')
    args = parser.parse_args()
    path = Path(os.path.abspath(args.out))
    if path.suffix != '.html' or path.resolve() != path or path.is_symlink() or (path.exists() and not path.is_file()):
        parser.error('Choose an ordinary .html path')
    path.parent.mkdir(parents=True, exist_ok=True)
    build(args.kit.resolve(), args.node_modules.resolve(), Path(os.path.abspath(args.model)), path)
