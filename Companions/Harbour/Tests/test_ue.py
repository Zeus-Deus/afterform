"""Private, offline Linux UE 5.9 proof. The two installers only see a disposable project.

Use the exact preview kit with --kit-zip. For --case upgrade also pass the original
public release with --prior-zip. See README for the required engine and sandbox.
"""

import argparse
import hashlib
import importlib.util
import io
import json
import math
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
HOST = "/work/Tide/Tide.uproject"
FROZEN = {
    "0.8.0": "dfd02d7348cb010e8a7787defd2238abd145a0b825733f531c701f4845104801",
    "0.9.0": "7943778197899bc1542f981e54722833a68eb108ff0d40b6777cef0e051ca8bd",
}


def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def unpack(path, version, base):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 1_000_000:
        raise ValueError(f"Expected a regular {version} plugin kit archive")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != FROZEN[version]:
        raise ValueError(f"Unexpected {version} kit bytes; no installer executed")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        archive.extractall(base / version)
    return base / version / "Afterform-Kit"


def manifest(folder):
    result = {}
    for file in sorted(folder.rglob("*")):
        if file.is_symlink():
            raise ValueError("Refusing symlink: " + file.name)
        if file.is_file():
            result[file.relative_to(folder).as_posix()] = digest(file)
    return result


def folders(run):
    for sub in ("home/.config", "home/.local/share", "tmp", "engine-saved", "intermediate", "userdata"):
        (run / sub).mkdir(parents=True)


def kitspec(case):
    names = []
    layers = ["core"]
    if case != "channel":
        names.append("DockGear")
        layers.append("extensions")
    if case in ("channel", "both"):
        names.append("MillRace")
        layers.append("environment")
    return names, layers, ["Afterform" + name.title() for name in layers]


def author(consumer, managed, case, kits, evidence):
    """Edit only the sample. The initial install predates the game's own plugins."""
    names, layers, modules = kitspec(case)
    initial = "0.8.0" if case == "upgrade" else "0.9.0"
    folders(managed)
    project = managed / "Tide"
    consumer.create_fixture(project, "Budget", ["Projects", *modules, *names])
    game = project / "Source/Tide"
    (game / "Tide.cpp").write_bytes((HERE / "Proof.cpp").read_bytes())
    build = game / "Tide.Build.cs"
    rules = build.read_text()
    defs = [
        f'        PrivateDefinitions.Add("{k}={int(name in names)}");'
        for k, name in [("WITH_DOCK_PROOF", "DockGear"), ("WITH_CHANNEL_PROOF", "MillRace")]
    ]
    build.write_text(rules.replace("        PCHUsage", "\n".join(defs) + "\n        PCHUsage"))
    launch = consumer.sandbox(managed)

    def install(label, *args, version="0.9.0"):
        launch(
            label,
            ["--bind", managed, "/work", *consumer.installer_mounts(kits[version])],
            "python3",
            "-IB",
            "/kit/Tools/Shore/install.py",
            HOST,
            *args,
        )
        src = managed / (label + ".log")
        shutil.copyfile(src, evidence / src.name)
        return src.read_text()

    before = manifest(project)
    assert "Preview only" in install("plan", *layers, version=initial) and manifest(project) == before
    install("install", *layers, "--apply", version=initial)
    descriptor = project / "Tide.uproject"
    config = json.loads(descriptor.read_bytes())
    for name in names:
        plugin = ROOT / "Plugins" / name
        for file in (plugin / (name + ".uplugin"), plugin / "Source" / name / (name + ".Build.cs")):
            if not file.is_file() or file.resolve() != file:
                raise ValueError(f"Missing or redirected plugin file: {file.name}")
        # Export source, not a local editor's Binaries/Intermediate or unrelated game content.
        manifest(plugin / "Source")
        target = project / "Plugins" / name
        shutil.copytree(plugin / "Source", target / "Source")
        shutil.copyfile(plugin / (name + ".uplugin"), target / (name + ".uplugin"))
        config["Plugins"].append({"Name": name, "Enabled": True})
    if "DockGear" in names:
        data = ROOT / ".afterform/extensions/dock_gear.json"
        dest = project / data.relative_to(ROOT)
        dest.parent.mkdir(parents=True)
        dest.write_bytes(data.read_bytes())
        for ver, kit in kits.items():
            label = "manifest-" + ver
            launch(
                label,
                [
                    "--ro-bind",
                    project,
                    "/work",
                    "--ro-bind",
                    kit / "Tools/Afterform/extensions.py",
                    "/validator.py",
                ],
                "python3",
                "-IB",
                "/validator.py",
                ".afterform/extensions",
            )
            assert "PASS 1 Afterform extension manifest" in (managed / (label + ".log")).read_text()
    descriptor.write_bytes((json.dumps(config, indent=3) + "\r\n").encode())
    consumer.check_project(managed, set(modules + names))
    return project, install


