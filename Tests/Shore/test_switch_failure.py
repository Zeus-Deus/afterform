"""UE 5.9 Linux/NullRHI. Run with UE_ROOT set, passing a clean exported project directory.
Only the disposable copy under Saved/Shore/SwitchFix-* is instrumented. Requires bwrap.
"""
from pathlib import Path
import os
import struct
import subprocess
import sys
import tempfile

from consumer import ROOT, require, sandbox


# Run after the pawn's first real simulation step, before another tick can use a failed refit.
PROBE = r'''
    auto ProbeSwitch = [&]() -> bool
    {
        if (!Shore || !Shore->bReady || !Shore->bArtist || Athlete != 0)
            return false;
        auto& S = *Shore;
        using LabStudy = FShoreLab;
        const bool ChangeActor = FParse::Param(Cmd, TEXT("SwitchActor"));
        const bool BadPattern = FParse::Param(Cmd, TEXT("SwitchPattern"));
        const bool BadVest = FParse::Param(Cmd, TEXT("MissingVest"));
        if (ChangeActor && !S.Action(LabStudy::Pool))
            return false;
        if (BadPattern)
        {
            if (!S.Action(LabStudy::PatternStudy))
                return false;
            S.PatternStem = TEXT("OneStitch");
            // The re-export ends exactly at the first back probe and has no node past its last seam.
            const auto& W = S.Garment->Cloth;
            if (W.p.size() != 748 || W.stitches.back().a != 747)
                return false;
            S.Grip = 1.f;
        }
        Simulate(Step);
        const auto* Before = S.Garment;
        const auto* FramesBefore = S.Hall ? S.Hall->Frames.GetData() : nullptr;
        const auto* MeshBefore = Body->GetSkeletalMeshAsset();
        const auto* HairBefore = Body->GetMaterial(4);
        const int StageBefore = Stage, ModeBefore = S.Mode, Pins = ShoreObjects.Num();
        const int LensBefore = S.Lens, Parts = GetComponents().Num();
        const bool CapeBefore = S.bArtist;
        const auto NameBefore = Before->PatternName;
        const auto BoneMap = S.PatternBones;
        const auto* Points = Before->Cloth.p.data();
        S.Film.front().moisture = .37f;
        const int Code = ChangeActor ? LabStudy::Actor : BadPattern ? LabStudy::PatternStudy : LabStudy::Pool;
        for (int Try = 0; Try < 2; ++Try)
        {
            const bool Accepted = S.Action(Code);
            const auto& W = S.Garment->Cloth;
            UE_LOG(LogTemp, Display, TEXT("SWITCH accepted=%d athlete=%d mode=%d name=%s stitches=%d ease=%d pins=%d/%d"),
                   int(Accepted), Athlete, S.Mode, *S.Garment->PatternName, int(W.stitches.size()), S.EaseOpen.Num(),
                   ShoreObjects.Num(), Pins);
            if (Accepted || !S.bReady || Athlete != 0 || S.Mode != ModeBefore || Stage != StageBefore
                || S.Lens != LensBefore || S.bArtist != CapeBefore || S.Garment != Before || S.bReset
                || S.Garment->PatternName != NameBefore || S.PatternBones != BoneMap || W.p.data() != Points
                || Body->GetSkeletalMeshAsset() != MeshBefore || Body->GetMaterial(4) != HairBefore
                || GetComponents().Num() != Parts || S.Film.size() != W.p.size() || S.Film.front().moisture != .37f
                || int(W.stitches.size()) != S.EaseOpen.Num() || ShoreObjects.Num() != Pins
                || bool(S.Hall) != ChangeActor || (S.Hall && (!S.Hall->bInPool || S.Hall->Frames.GetData() != FramesBefore)))
                return false;
        }
        const auto Pass = S.Passes;
        Simulate(Step);
        if (S.Passes <= Pass || !S.Action(LabStudy::Hair) || !S.bReset)
            return false;
        return BadVest || (S.Action(LabStudy::Actor) && Athlete == 1 && S.Garment->PatternName == TEXT("Theo"));
    };
    UE_LOG(LogTemp, Display, TEXT("SWITCH %s"), ProbeSwitch() ? TEXT("PASS") : TEXT("FAIL"));
    FPlatformMisc::RequestExit(false);
'''


