"""Compile renderer-free Afterform ES modules using WASI SDK 35. No npm or Unreal required."""

import argparse
import base64
import gzip
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'Web'
LAYERS = ('Core', 'Hair', 'Dynamics', 'Motion', 'Face', 'Cloth', 'Environment')
ADAPTERS = ('Extensions', 'Render', 'Three', 'Steps')
PLUGINS = ('Core', 'Cloth', 'Hair', 'Dynamics', 'Interaction', 'Environment', 'Motion', 'Face')


def load(path):
    if path.resolve() != path or not path.is_file():
        raise ValueError(f'Missing or redirected input: {path.name}')
    return path.read_text(encoding='utf-8')


def compile_layer(sdk, dest, layer):
    folder = WEB / layer
    includes = []
    for name in PLUGINS:
        module = 'Afterform' + name
        for visibility in ('Public', 'Private'):
            directory = ROOT / 'Plugins' / module / 'Source' / module / visibility
            if directory.resolve() != directory or not directory.is_dir():
                raise ValueError(f'Missing or redirected module: {module}')
            includes.append('-I' + str(directory))
    load(folder / 'Module.cpp')
    load(WEB / 'Bridge.h')
    wasm = dest / (layer + '.wasm')
    subprocess.run([
        sdk / 'bin/clang++', '-std=c++20', '-O3', '-ffp-contract=off', '-fno-exceptions', '-fno-rtti',
        '-flto', '-Wall', '-Wextra', '-Werror', '-mexec-model=reactor', '-Wl,--strip-all',
        '-Wl,-z,stack-size=1048576', '-Wl,--initial-memory=4194304', '-Wl,--max-memory=134217728',
        '-D_LIBCPP_VERBOSE_ABORT(...)=__builtin_trap()',
        *includes, folder / 'Module.cpp', WEB / 'Allocate.cpp', '-o', wasm,
    ], check=True)
    notices = load(ROOT / 'Docs/Notices/WaterRuntime.txt')
    if layer == 'Motion':
        notices += '\n' + load(ROOT / 'Content/Motion/WALKS.md')
    if layer == 'Face':
        notices += '\n' + load(ROOT / 'Content/Face/LIPS.md')
    banner = ''.join('// | ' + line + '\n' for line in notices.splitlines())
    encoded = base64.b64encode(wasm.read_bytes()).decode('ascii')
    module = banner + f"const solverBinary = '{encoded}';\n" + load(WEB / 'Runtime.js') + '\n' + load(folder / 'Game.js')
    if '</script' in module.lower():
        raise ValueError('Unsafe inline script content')
    (dest / f'Afterform{layer}.mjs').write_text(module, encoding='utf-8')
    (dest / f'Afterform{layer}.d.mts').write_text(load(folder / 'Types.d.mts'), encoding='utf-8')
    print(f'{layer}: {wasm.stat().st_size} bytes of WebAssembly')


def checked_copy(source, target):
    if source.resolve() != source or not source.is_file():
        raise ValueError(f'Missing or redirected input: {source.name}')
    target.write_bytes(source.read_bytes())


