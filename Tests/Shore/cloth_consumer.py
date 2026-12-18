"""Cold Blender -> UE 5.9 Linux Cloth consumer. Requires bwrap and user namespaces.

UE_ROOT=... python3 -B Tests/Shore/cloth_consumer.py [--kit DIR]
DIR is the kit root (Plugins and Tools/Shore). Runs are independent; remove the
printed Saved/Shore/CapeConsumer-* directory to reclaim space. NullRHI, not a render test.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
from consumer import ROOT, create_project, require, sandbox

EXPECTED = {'AfterformCore', 'AfterformCloth'}
PATTERNS = {'TideCape.afw', 'TideCape.afu'}
PROJECT = '/work/Tide/Tide.uproject'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def generate(run, kit):
    # No project, input .blend, engine or plugin tree in the authoring sandbox.
    output = run / 'export'
    output.mkdir()
    mounts = ['--bind', output, '/work', '--tmpfs', '/tmp', '--tmpfs', '/home/test']
    # Some distro Blender builds link these libraries even for CPU-only authoring.
    for libs in ('/opt/rocm/lib', '/opt/intel/oneapi/compiler/latest/lib'):
        mounts += ['--ro-bind-try', libs, libs]
    for script in ('example_garment.py', 'export_garment.py', 'pattern.py'):
        mounts += ['--ro-bind', kit / 'Tools/Shore' / script, '/tools/' + script]
    sandbox(run)('blender', mounts, 'env', 'ALSOFT_DRIVERS=null',
                 'blender', '-b', '--factory-startup', '--disable-autoexec',
                 '-t', '3', '--python-exit-code', '1', '-P', '/tools/example_garment.py', '--', '/work')
    for name in PATTERNS | {'TideCape.blend'}:
        path = output / name
        require(path.is_file() and not path.is_symlink() and path.stat().st_size, f'Missing export: {name}')
    return output


def check_project(project, export):
    descriptor = json.loads((project / 'Tide.uproject').read_text())
    enabled = {ref['Name'] for ref in descriptor['Plugins'] if ref['Enabled']}
    installed = {p.stem for p in (project / 'Plugins').rglob('*.uplugin')}
    require(enabled == installed == EXPECTED, f'Unexpected plugins: {enabled=} {installed=}')
    require([m['Name'] for m in descriptor['Modules']] == ['Tide'], 'Unexpected project module')
    assets = [p for p in project.rglob('*') if p.suffix in ('.umap', '.uasset', '.blend', '.py')]
    require(not assets, f'Unexpected project assets/scripts: {assets[:3]}')
    content = project / 'Content'
    files = {p.relative_to(content).as_posix() for p in content.rglob('*') if p.is_file()}
    require(files == {'Motion/' + name for name in PATTERNS}, f'Unexpected project content: {files}')
    for name in PATTERNS:
        require(digest(content / 'Motion' / name) == digest(export / name), f'Changed pattern: {name}')


def install(run, kit, project, export):
    # Reuse the blank Tide project, targets, Entry and NullRHI config only.
    create_project(project)
    src = project / 'Source/Tide'
    rules = src / 'Tide.Build.cs'
    rules.write_text(rules.read_text().replace('AfterformEnvironment', 'AfterformCloth'))
    fixture = Path(__file__).with_name('ConsumerFixtures') / 'Cape.cpp'
    require(fixture.is_file(), 'Missing cooked Cape.cpp assertions')
    shutil.copyfile(fixture, src / 'Tide.cpp')
    with (project / 'Config/DefaultGame.ini').open('a') as config:
        config.write('+DirectoriesToAlwaysStageAsUFS=(Path="Motion")\n')
    motion = project / 'Content/Motion'
    motion.mkdir()
    for name in PATTERNS:
        shutil.copyfile(export / name, motion / name)

    installer = 'Tools/Shore/install.py'
    sandbox(run)('install', ['--bind', project.parent, '/work', '--tmpfs', '/tmp', '--tmpfs', '/home/test',
                             '--ro-bind', kit / installer, '/kit/' + installer,
                             '--ro-bind', kit / 'Plugins', '/kit/Plugins'],
                 'python3', '-B', '/kit/' + installer, PROJECT, 'cloth', '--apply')
    check_project(project, export)
    record = json.loads((project / 'Saved/AfterformInstall/manifest.json').read_text())
    require(set(record['plugins']) == EXPECTED, 'Installer selected unexpected plugins')
    for plugin, files in record['plugins'].items():
        for name, sha in files.items():
            rel = Path('Plugins') / plugin / name
            require(not Path(name).is_absolute() and '..' not in Path(name).parts, 'Bad install manifest path')
            require(digest(kit / rel) == sha == digest(project / rel), f'Kit mismatch: {rel}')


def cook(run, engine, project):
    # The authoring directory, installer, kit and checkout are not mounted.
    launch = sandbox(run)
    build = ['--bind', project.parent, '/work', '--ro-bind', engine, '/UE/Engine',
             '--bind', project.parent / 'engine-saved', '/UE/Engine/Saved',
             '--bind', run / 'intermediate', '/UE/Engine/Intermediate']
    for subdir in ('Build/Linux', 'Build/BuildRules', 'ScriptModules'):
        build += ['--ro-bind', engine / 'Intermediate' / subdir, '/UE/Engine/Intermediate/' + subdir]
    batch = '/UE/Engine/Build/BatchFiles/'
    for target in ('TideEditor', 'Tide'):
        launch(target, build, 'env', 'DOTNET_PROCESSOR_COUNT=3', 'bash', batch + 'Linux/Build.sh',
               target, 'Linux', 'Development',
               '-Project=' + PROJECT, '-WaitMutex', '-NoEngineChanges', '-NoHotReloadFromIDE',
               '-MaxParallelActions=3', '-NoUBA')
    receipt = json.loads((project / 'Binaries/Linux/Tide.target').read_text())
    version = receipt['Version']
    require((version['MajorVersion'], version['MinorVersion']) == (5, 9), 'Expected UE 5.9')
    require(receipt['TargetName'] == 'Tide' and receipt['TargetType'] == 'Game', 'Wrong receipt')
    built = {p for p in receipt['BuildPlugins'] if p.startswith('Afterform') or p == 'PlayRelay'}
    require(built == EXPECTED, f'Unexpected game build plugins: {built}')
    require('ProceduralMeshComponent' in receipt['BuildPlugins'], 'Missing engine mesh plugin')
    launch('cook', build, 'env', 'DOTNET_PROCESSOR_COUNT=3', 'bash', batch + 'RunUAT.sh',
           'BuildCookRun', '-project=' + PROJECT,
           '-platform=Linux', '-clientconfig=Development', '-nop4', '-nocompileuat', '-nocompileeditor',
           '-skipbuild', '-cook', '-map=/Engine/Maps/Entry', '-stage', '-nodebuginfo', '-unattended',
           '-AdditionalCookerOptions=-nullrhi -nosound -ddc=Tide -NoZenStore -NoSplash '
           '-noanalytics -ForceDisableSaveGlobalShaders')


def play(run, stage, export):
    check_project(stage / 'Tide', export)
    require((stage / 'Engine/Content/Maps/Entry.umap').is_file(), 'Missing cooked Entry map')
    manifest = (stage / 'Manifest_UFSFiles_Linux.txt').read_text().splitlines()
    ufs = {line.partition('\t')[0] for line in manifest}
    require({'Tide/Content/Motion/' + name for name in PATTERNS} <= ufs, 'Patterns not staged as UFS')
    inputs = ['Tide/Binaries/Linux/Tide', 'Engine/Content/Maps/Entry.umap',
              *sorted('Tide/Content/Motion/' + name for name in PATTERNS)]
    (run / 'stage.sha256').write_text(''.join(f'{digest(stage / path)}  {path}\n' for path in inputs))
    # Only the staged build plus a clean writable profile. No engine installation or build tree.
    sandbox(run)('game', ['--ro-bind', stage, '/work', '--bind', run / 'userdata', '/user',
                          '--tmpfs', '/tmp', '--tmpfs', '/home/test'],
                 '/work/Tide/Binaries/Linux/Tide', '-nullrhi', '-nosound', '-unattended', '-nosplash',
                 '-stdout', '-FullStdOutLogOutput', '-noanalytics', '-UserDir=/user', '-ExecCmds=quit')
    log = (run / 'game.log').read_text(errors='replace')
    require(': Error:' not in log and 'CAPE FAIL' not in log, 'Staged game reported errors; see game.log')
    mounted = {line.split()[-1] for line in log.splitlines() if 'Mounting Project plugin ' in line}
    require(mounted == EXPECTED, f'Unexpected mounted plugins: {mounted}')
    require('Mounting Engine plugin ProceduralMeshComponent' in log, 'Engine mesh plugin not mounted')
    passed = [line for line in log.splitlines() if 'CAPE PASS /Engine/Maps/Entry ' in line]
    require(passed, 'No cooked cape assertion result; see game.log')
    controls = [line for line in log.splitlines() if 'CAPE CONTROL PASS:' in line]
    require(controls, 'Missing active fastener/pressure assertions')
    print(controls[0])
    print(passed[0])


def smoke(kit, engine):
    output = ROOT / 'Saved/Shore'
    output.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix='CapeConsumer-', dir=output))
    print(run, flush=True)
    for folder in ('home/.config', 'home/.local/share', 'tmp', 'build/engine-saved', 'intermediate', 'userdata'):
        (run / folder).mkdir(parents=True)
    project = run / 'build/Tide'
    export = generate(run, kit)
    install(run, kit, project, export)
    cook(run, engine, project)
    play(run, project / 'Saved/StagedBuilds/Linux', export)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kit', type=Path, default=ROOT)
    args = parser.parse_args()
    require(os.getenv('UE_ROOT'), 'Set UE_ROOT to an installed UE 5.9 root')
    os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:3])
    smoke(args.kit.resolve(), Path(os.environ['UE_ROOT']).resolve() / 'Engine')
