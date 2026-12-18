"""Install just the chosen Afterform UE 5.9 plugins. Preview first; --apply changes a closed project."""

from __future__ import annotations
import argparse, hashlib, json, os, shutil, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLUGINS = {
    s.lower(): "Afterform" + s
    for s in ("Core", "Dynamics", "Hair", "Cloth", "Interaction", "Environment", "Extensions")
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inventory(folder, source=False):
    if folder.is_symlink():
        raise ValueError("Refusing to follow a plugin symlink")
    result = {}
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(folder)
        if path.is_symlink():
            raise ValueError("Refusing to follow plugin symlinks")
        if rel.parts[0] in ("Binaries", "Intermediate", "Saved", "DerivedDataCache"):
            continue
        if (
            source
            and rel.parts[0] != "Source"
            and rel.as_posix() not in ("README.md", "LICENSE", folder.name + ".uplugin")
        ):
            continue
        if path.is_file():
            result[rel.as_posix()] = digest(path.read_bytes())
    return result


def atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        name = Path(f.name)
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    try:
        if path.exists():
            name.chmod(path.stat().st_mode & 0o777)
        name.replace(path)
    finally:
        name.unlink(missing_ok=True)


def run(project, modules, apply, undo):
    if not project.is_file() or project.suffix != ".uproject" or project.is_symlink():
        raise ValueError("Select a regular .uproject file")
    project = project.resolve()
    base = project.parent
    plugins = base / "Plugins"
    store = base / "Saved/AfterformInstall"
    record = store / "manifest.json"
    for folder in (plugins, base / "Saved", store, record):
        if folder.is_symlink():
            raise ValueError("Refusing to write through a symlink: " + folder.name)
    raw = project.read_bytes()
    config = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(config, dict) or not isinstance(config.get("Plugins", []), list):
        raise ValueError("Invalid Unreal project")
    association = config.get("EngineAssociation", "")
    if (
        association
        and association[0].isdigit()
        and not (association == "5.9" or association.startswith("5.9."))
    ):
        raise ValueError("This kit targets Unreal 5.9")
    if undo:
        if modules or not record.is_file():
            raise ValueError("Undo needs a previous local installation and no module names")
        previous = json.loads(record.read_text())
        original = store / "original.uproject.bak"
        if (
            original.is_symlink()
            or previous["file"] != project.name
            or digest(raw) != previous["applied"]
            or digest(original.read_bytes()) != previous["original"]
        ):
            raise ValueError("Project changed since installation. Merge by hand to avoid losing edits.")
        for name, expected in previous["plugins"].items():
            if name not in PLUGINS.values() or inventory(plugins / name) != expected:
                raise ValueError("Plugin changed after installation: " + name)
        print(
            "Restore previous descriptor. Move unchanged plugins and generated build files into Saved/AfterformInstall."
        )
        if apply:
            dest = Path(tempfile.mkdtemp(dir=store, prefix="removed-"))
            moved = []
            try:
                for name in previous["plugins"]:
                    (plugins / name).rename(dest / name)
                    moved.append(name)
                atomic(project, original.read_bytes())
                record.rename(dest / "manifest.json")
                original.rename(dest / "original.uproject.bak")
            except BaseException:
                for name in reversed(moved):
                    (dest / name).rename(plugins / name)
                atomic(project, raw)
                if (dest / "manifest.json").exists():
                    (dest / "manifest.json").rename(record)
                raise
        return
    if not modules:
        raise ValueError("Choose one or more: " + ", ".join(PLUGINS))
    try:
        chosen = {PLUGINS[m.lower()] for m in modules}
    except KeyError as e:
        raise ValueError("Unknown module " + str(e)) from None
    if chosen - {"AfterformDynamics", "AfterformExtensions"}:
        chosen.add("AfterformCore")
    items = {}
    refs = config.setdefault("Plugins", [])
    if any(not isinstance(p, dict) or not isinstance(p.get("Name"), str) for p in refs):
        raise ValueError("Malformed project plugin reference")
    existing = {p["Name"].lower(): p for p in refs}
    for name in sorted(chosen):
        src = ROOT / "Plugins" / name
        dst = plugins / name
        files = inventory(src, True)
        if name + ".uplugin" not in files:
            raise ValueError("Incomplete kit: " + name)
        entry = existing.get(name.lower())
        if entry and not entry.get("Enabled"):
            raise ValueError("The project explicitly disables " + name)
        if dst.is_symlink():
            raise ValueError("Refusing plugin symlink " + name)
        if dst.exists():
            if not entry or inventory(dst) != files:
                raise ValueError("Will not replace existing directory: " + name)
            print("Already installed:", name)
            continue
        print("Add", name, "(" + str(len(files)) + " files)")
        items[name] = files
        if not entry:
            refs.append({"Name": name, "Enabled": True})
    if not items:
        return
    if record.exists():
        raise ValueError("Undo this installation before selecting a different set, or merge by hand.")
    if not apply:
        print("Preview only. Close the editor, then repeat with --apply.")
        return
    updated = (json.dumps(config, indent=2, ensure_ascii=False) + "\n").encode()
    manifest = {"file": project.name, "original": digest(raw), "applied": digest(updated), "plugins": items}
    store.mkdir(parents=True, exist_ok=True)
    plugins.mkdir(exist_ok=True)
    original = store / "original.uproject.bak"
    if original.exists() or original.is_symlink():
        raise ValueError("Previous backup exists; inspect Saved/AfterformInstall")
    moved = []
    with tempfile.TemporaryDirectory(dir=store) as tmp:
        staging = Path(tmp)
        for name, files in items.items():
            for rel in files:
                target = staging / name / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / "Plugins" / name / rel, target)
            if inventory(staging / name) != files:
                raise ValueError("Copy verification failed")
        if project.read_bytes() != raw:
            raise ValueError("Project changed during setup")
        atomic(original, raw)
        try:
            for name in items:
                if (plugins / name).exists():
                    raise ValueError("Project changed during setup")
                (staging / name).rename(plugins / name)
                moved.append(name)
            atomic(record, json.dumps(manifest, indent=2).encode())
            atomic(project, updated)
            if project.read_bytes() != updated or any(inventory(plugins / k) != h for k, h in items.items()):
                raise ValueError("Installation verification failed")
        except BaseException:
            atomic(project, raw)
            for name in reversed(moved):
                (plugins / name).rename(staging / name)
            record.unlink(missing_ok=True)
            original.unlink(missing_ok=True)
            raise
    print("Verified. Rebuild the Editor target. To undo: pass the same descriptor with --undo --apply.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("project", type=Path)
    cli.add_argument("modules", nargs="*")
    cli.add_argument("--apply", action="store_true")
    cli.add_argument("--undo", action="store_true")
    args = cli.parse_intermixed_args()
    try:
        run(**vars(args))
    except (ValueError, OSError, KeyError) as err:
        cli.error(str(err))