def assemble(sdk, stage):
    # Water and Keel are independently usable examples. Keep one implementation of each.
    legacy = ROOT / 'Examples/Water/Web'
    companion = ROOT / 'Companions/Keel'
    for tool, target, extra in ((ROOT / 'Tools/Water/build_web.py', 'water', []),
                                (companion / 'build.py', 'keel', ['--kit', ROOT])):
        load(tool)
        subprocess.run([sys.executable, '-IB', tool, '--sdk', sdk, '--out', stage / target, *extra], check=True)
    files = {
        'Example.mjs': legacy / 'Example.mjs', 'Water.md': legacy / 'README.md',
        'WaterRuntime.txt': ROOT / 'Docs/Notices/WaterRuntime.txt', 'WALKS.md': ROOT / 'Content/Motion/WALKS.md',
        'LIPS.md': ROOT / 'Content/Face/LIPS.md',
        'Quickstart.mjs': WEB / 'Quickstart.mjs',
        'TideCape.afw': ROOT / 'Content/Motion/TideCape.afw', 'TideCape.afu': ROOT / 'Content/Motion/TideCape.afu',
    }
    for name in ('Station.html', 'Ballast.html', 'station.wasm', 'AfterformWater.mjs', 'AfterformWater.d.mts'):
        files[name] = stage / 'water' / name
    for name in ('Keel.html', 'Tender.mjs', 'AfterformKeel.mjs', 'AfterformKeel.d.mts'):
        files[name] = stage / 'keel' / name
    for layer in LAYERS + ADAPTERS:
        files[layer + '.md'] = WEB / layer / 'Guide.md'
    for layer in ADAPTERS:
        files[f'Afterform{layer}.mjs'] = WEB / layer / f'Afterform{layer}.mjs'
        files[f'Afterform{layer}.d.mts'] = WEB / layer / 'Types.d.mts'
    for name, source in files.items():
        checked_copy(source, stage / name)
    # Keep the repository guide navigable there and the flattened SDK navigable offline.
    readme = load(WEB / 'README.md')
    links = {f'{name}/Guide.md': name + '.md' for name in LAYERS + ADAPTERS}
    links.update({'../Companions/Keel/README.md': 'Keel.md', '../Examples/Water/Web/README.md': 'Water.md',
                  '../Docs/Notices/WaterRuntime.txt': 'WaterRuntime.txt', '../Content/Motion/WALKS.md': 'WALKS.md',
                  '../Content/Face/LIPS.md': 'LIPS.md'})
    for path, dest in links.items():
        if f']({path})' not in readme:
            raise ValueError(f'Missing guide link: {path}')
        readme = readme.replace(f']({path})', f']({dest})')
    (stage / 'README.md').write_text(readme, encoding='utf-8')
    guide = load(companion / 'README.md').replace('Demo/', '').replace(
        '[tests](Tests/README.md)', 'the tests in the source repository (Companions/Keel/Tests)')
    (stage / 'Keel.md').write_text(guide, encoding='utf-8')
    version = json.loads(load(ROOT / 'Plugins/AfterformCore/AfterformCore.uplugin'))['VersionName']
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', version):
        raise ValueError('Unexpected plugin version')
    for part in PLUGINS + ('Extensions',):
        n = 'Afterform' + part
        if json.loads(load(ROOT / 'Plugins' / n / (n + '.uplugin')))['VersionName'] != version:
            raise ValueError(f'Mismatched version in {n}')
    layers = LAYERS + ADAPTERS + ('Water', 'Keel')
    # Water and Keel each export different XYZ and WaterSample types. Don't alias those implicitly.
    entry = ''.join(f"export * from './Afterform{n}.mjs';\n" for n in layers[:-1])
    entry += "export {createKeel, queryVersion} from './AfterformKeel.mjs';\n"
    (stage / 'Afterform.mjs').write_text(entry, encoding='ascii')
    types = entry + ("export type {Keel, Pontoon, WaterSource, WaterSample as KeelSample, "
                     "WaterInput as KeelInput} from './AfterformKeel.mjs';\n")
    (stage / 'Afterform.d.mts').write_text(types, encoding='ascii')
    exports = {'.': './Afterform.mjs'}
    for layer in layers:
        key = f'./Afterform{layer}.mjs'
        exports[key] = key
    package = {'name': 'afterform', 'private': True, 'version': version, 'type': 'module', 'sideEffects': False,
               'main': './Afterform.mjs', 'types': './Afterform.d.mts', 'exports': exports}
    (stage / 'package.json').write_text(json.dumps(package, indent=2) + '\n', encoding='ascii')
    return version, sorted(set(files) | {'README.md', 'Keel.md', 'package.json', 'Afterform.mjs', 'Afterform.d.mts'} |
                           {f'Afterform{layer}.{suffix}' for layer in LAYERS for suffix in ('mjs', 'd.mts')})


def bundle(stage, members, target, tgz):
    # Never include files found by scanning a user's output directory.
    hashes = ''.join(hashlib.sha256((stage / n).read_bytes()).hexdigest() + '  ' + n + '\n' for n in members)
    (stage / 'SHA256SUMS').write_text(hashes, encoding='ascii')
    with zipfile.ZipFile(stage / target, 'x') as archive:
        for name in sorted([*members, 'SHA256SUMS']):
            info = zipfile.ZipInfo('Afterform-Web/' + name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, (stage / name).read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    # Install directly from a pinned URL without an npm registry account, package scripts or user metadata.
    with (stage / tgz).open('xb') as raw, gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0) as out:
        with tarfile.open(fileobj=out, mode='w', format=tarfile.USTAR_FORMAT) as pack:
            for name in sorted([*members, 'SHA256SUMS']):
                content = (stage / name).read_bytes()
                member = tarfile.TarInfo('package/' + name)
                member.mode = 0o644
                member.size = len(content)
                pack.addfile(member, io.BytesIO(content))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sdk', type=Path, default=os.environ.get('WASI_SDK_PATH'))
    parser.add_argument('--out', type=Path, default=ROOT / 'Saved/Web')
    parser.add_argument('--layer', choices=LAYERS, help='Build just this solver and its declarations')
    parser.add_argument('--bundle', action='store_true', help='Also create the Web.zip and installable Web.tgz')
    args = parser.parse_args()
    if args.bundle and args.layer:
        parser.error('Bundle the full kit, not a single layer')
    if not args.sdk or not (args.sdk / 'bin/clang++').is_file():
        parser.error('Supply --sdk /path/to/wasi-sdk or set WASI_SDK_PATH')
    out = Path(os.path.abspath(args.out))
    if out.resolve() != out:
        parser.error('Choose an output path without symlinks')
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        stage = Path(tmp)
        layers = (args.layer,) if args.layer else LAYERS
        for layer in layers:
            compile_layer(args.sdk.resolve(), stage, layer)
        names = [name + '.wasm' for name in layers]
        if args.layer:
            names.extend(f'Afterform{args.layer}.{suffix}' for suffix in ('mjs', 'd.mts'))
        else:
            version, members = assemble(args.sdk.resolve(), stage)
            names.extend(members)
            if args.bundle:
                archive = f'Afterform-{version}-Web.zip'
                tgz = f'Afterform-{version}-Web.tgz'
                bundle(stage, members, archive, tgz)
                names.extend(['SHA256SUMS', archive, tgz])
        for name in names:
            target = out / name
            if target.is_symlink() or (target.exists() and not target.is_file()):
                parser.error(f'Refusing symlink or non-file: {target.name}')
        for name in names:
            (stage / name).replace(out / name)
        if args.bundle:
            print(f'{archive}: {len(members) + 1} files, including checksums')


if __name__ == '__main__':
    main()
