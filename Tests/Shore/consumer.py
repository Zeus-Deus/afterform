"""Cold Linux UE 5.9 NullRHI test (requires bwrap and user namespaces).

UE_ROOT=... python3 Tests/Shore/consumer.py [--kit DIR]
DIR contains Tools/Shore/install.py and Plugins. Each run leaves its project and
logs under Saved/Shore/Consumer-*; delete the printed directory to reclaim space.
"""

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LAYERS = {
    "environment": ("Tide", "TIDE", ("AfterformCore", "AfterformEnvironment")),
    "hair": ("Hair", "HAIR", ("AfterformCore", "AfterformHair")),
    "interaction": ("Touch", "TOUCH", ("AfterformCore", "AfterformInteraction")),
    "core": ("Budget", "BUDGET", ("AfterformCore",)),
    "dynamics": ("Dynamics", "DYNAMICS", ("AfterformDynamics",)),
    "motion": ("Motion", "MOTION", ("AfterformCore", "AfterformMotion")),
    "face": ("Face", "FACE", ("AfterformCore", "AfterformFace")),
    "extensions": ("Extensions", "EXTENSIONS", ("AfterformExtensions",)),
}
EXPECTED = set(LAYERS["environment"][2])


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def check_project(base, expected=EXPECTED, engine_water=False):
    descriptor = base / "Tide/Tide.uproject"
    require(descriptor.is_file(), f"Missing {descriptor}")
    refs = json.loads(descriptor.read_text())["Plugins"]
    enabled = {ref["Name"] for ref in refs if ref["Enabled"]}
    installed = {p.stem for p in (descriptor.parent / "Plugins").rglob("*.uplugin")}
    allowed = expected | {"Water"} if engine_water else expected
    require(enabled == allowed and installed == expected, f"Unexpected plugins: {enabled=} {installed=}")
    assets = [p for p in descriptor.parent.rglob("*") if p.suffix in (".umap", ".uasset")]
    require(not assets, f"Unexpected project assets: {assets[:3]}")


def verify(run, layer="environment", engine_water=False):
    _, tag, dependencies = LAYERS[layer]
    expected = set(dependencies)
    receipt = json.loads((run / "Tide/Binaries/Linux/Tide.target").read_text())
    built = {p for p in receipt["BuildPlugins"] if p.startswith("Afterform") or p == "PlayRelay"}
    require(built == expected, f"Unexpected game build plugins: {built}")
    require(("Water" in receipt["BuildPlugins"]) == engine_water, "Unexpected Epic Water build dependency")
    stage = run / "Tide/Saved/StagedBuilds/Linux"
    check_project(stage, expected, engine_water)
    require((stage / "Engine/Content/Maps/Entry.umap").is_file(), "Missing cooked Entry map")
    log = (run / "game.log").read_text(errors="replace")
    require(": Error:" not in log, "Staged game reported errors; see game.log")
    mounted = {line.split()[-1] for line in log.splitlines() if "Mounting Project plugin " in line}
    require(mounted == expected, f"Unexpected mounted plugins: {mounted}")
    engine = {line.split()[-1] for line in log.splitlines() if "Mounting Engine plugin " in line}
    require(("Water" in engine) == engine_water, "Unexpected Epic Water mount")
    mark = tag + " PASS /Engine/Maps/Entry"
    require(mark in log and "Ensure condition failed" not in log, "Staged game did not validate " + layer)
    if layer == "environment":
        require("FLOW PASS custom source" in log, "No custom-source / grid / rings gameplay receipt")
        require("FLOW SWAP PASS" in log, "No verified source swap or failed-reconfiguration recovery")
        print(next(line for line in log.splitlines() if "FLOW SWAP PASS" in line))
        print(next(line for line in log.splitlines() if "FLOW PASS custom source" in line))
    print(next(line for line in log.splitlines() if mark in line))
    print("PASS cooked game, exactly", sorted(expected))


def create_project(project, layer="environment", engine_sample=None):
    fixture_name, _, modules = LAYERS[layer]
    if engine_sample is not None:
        require(layer == "environment", "Engine Water example requires --layer environment")
    create_fixture(project, fixture_name, modules, engine_sample)


