"""Certify the unpacked C++ library without Unreal or any files from a working project."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile
import zipfile

if not __debug__:
    raise SystemExit('Assertions must be enabled')

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('archive', type=Path)
parser.add_argument('--cxx', default='clang++')
args = parser.parse_args()
with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    kit = root / 'Afterform-Portable'
    with zipfile.ZipFile(args.archive) as z:
        names = z.namelist()
        assert sorted(set(names)) == names and z.testzip() is None
        assert all(x.startswith(kit.name + '/') and '..' not in Path(x).parts and '\\' not in x for x in names)
        assert all(x.external_attr >> 16 == 0o100644 for x in z.infolist())
        z.extractall(root)
    hashes = ''.join(hashlib.sha256(f.read_bytes()).hexdigest() + '  ' + f.relative_to(kit).as_posix() + '\n'
                     for f in sorted(kit.rglob('*')) if f.is_file() and f.name != 'SHA256SUMS')
    assert hashes == (kit / 'SHA256SUMS').read_text()
    headers = sorted((kit / 'Include').glob('*'))
    assert len(headers) >= 50 and all(f.suffix in ('.h', '.inl') and b'CoreMinimal.h' not in f.read_bytes() for f in headers)
    for f in ('Content/Face/LIPS.md','Content/Motion/WALKS.md'):
        assert 'CC BY 4.0' in (kit / f).read_text()
    def run(*cmd):
        subprocess.run(cmd, check=True, timeout=420, cwd=root)
    build = root / 'build'
    run('cmake','-S',kit,'-B',build,'-DCMAKE_BUILD_TYPE=Release',f'-DCMAKE_CXX_COMPILER={args.cxx}')
    run('cmake','--build',build,'--parallel','4')
    run('ctest','--test-dir',build,'--no-tests=error','--output-on-failure','--parallel','4')
    # An external game must be able to include every solver, in one TU, without opt-in examples.
    (root / 'CMakeLists.txt').write_text('''cmake_minimum_required(VERSION 3.18)
project(Game LANGUAGES CXX)
add_subdirectory(Afterform-Portable)
add_executable(Game Main.cpp)
target_link_libraries(Game PRIVATE Afterform::Afterform)
''')
    (root / 'Main.cpp').write_text(''.join(f'#include "{h.name}"\n' for h in headers if h.suffix == '.h') +
                                  (kit / 'Example.cpp').read_text())
    run('cmake','-S',root,'-B','host',f'-DCMAKE_CXX_COMPILER={args.cxx}')
    run('cmake','--build','host')
    run(root / 'host/Game')
    print(f'PASS {len(headers)} portable headers, installed game and local checksums ({args.cxx})')