def run_checks(source, engine):
    run = Path(tempfile.mkdtemp(prefix='SwitchFix-', dir=ROOT / 'Saved/Shore'))
    print(run, flush=True)
    project = run / 'Afterform'
    for folder in ('Afterform', 'home/.config', 'home/.local/share', 'tmp', 'engine-saved', 'intermediate'):
        (run / folder).mkdir(parents=True, exist_ok=True)
    plugins = [p.relative_to(source) for p in (source / 'Plugins').glob('Afterform*/*')
               if p.name == 'Source' or p.suffix == '.uplugin']
    subprocess.run(['cp', '-a', '--reflink=auto', '--parents', 'Config', 'Content', 'Source', 'Tools',
                    'Afterform.uproject', *plugins, project], cwd=source, check=True)
    pawn = project / 'Source/Afterform/LabPawn.cpp'
    original = pawn.read_text()
    marker = '    Simulate(Step);\n    UpdateComparison();'
    require(marker in original, 'Missing BeginPlay hook')
    original = original.replace('#include "ShoreLab.h"', '#include "ShoreLab.h"\n#include "ShorePool.h"', 1)
    pawn.write_text(original.replace(marker, marker + PROBE, 1))
    with (project / 'Config/DefaultEngine.ini').open('a') as ini:
        ini.write('\n[DerivedDataCacheGraphs]\nSwitch=(EnginePak=InstalledEnginePak, InstalledLocal)\n')
    mounts = ['--bind', run, '/work', '--ro-bind', engine, '/UE/Engine',
              '--bind', run / 'engine-saved', '/UE/Engine/Saved', '--bind', run / 'intermediate', '/UE/Engine/Intermediate']
    for folder in ('Build/Linux', 'Build/BuildRules', 'ScriptModules'):
        mounts += ['--ro-bind', engine / 'Intermediate' / folder, '/UE/Engine/Intermediate/' + folder]
    launch = sandbox(run)
    uproject = '/work/Afterform/Afterform.uproject'
    launch('build', mounts, 'bash', '/UE/Engine/Build/BatchFiles/Linux/Build.sh', 'AfterformEditor', 'Linux',
           'Development', '-Project=' + uproject, '-WaitMutex', '-NoEngineChanges', '-NoHotReloadFromIDE',
           '-MaxParallelActions=4', '-NoUBA')
    failures = []
    for label, missing, flag in [('study', 'Mira.afa', ''), ('actor', 'Theo.afa', '-SwitchActor'),
                                 ('vest', 'Theo.afw', '-SwitchActor -MissingVest'),
                                 ('pattern', 'Mira.afw', '-SwitchPattern'), ('pool', 'M_Deck.uasset', '')]:
        folder = 'Hall/Shore' if label == 'pool' else 'Motion'
        assets = project / 'Content' / folder
        visible = run / label
        visible.mkdir()
        require(not missing or (assets / missing).is_file(), 'Invalid failure fixture')
        omitted = {missing, 'Mira.afu'} if label == 'pattern' else {missing}
        files = [p for p in assets.iterdir() if p.name not in omitted]
        subprocess.run(['cp', '-a', '--reflink=auto', *files, visible], check=True)
        if label == 'pattern':
            data = bytearray((visible / 'TideCape.afw').read_bytes())
            n, m, pairs, bones = struct.unpack_from('<4I', data, 4)
            start = 20 + 32 * bones
            faces = data[start + 68 * n: start + 68 * n + 4 * m]
            # Keep complete triangles and only two pairs. The final seam endpoint is the last node.
            indices = [i for tri in struct.iter_unpack('<3I', faces) if max(tri) < 748 for i in tri]
            header = struct.pack('<4s4I', b'AFW1', 748, len(indices), 2, bones)
            surface = header + data[20:start + 68 * 748] + struct.pack(f'<{len(indices)}I', *indices)
            (visible / 'Mira.afw').write_bytes(surface + struct.pack('<4I', 0, 48, 747, 746))
            struct.pack_into('<I', data, 12, 1)
            (visible / 'OneStitch.afw').write_bytes(data[: -8 * (pairs - 1)])
        launch(label, [*mounts, '--ro-bind', visible, '/work/Afterform/Content/' + folder],
               '/UE/Engine/Binaries/Linux/UnrealEditor', uproject, '/Game/Hall/L_Gallery', '-game', '-nullrhi',
               '-RenderOffScreen', '-unattended', '-nosound', '-nosplash', '-nocrashreports', '-NoP4', '-stdout',
               '-NoLogTimes', '-NoTrace', '-noanalytics', '-ddc=Switch', '-AFShore=1', '-AFCape', '-AFWet',
               '-AFLens=2', *flag.split())
        log = (run / (label + '.log')).read_text(errors='replace')
        print('\n'.join(line for line in log.splitlines() if 'SWITCH ' in line), flush=True)
        if 'SWITCH PASS' not in log:
            failures.append(label)
    require(not failures, f'Failed switches: {failures}')


if __name__ == '__main__':
    os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:4])
    (ROOT / 'Saved/Shore').mkdir(parents=True, exist_ok=True)
    run_checks(Path(sys.argv[1]).resolve(), Path(os.environ['UE_ROOT']).resolve() / 'Engine')
