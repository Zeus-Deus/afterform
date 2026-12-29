"""Compile an external Three/WebGL 2 game and optionally verify the WebGPU adapter on real hardware."""

import argparse
import os
import shutil
import subprocess as sp
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

if not __debug__:
    raise SystemExit('Assertions must be enabled')
ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('kit', type=Path)
parser.add_argument('node_modules', type=Path, help='Local game dependencies: esbuild, three, @types/three and typescript')
parser.add_argument('--headed', action='store_true', help='Use a private display, for Linux hardware testing')
parser.add_argument('--webgpu', action='store_true', help='Require GPU readback from a non-fallback hardware adapter')
args = parser.parse_args()
if args.webgpu and not args.headed:
    parser.error('--webgpu requires --headed on a private GPU display')


def bundle(project, entry):
    sp.run(['node_modules/.bin/esbuild', entry, '--bundle', '--format=esm', '--target=es2022', '--minify',
            '--outfile=game.js'], check=True, cwd=project, timeout=60)
    return (project / 'game.js').read_text()


def play(pw, project, source, gpu):
    flags = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader']
    if args.headed:
        flags = ['--ozone-platform=x11', '--enable-gpu', '--ignore-gpu-blocklist', '--use-gl=angle', '--use-angle=gl']
        if gpu:
            flags.extend(['--use-vulkan=native', '--enable-features=Vulkan', '--enable-unsafe-webgpu'])
    browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or shutil.which('chromium'),
                                 headless=not args.headed, args=flags)
    errors = []
    try:
        page = browser.new_page(offline=True)
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('request', lambda r: errors.append('network request') if r.url.startswith(('http:', 'https:')) else None)
        page.goto((project / 'index.html').as_uri())
        record = page.evaluate('''async ([source,gpu])=>{
            const url=URL.createObjectURL(new Blob([source],{type:'text/javascript'}));
            try {
                const game=await import(url);
                return gpu ? await game.verify() : await game.play(document.querySelector('canvas'));
            } finally { URL.revokeObjectURL(url); }
        }''', [source, gpu])
        assert not errors, errors
        if gpu:
            assert record['software'] is False and record['vendor'] not in ('', 'google'), record
            print('PASS hardware WebGPU, non-aligned float grid upload and GPU readback', record)
        else:
            assert record['tick'] == 1, record
            if args.headed:
                assert not any(s in record['renderer'].lower() for s in ('swiftshader','llvmpipe')), record
            print('PASS esbuild ES2022, Three, raw WebGL 2 readback and renderer state', record)
    finally:
        browser.close()


with tempfile.TemporaryDirectory() as d, sync_playwright() as pw:
    project = Path(d)
    for suffix in ('mjs', 'd.mts'):
        for f in args.kit.glob('Afterform*.' + suffix):
            shutil.copy(f, project)
    shutil.copy(ROOT / 'Web/Render/Client.mjs', project)
    shutil.copy(ROOT / 'Web/Three/Scene.mts', project)
    shutil.copy(ROOT / 'Web/Three/Client.mjs', project / 'RigClient.mjs')
    (project / 'node_modules').symlink_to(args.node_modules.resolve(), target_is_directory=True)
    (project / 'index.html').write_text('<!doctype html><canvas width="64" height="64"></canvas>')
    sp.run(['node_modules/.bin/tsc', '--strict', '--module', 'nodenext', '--target', 'es2022', '--lib', 'es2022,dom',
            '--noEmit', 'Scene.mts'], check=True, cwd=project, timeout=60)
    play(pw, project, bundle(project, 'Client.mjs'), False)
    if args.webgpu:
        shutil.copy(ROOT / 'Web/Render/WebGPU.mjs', project)
        play(pw, project, bundle(project, 'WebGPU.mjs'), True)
