"""Make a source-only simulator kit. The inventory never follows a directory walk or the build tree."""

import argparse
import hashlib
import json
import os
import re
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HEADERS = {
    'Core': 'AFBudget AFContactFrame AFGovernor AFHydro AFSeparation AFSorption AFWaterFilm',
    'Cloth': 'AFClosures AFCordContact AFCorners AFDrape AFDrawcord AFFabric AFPads AFPattern AFPlacket AFSeamTool AFWeave',
    'Dynamics': 'AfterformContact AfterformFold AfterformLoad AfterformModal AfterformModel AfterformNeural',
    'Hair': 'AFGuides',
    'Interaction': 'AFPressure',
    'Motion': 'AFDance AFFace AFGait AFHand AFStyle',
    'Face': 'AFHear AFLine AFPerformance AFRigs AFSpell',
    'Environment': ('AFHydroForces AFMetricSource AFReach AFRingWake AFSea AFShallows AFShoreSource '
                    'AFSpray AFSurfaceTraces AFWakePatch AFWakeTypes AFWater AFWaterContact AFWaterStep'),
    'Extensions': 'AFExtensions',
}


def checked(path):
    if path.resolve() != path or not path.is_file():
        raise ValueError(f'Missing or redirected input: {path.name}')
    return path.read_bytes()


def inventory():
    files = {n: ROOT / 'Portable' / n for n in ('CMakeLists.txt', 'README.md', 'Example.cpp')}
    for layer, names in HEADERS.items():
        name = f'Afterform{layer}'
        folder = ROOT / 'Plugins' / name / 'Source' / name / 'Public'
        for stem in names.split():
            files[f'Include/{stem}.h'] = folder / (stem + '.h')
        if layer == 'Dynamics':
            files['Include/AFNetwork.inl'] = folder / 'AFNetwork.inl'
    for rel in ('Content/Face/LIPS.md', 'Content/Face/Lips.aff', 'Content/Motion/WALKS.md', 'Content/Motion/Walks.afs',
                'Content/Motion/Dances.afs', 'Content/Motion/TideCape.afw', 'Content/Motion/TideCape.afu'):
        files[rel] = ROOT / rel
    # Tests in the CMake target list are examples, too. Never scoop up sibling files.
    cmake = checked(files['CMakeLists.txt']).decode()
    groups = re.findall(r'foreach\(name\s+([A-Za-z0-9\s]+)\)', cmake)
    if len(groups) != 2:
        raise ValueError('Portable target list changed')
    for prefix, cases in zip(('Tests/Shore', 'Tests'), groups):
        for case in cases.split():
            rel = f'{prefix}/{case}.cpp'
            files[rel] = ROOT / rel
    return {name: checked(source) for name, source in files.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT / 'Dist')
    args = parser.parse_args()
    out = Path(os.path.abspath(args.out))
    if out.resolve() != out:
        parser.error('Choose an output path without symlinks')
    version = json.loads(checked(ROOT / 'Plugins/AfterformCore/AfterformCore.uplugin'))['VersionName']
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', version):
        parser.error('Invalid version')
    for layer in HEADERS:
        name = f'Afterform{layer}'
        descriptor = checked(ROOT / 'Plugins' / name / (name + '.uplugin'))
        if json.loads(descriptor)['VersionName'] != version:
            parser.error(f'Mismatched version in {name}')
    target = out / f'Afterform-{version}-Portable.zip'
    if target.is_symlink() or (target.exists() and not target.is_file()):
        parser.error('Unsafe archive target')
    files = inventory()
    files['SHA256SUMS'] = ''.join(hashlib.sha256(files[n]).hexdigest() + '  ' + n + '\n' for n in sorted(files)).encode()
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        path = Path(tmp) / target.name
        with zipfile.ZipFile(path, 'x') as archive:
            for name in sorted(files):
                entry = zipfile.ZipInfo('Afterform-Portable/' + name)
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                archive.writestr(entry, files[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        path.replace(target)
    print(target.name, len(files), 'files')


if __name__ == '__main__':
    main()
