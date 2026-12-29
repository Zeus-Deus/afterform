"""Install the exact release tarball in a fresh game. No package registry or project scripts."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess as sp
import tarfile
import tempfile
import zipfile

if not __debug__:
    raise SystemExit('Assertions must be enabled')

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('tarball',type=Path)
parser.add_argument('zip',type=Path)
parser.add_argument('node_modules',type=Path)
args = parser.parse_args()

with tempfile.TemporaryDirectory() as d:
    root = Path(d)
    assert args.tarball.is_file(), 'No installable Web.tgz asset'
    with zipfile.ZipFile(args.zip) as z, tarfile.open(args.tarball,'r:gz') as package:
        names = [str(Path(entry).relative_to('Afterform-Web')) for entry in z.namelist()]
        assert package.getnames() == ['package/'+n for n in names], 'The npm and manual kits differ'
        for entry in package:
            assert entry.isfile() and entry.mode == 0o644 and not entry.uname and not entry.gname
            assert not entry.pax_headers and entry.mtime == 0
            assert entry.name.count('/') == 1 and '..' not in Path(entry.name).parts
            with package.extractfile(entry) as stream:
                assert stream.read() == z.read(entry.name.replace('package/', 'Afterform-Web/')),entry.name
        meta = json.loads(z.read('Afterform-Web/package.json'))
        assert meta['name'] == 'afterform' and meta['private'] is True
        assert not any(key in meta for key in ('scripts','dependencies','optionalDependencies','devDependencies'))
    game = root / 'game'
    game.mkdir()
    (game / 'package.json').write_text('{"name":"game","private":true,"type":"module"}')
    sp.run(['npm','install','--offline','--ignore-scripts','--no-fund','--no-audit',
            '--cache',root / 'cache','--userconfig',root / 'empty.npmrc',args.tarball.resolve()],
           check=True,cwd=game,timeout=60)
    kit = game / 'node_modules/afterform'
    with zipfile.ZipFile(args.zip) as z:
        for name in names:
            assert (kit / name).read_bytes() == z.read('Afterform-Web/' + name), name
    shutil.copy(ROOT / 'Web/Client.mts', game)
    tools = args.node_modules.resolve() / '.bin'
    # The complete SDK must not hide a missing declaration in a documented minimal copy.
    probes = {
        'three': (('Three','Render'), """import {bindMorphs,bindSkeleton} from './AfterformThree.mjs';
            const rig = {traverse(fn:(node:unknown)=>void) { fn({}); }};
            bindMorphs(rig).apply({jawOpen:.1});
            void bindSkeleton;
        """),
        'steps': (('Motion','Render','Steps'), """import {createFootsteps} from './AfterformSteps.mjs';
            const feet=await createFootsteps();
            const frame=feet.step(1/90,{floor:[0,0,0]});
            if (!frame.rebased || frame.landings.length) throw Error('unexpected contact');
        """),
    }
    for key, (modules, src) in probes.items():
        direct = root / key
        direct.mkdir()
        for name in modules:
            for ext in ('mjs','d.mts'):
                shutil.copy(kit / f'Afterform{name}.{ext}', direct)
        (direct / 'Consumer.mts').write_text(src)
    sp.run([tools / 'tsc','--strict','--exactOptionalPropertyTypes','--target','es2022','--module','nodenext',
            '--lib','es2022','--noEmitOnError', 'Client.mts', *(root / k / 'Consumer.mts' for k in probes)],
           check=True,cwd=game,timeout=60)
    for key in probes:
        sp.run(['node','Consumer.mjs'],check=True,cwd=root / key,timeout=30)
    print('PASS standalone TypeScript: Three with Render; water-free Steps with Motion and Render')
    sp.run(['node','Client.mjs'],check=True,cwd=game,timeout=30)
    (game / 'main.mjs').write_text('''import {createMotion} from 'afterform';
const walker = await createMotion();
const pose = walker.step(1/60,{position:[0,0,0]});
if (!pose.feet.left.grounded) throw Error('Missing floor contact');
''')
    sp.run([tools / 'esbuild','main.mjs','--bundle','--format=esm','--target=es2022','--minify','--outfile=play.mjs',
            '--metafile=stats.json'],check=True,cwd=game,timeout=30)
    imports = json.loads((game / 'stats.json').read_text())['outputs']['play.mjs']['inputs']
    included = {Path(p).name for p,v in imports.items() if v['bytesInOutput'] and p.startswith('node_modules/')}
    assert included == {'AfterformMotion.mjs'}, included
    sp.run(['node','play.mjs'],check=True,cwd=game,timeout=30)
    print('PASS npm, strict types, ES2022 bundle with only Motion, exact match to Web.zip',
          hashlib.sha256(args.tarball.read_bytes()).hexdigest())