def check_stock(project, kit, modules):
    for name in modules:
        stock = manifest(kit / "Plugins" / name)
        assert stock and manifest(project / "Plugins" / name) == stock, name


def readings(log):
    rows = []
    for line in log.splitlines():
        if "RACK SAMPLE " not in line:
            continue
        values = line.split("RACK SAMPLE ", 1)[1].split()
        tick = int(values[0])
        wet = min(2, tick / 60)
        dry = tick / 60 - wet
        canvas = (1 - math.exp(-wet * 5.4)) * math.exp(-dry * 0.058 * 1.5)
        shell = (1 - math.exp(-wet * 3.8)) * math.exp(-dry * 0.68 * 1.5)
        expected = [canvas, shell, 1 + 0.78 * canvas, 1 + 0.08 * shell]
        numbers = list(map(float, values[1:]))
        assert all(abs(n - ref) < 0.00002 for n, ref in zip(numbers, expected, strict=True))
        rows.append([tick, *numbers])
    assert [r[0] for r in rows] == list(range(30, 301, 30))
    return rows


def build_and_run(consumer, run, engine, expected, version, evidence):
    """Fresh build per installed revision. Never mount either installer or authoring tree."""
    project = run / "Tide"
    folders(run)
    launch = consumer.sandbox(run)
    build = [
        "--bind",
        run,
        "/work",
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
    for sub in ("Build/Linux", "Build/BuildRules", "ScriptModules"):
        build += ["--ro-bind", engine / "Intermediate" / sub, "/UE/Engine/Intermediate/" + sub]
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
            "-Project=" + HOST,
            "-WaitMutex",
            "-NoEngineChanges",
            "-NoHotReloadFromIDE",
            "-MaxParallelActions=4",
            "-NoUBA",
        )
        text = (run / (target + ".log")).read_text(errors="replace")
        assert "Result: Succeeded" in text and "Compile Tide.cpp" in text
        for name in expected:
            assert name in text, (name, target)
    launch(
        "cook",
        build,
        "bash",
        batch + "RunUAT.sh",
        "BuildCookRun",
        "-project=" + HOST,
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
    stage = project / "Saved/StagedBuilds/Linux"
    consumer.check_project(stage, expected)
    assert (stage / "Engine/Content/Maps/Entry.umap").is_file()
    binary = stage / "Tide/Binaries/Linux/Tide"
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
    cook = (run / "cook.log").read_text(errors="replace")
    log = (run / "game.log").read_text(errors="replace")
    assert "BUILD SUCCESSFUL" in cook and "ExitCode=0 (Success)" in cook
    for token in ("Ensure condition failed", ": Error:", "Fatal error", "null PlayerInput", "HARBOUR FAIL"):
        assert token not in log and token not in cook, token
    receipt = project / "Binaries/Linux/Tide.target"
    built = set(json.loads(receipt.read_bytes())["BuildPlugins"])
    mounted = {s.split()[-1] for s in log.splitlines() if "Mounting Project plugin " in s}
    assert expected == mounted and expected <= built
    assert {m for m in built if m.startswith("Afterform")} == {
        m for m in expected if m.startswith("Afterform")
    }
    assert not {"PlayRelay", "Water"}.intersection(built) and "Mounting Engine plugin Water\n" not in log
    assert log.count("HARBOUR PASS /Engine/Maps/Entry stock=" + version) == 1 and "LogExit: Exiting." in log
    assert log.count("GEAR PASS ") == int("DockGear" in expected)
    assert log.count("CHANNEL PASS ") == int("MillRace" in expected)
    samples = readings(log) if "DockGear" in expected else []
    shutil.copyfile(receipt, evidence / receipt.name)
    print("PASS packaged consumer", version, sorted(mounted), "samples", len(samples), flush=True)
    return {
        "version": version,
        "kit": FROZEN[version],
        "plugins": sorted(mounted),
        "binary": digest(binary),
        "readings": samples,
        "messages": [
            s.split("Display: ")[-1]
            for s in log.splitlines()
            if any(x in s for x in ("CHANNEL PASS ", "GEAR PASS ", "HARBOUR PASS "))
        ],
    }


def prove(args, temp, evidence):
    # Pinned archives only. Import the original host fixture helpers, never another game's code.
    kits = {"0.9.0": unpack(args.kit_zip, "0.9.0", temp)}
    if args.case == "upgrade":
        kits["0.8.0"] = unpack(args.prior_zip, "0.8.0", temp)
    spec = importlib.util.spec_from_file_location("kit_fixture", kits["0.9.0"] / "Tests/Shore/consumer.py")
    consumer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(consumer)
    managed = temp / "Managed project"
    project, install = author(consumer, managed, args.case, kits, evidence)
    names, _, modules = kitspec(args.case)
    expected = set(names + modules)
    record = project / "Saved/AfterformInstall/manifest.json"
    original = record.read_bytes()

    def owned():
        paths = {"Tide.uproject": digest(project / "Tide.uproject")}
        for folder in ("Source", "Config", ".afterform", *("Plugins/" + n for n in names)):
            paths.update({folder + "/" + name: sha for name, sha in manifest(project / folder).items()})
        return paths

    authored = owned()
    phases = [("current", "0.9.0")]
    if args.case == "upgrade":
        phases = [("before", "0.8.0"), ("update", "0.9.0"), ("rollback", "0.8.0")]
    results = {}
    for label, version in phases:
        if label in ("update", "rollback"):
            initial = manifest(project)
            assert "Preview only" in install(label + "-plan", "--" + label) and manifest(project) == initial
            install(label, "--" + label, "--apply")
        before = manifest(project)
        status = json.loads(install(label + "-status", "--status", "--json"))
        assert manifest(project) == before and not status["legacy_providers"] and status["descriptor_changed"]
        assert status["installed"] == version and set(status["plugins"]) == set(modules)
        assert status["status"] == ("current" if version == "0.9.0" else "update_available")
        assert status["rollback"] == ("0.8.0" if label == "update" else None)
        if label == "rollback":
            assert record.read_bytes() == original
        assert authored == owned()
        check_stock(project, kits[version], modules)
        if args.install_only:
            print("PASS installed sources", label, version, sorted(expected))
            continue
        folder = evidence / label
        folder.mkdir()
        with tempfile.TemporaryDirectory(dir=temp, prefix="Cold build ") as path:
            run = Path(path)
            # Ignore installation receipts/backups only, never the active modules.
            shutil.copytree(project, run / "Tide", ignore=shutil.ignore_patterns("Saved"))
            consumer.check_project(run, expected)
            check_stock(run / "Tide", kits[version], modules)
            assert manifest(run / "Tide") == {k: v for k, v in before.items() if not k.startswith("Saved/")}
            try:
                results[label] = build_and_run(consumer, run, args.engine, expected, version, folder)
            finally:
                for log in run.glob("*.log"):
                    shutil.copyfile(log, folder / log.name)
        assert owned() == authored and manifest(project) == before
    if args.case == "upgrade" and results:
        assert (
            results["before"]["readings"] == results["update"]["readings"] == results["rollback"]["readings"]
        )
        print("PASS 0.8.0 -> 0.9.0 -> 0.8.0; identical project bytes and all three material traces")
    report = {"case": args.case, "authored": authored, "runs": results, "install_only": args.install_only}
    (evidence / "proof.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kit-zip", type=Path, required=True)
    parser.add_argument("--prior-zip", type=Path)
    parser.add_argument("--evidence", type=Path, required=True, help="New directory for private logs")
    parser.add_argument("--case", choices=("channel", "dock", "both", "upgrade"), default="both")
    parser.add_argument(
        "--install-only", action="store_true", help="No Unreal build; validate file transitions only"
    )
    args = parser.parse_args()
    if not __debug__:
        parser.error("Assertions must be enabled")
    if (args.case == "upgrade") != bool(args.prior_zip):
        parser.error("--prior-zip is required for upgrade only")
    if not args.install_only:
        if not os.getenv("UE_ROOT"):
            parser.error("Set UE_ROOT to an installed Unreal Engine 5.9 directory")
        args.engine = Path(os.environ["UE_ROOT"]).resolve() / "Engine"
        stamp = json.loads((args.engine / "Build/Build.version").read_bytes())
        assert (stamp["MajorVersion"], stamp["MinorVersion"]) == (5, 9)
    if not shutil.which("bwrap") or not sys.platform.startswith("linux"):
        parser.error("The isolated project proof needs bwrap on Linux")
    os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:4])
    evidence = args.evidence.absolute()
    evidence.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(prefix="Afterform harbour ", dir=os.getenv("TMPDIR")) as td:
        prove(args, Path(td), evidence)


if __name__ == "__main__":
    main()
