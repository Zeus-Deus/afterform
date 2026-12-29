"""Check that an exported project, without Git metadata or a developer's ignored files, can rebuild both kits."""

import importlib.util
import json
from pathlib import Path
import tempfile

if not __debug__:
    raise SystemExit('Assertions must be enabled')

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('ship', ROOT / 'Tools/Release/archive.py')
ship = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ship)

with tempfile.TemporaryDirectory() as d:
    root = Path(d)
    expected = {
        'Web/Bridge.h', 'Web/Steps/AfterformSteps.mjs', 'Portable/CMakeLists.txt', 'Tools/Web/build.py',
        'Companions/Keel/build.py', 'Examples/Water/Web/Module.cpp', 'Docs/Tidewalk.jpg',
    }
    for name in expected | {'Web/private.js', 'Portable/personal.cpp', 'Companions/Keel/dev.mjs'}:
        f = root / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text('// inventory fixture')
    for name in ('test_docs', 'test_distribution'):
        path = root / f'Tests/{name}.py'
        path.parent.mkdir(exist_ok=True)
        path.write_text('')  # Scope only. The real validators run separately on the release ZIP.
    project = root / 'Afterform.uproject'
    project.write_text(json.dumps({'Plugins': []}))
    ship.BASE = root
    ship.STAGE = root / 'absent'
    ship.DIST = root / 'Dist'
    ship.DIST.mkdir()
    inventory = root / 'Tools/Release/files.txt'
    inventory.parent.mkdir(parents=True)
    inventory.write_text('\n'.join(sorted(expected | {project.name})) + '\n')
    result = {name for name, file in ship.source()}
    wanted = expected | {project.name, 'Tools/Release/files.txt'}
    assert result == wanted, result ^ wanted
    assert set((ship.DIST / 'files.txt').read_text().splitlines()) == expected | {project.name}
    print('PASS source inventory: browser, C++, Keel; no unreviewed siblings')