def create_fixture(project, fixture_name, modules, engine_sample=None):
    """Share the blank project, never another layer's generated header or module rules."""
    plugins = [{"Name": "AndroidFileServer", "Enabled": False}]
    if engine_sample is not None:
        plugins.append({"Name": "Water", "Enabled": True})
        modules = (*modules, "Water")
    else:
        # UE 5.9 enables ChaosCloth and AllToolsets by default. Their dependency
        # chains pull in Water even in a blank project. Opt out in this fixture
        # only; the installer must not change engine defaults in somebody's game.
        for name in (
            "Water",
            "Buoyancy",
            "ChaosCloth",
            "AllToolsets",
            "ChaosClothAsset",
            "ChaosClothAssetDataflowNodes",
            "ChaosClothAssetEditorCore",
            "ChaosClothAssetToolset",
            "MovieRenderPipeline",
            "MovieRenderPipelineToolset",
        ):
            plugins.append({"Name": name, "Enabled": False})
    src = project / "Source"
    (src / "Tide").mkdir(parents=True)
    (project / "Content").mkdir()
    (project / "Config").mkdir()
    (project / "Tide.uproject").write_text(
        json.dumps(
            {
                "FileVersion": 3,
                "EngineAssociation": "5.9",
                "Plugins": plugins,
                "Modules": [{"Name": "Tide", "Type": "Runtime", "LoadingPhase": "Default"}],
            }
        )
    )
    (project / "Config/DefaultEngine.ini").write_text("""[/Script/EngineSettings.GameMapsSettings]
GameDefaultMap=/Engine/Maps/Entry
EditorStartupMap=/Engine/Maps/Entry

; NullRHI-only fixture. No Vulkan shader permutations are needed for this test.
[/Script/LinuxTargetPlatform.LinuxTargetSettings]
!TargetedRHIs=ClearArray

[DerivedDataCacheGraphs]
Tide=(EnginePak=InstalledEnginePak, InstalledLocal)
""")
    (project / "Config/DefaultInput.ini").write_text("""[/Script/Engine.InputSettings]
DefaultPlayerInputClass=/Script/EnhancedInput.EnhancedPlayerInput
DefaultInputComponentClass=/Script/EnhancedInput.EnhancedInputComponent
""")
    (project / "Config/DefaultGame.ini").write_text("""[/Script/UnrealEd.ProjectPackagingSettings]
UsePakFile=False
bUseIoStore=False
bUseZenStore=False
""")
    for name, kind in [("Tide", "Game"), ("TideEditor", "Editor")]:
        (src / f"{name}.Target.cs").write_text(f"""using UnrealBuildTool;
public class {name}Target : TargetRules
{{
    public {name}Target(TargetInfo Target) : base(Target)
    {{
        Type = TargetType.{kind};
        DefaultBuildSettings = BuildSettingsVersion.V8;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
        ExtraModuleNames.Add("Tide");
    }}
}}
""")
    (src / "Tide/Tide.Build.cs").write_text(
        """using UnrealBuildTool;
public class Tide : ModuleRules
{
    public Tide(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new[] {
            "Core", "CoreUObject", "Engine", __MODULES__
        });
    }
}
""".replace("__MODULES__", ", ".join(json.dumps(s) for s in modules))
    )
    if engine_sample is not None:
        for suffix in (".h", ".cpp"):
            source = engine_sample / ("CoveWaterBridge" + suffix)
            require(source.is_file(), "Missing game-side adapter: " + source.name)
            (src / "Tide" / source.name).write_bytes(source.read_bytes())
    fixture = Path(__file__).with_name("ConsumerFixtures") / (fixture_name + ".cpp")
    (src / "Tide/Tide.cpp").write_bytes(fixture.read_bytes())
    header = fixture.with_suffix(".h")
    if header.is_file():
        (src / "Tide" / header.name).write_bytes(header.read_bytes())


def sandbox(run):
    def launch(label, mounts, *args):
        log = run / f"{label}.log"
        print(label, flush=True)
        cmd = [
            "bwrap",
            "--unshare-all",
            "--die-with-parent",
            "--proc",
            "/proc",
            "--dev",
            "/dev",
            "--ro-bind",
            "/usr",
            "/usr",
            "--ro-bind",
            "/etc",
            "/etc",
            "--ro-bind",
            "/sys",
            "/sys",
            "--ro-bind",
            "/bin",
            "/bin",
            "--ro-bind",
            "/lib",
            "/lib",
            "--ro-bind",
            "/lib64",
            "/lib64",
            "--bind",
            run / "tmp",
            "/tmp",
            "--bind",
            run / "home",
            "/home/test",
            *mounts,
            "--chdir",
            "/work",
            "--",
            *args,
        ]
        env = {
            "PATH": "/usr/bin:/bin",
            "HOME": "/home/test",
            "USER": "test",
            "LANG": "C.UTF-8",
            "uebp_EngineSavedFolder": "/work/engine-saved",
            "uebp_LogFolder": "/work/uat",
            "DOTNET_CLI_TELEMETRY_OPTOUT": "1",
            "DOTNET_PROCESSOR_COUNT": "4",
        }
        with log.open("w") as stream:
            result = subprocess.run(
                cmd,
                env=env,
                stdout=stream,
                stderr=subprocess.STDOUT,
                timeout=120 if label == "game" else 2400,
                check=False,
            )
        require(result.returncode == 0, f"{label} failed ({result.returncode}): {log}")

    return launch


def installer_mounts(kit):
    # Installers in source checkouts and source archives require the real project
    # descriptor. Standalone kits must still pass their own inventory check.
    project = kit / "Afterform.uproject"
    mounts = [
        "--ro-bind",
        kit / "Tools/Shore/install.py",
        "/kit/Tools/Shore/install.py",
        "--ro-bind",
        kit / "Plugins",
        "/kit/Plugins",
    ]
    if project.is_file() and not project.is_symlink():
        mounts += ["--ro-bind", project, "/kit/Afterform.uproject"]
    return mounts


def smoke(kit, engine, layer="environment", engine_water=False):
    output = ROOT / "Saved/Shore"
    output.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix="Consumer-", dir=output))
    print(run, flush=True)
    bridge = kit / "Examples/Water/EngineWater" if engine_water else None
    create_project(run / "Tide", layer, bridge)
    for folder in ("home/.config", "home/.local/share", "tmp", "engine-saved", "intermediate", "userdata"):
        (run / folder).mkdir(parents=True)
    launch = sandbox(run)
    project = "/work/Tide/Tide.uproject"
    work = ["--bind", run, "/work"]
    launch(
        "install",
        [*work, *installer_mounts(kit)],
        "python3",
        "-B",
        "/kit/Tools/Shore/install.py",
        project,
        layer,
        "--apply",
    )
    check_project(run, set(LAYERS[layer][2]), engine_water)

    # Neither the kit nor the original game is mounted during compilation or cooking.
    # UAT writes Intermediate/Build/BuildCookRun; UBT may clean EditorRuns.
    # Expose only the installed libraries and build rules beneath that tree.
    build = [
        *work,
        "--ro-bind",
        engine,
        "/UE/Engine",
        "--bind",
        run / "engine-saved",
        "/UE/Engine/Saved",
        "--bind",
        run / "intermediate",
        "/UE/Engine/Intermediate",
    ]
    for subdir in ("Build/Linux", "Build/BuildRules", "ScriptModules"):
        build += ["--ro-bind", engine / "Intermediate" / subdir, "/UE/Engine/Intermediate/" + subdir]
    batch = "/UE/Engine/Build/BatchFiles/"
    for target in ("TideEditor", "Tide"):
        launch(
            target,
            build,
            "bash",
            batch + "Linux/Build.sh",
            target,
            "Linux",
            "Development",
            "-Project=" + project,
            "-WaitMutex",
            "-NoEngineChanges",
            "-NoHotReloadFromIDE",
            "-MaxParallelActions=4",
            "-NoUBA",
        )
    cook_and_run(run, build, layer, engine_water)
    if engine_water:
        log = (run / "game.log").read_text(errors="replace")
        require("ENGINE WATER PASS" in log, "Engine Water example did not validate")
        print(next(line for line in log.splitlines() if "ENGINE WATER PASS" in line))


def cook_and_run(run, build, layer="environment", engine_water=False):
    launch = sandbox(run)
    launch(
        "cook",
        build,
        "bash",
        "/UE/Engine/Build/BatchFiles/RunUAT.sh",
        "BuildCookRun",
        "-project=/work/Tide/Tide.uproject",
        "-platform=Linux",
        "-clientconfig=Development",
        "-nop4",
        "-nocompileuat",
        "-nocompileeditor",
        "-skipbuild",
        "-cook",
        "-map=/Engine/Maps/Entry",
        "-stage",
        "-nodebuginfo",
        "-unattended",
        "-AdditionalCookerOptions=-nullrhi -nosound -ddc=Tide -NoZenStore -NoSplash "
        "-noanalytics -ForceDisableSaveGlobalShaders",
    )

    # Run only the staged files, with no editor or build tree visible.
    stage = run / "Tide/Saved/StagedBuilds/Linux"
    launch(
        "game",
        ["--bind", stage, "/work", "--bind", run / "userdata", "/user"],
        "/work/Tide/Binaries/Linux/Tide",
        "-nullrhi",
        "-nosound",
        "-unattended",
        "-nosplash",
        "-stdout",
        "-FullStdOutLogOutput",
        "-noanalytics",
        "-UserDir=/user",
        "-ExecCmds=quit",
    )
    verify(run, layer, engine_water)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kit", type=Path, default=ROOT)
    parser.add_argument("--layer", choices=tuple(LAYERS), default="environment")
    parser.add_argument(
        "--engine-water", action="store_true", help="Test the optional game-owned Water plugin bridge"
    )
    args = parser.parse_args()
    require(os.getenv("UE_ROOT"), "Set UE_ROOT to an installed UE 5.9 root")
    os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:4])
    smoke(args.kit.resolve(), Path(os.environ["UE_ROOT"]).resolve() / "Engine", args.layer, args.engine_water)
