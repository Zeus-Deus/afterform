"""Install just the chosen Afterform UE 5.9 plugins. Preview first; --apply changes a closed project."""

from __future__ import annotations
import argparse, hashlib, json, os, re, shutil, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLUGINS = {
    s.lower(): "Afterform" + s
    for s in ("Core", "Dynamics", "Hair", "Cloth", "Interaction", "Environment", "Extensions", "Motion", "Face")
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def walk_error(error):
    raise error


def inventory(folder, source=False):
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError(f"Missing or redirected plugin: {folder}")
    result = {}
    for base, directories, files in os.walk(folder, onerror=walk_error):
        for entry in directories + files:
            path = Path(base) / entry
            if path.is_symlink():
                raise ValueError(f"Refusing plugin symlink: {path}")
            if path.is_dir():
                continue
            if not path.is_file():
                raise ValueError(f"Not a regular file: {path}")
            rel = path.relative_to(folder)
            if rel.parts[0] in ("Binaries", "Intermediate", "Saved", "DerivedDataCache"):
                continue
            if (source and rel.parts[0] != "Source"
                    and rel.as_posix() not in ("README.md", "LICENSE", folder.name + ".uplugin")):
                continue
            result[rel.as_posix()] = digest(path.read_bytes())
    return dict(sorted(result.items()))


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


def parse(raw):
    def unique(pairs):
        data = dict(pairs)
        if len(data) != len(pairs):
            raise ValueError("Duplicate JSON key")
        return data

    data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    return data


def references(config):
    refs = config.setdefault("Plugins", [])
    if not isinstance(refs, list) or any(not isinstance(p, dict) or not isinstance(p.get("Name"), str) for p in refs):
        raise ValueError("Malformed project plugin reference")
    return refs


def enabled_reference(refs, name, allow_missing=False):
    matches = [p for p in refs if p["Name"].lower() == name.lower()]
    if not matches and allow_missing:
        return False
    if len(matches) != 1 or matches[0].get("Enabled") is not True:
        raise ValueError("Expected exactly one enabled project reference for " + name)
    return True


def formatted(config):
    return (json.dumps(config, indent=2, ensure_ascii=False) + "\n").encode()


def receipt(data, project, original):
    previous = parse(data)
    items = previous.get("plugins")
    if "rollback" in previous:
        link = previous["rollback"]
        if (not isinstance(link, dict) or set(link) != {"directory", "sha256"}
                or not isinstance(link["directory"], str) or not re.fullmatch(r"update-[a-z0-9_]+", link["directory"])
                or not isinstance(link["sha256"], str) or not re.fullmatch(r"[a-f0-9]{64}", link["sha256"])):
            raise ValueError("Invalid rollback reference")
    if (set(previous) - {"rollback"} != {"file", "original", "applied", "plugins"} or previous["file"] != project.name
            or not isinstance(items, dict) or not items or not set(items) <= set(PLUGINS.values())
            or original.is_symlink() or not original.is_file()):
        raise ValueError("Invalid installation record or original backup")
    for name, files in items.items():
        if (not isinstance(files, dict) or name + ".uplugin" not in files
                or any(not rel.startswith("Source/") and rel not in ("README.md", "LICENSE", name + ".uplugin")
                       for rel in files)):
            raise ValueError("Invalid managed file list: " + name)
    raw = original.read_bytes()
    config = parse(raw)
    refs = references(config)
    # Reconstruct the installer's write, not the project's current (possibly edited) descriptor.
    existing = {p["Name"].lower() for p in refs}
    for name in sorted(items):
        if name.lower() not in existing:
            refs.append({"Name": name, "Enabled": True})
    if digest(raw) != previous["original"] or digest(formatted(config)) != previous["applied"]:
        raise ValueError("Installation record does not match the original backup")
    return previous


def version_number(version):
    if not isinstance(version, str) or not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", version):
        raise ValueError(f"Invalid Afterform VersionName: {version!r}")
    return tuple(map(int, version.split(".")))


def requires_core(names):
    return bool(set(names) - {"AfterformCore", "AfterformDynamics", "AfterformExtensions"})


def release(folder, names, source=False):
    if folder.is_symlink():
        raise ValueError(f"Refusing symlink: {folder}")
    expected_files = None
    if source:
        index = folder / "Afterform-SHA256.json"
        if index.is_symlink() or (index.exists() and not index.is_file()):
            raise ValueError("Invalid kit inventory: " + str(index))
        if index.is_file():
            # A distributed kit must be complete, even when installing only one layer.
            expected_files = parse(index.read_bytes())
            names = PLUGINS.values()
        else:
            # Both source checkouts and source archives include the UE project; kits never do.
            project = folder.parent / "Afterform.uproject"
            if project.is_symlink() or not project.is_file():
                raise ValueError(f"Missing kit inventory: {index}; extract a fresh, complete kit")
    files = {}
    versions = set()
    for name in names:
        plugin = folder / name
        files[name] = inventory(plugin, source)
        desc = parse((plugin / (name + ".uplugin")).read_bytes())
        modules = desc.get("Modules")
        deps = references(desc)
        expected = {"AfterformCore"} if requires_core([name]) else set()
        if name == "AfterformCloth":
            expected.add("ProceduralMeshComponent")
        if (desc.get("FileVersion") != 3 or type(desc.get("Version")) is not int or desc["Version"] < 1
                or desc.get("EnabledByDefault", False) is not False
                or not isinstance(modules, list) or len(modules) != 1 or not isinstance(modules[0], dict)
                or modules[0].get("Name") != name or modules[0].get("Type") != "Runtime"
                or len(deps) != len(expected) or {p["Name"] for p in deps if p.get("Enabled") is True} != expected
                or f"Source/{name}/{name}.Build.cs" not in files[name]
                or f"Source/{name}/Private/{name}.cpp" not in files[name]
                or any(h == digest(b"") for path, h in files[name].items() if path.startswith("Source/"))
                or not any(k.startswith(f"Source/{name}/Public/") and k.endswith(".h") for k in files[name])):
            raise ValueError(f"Malformed or incomplete plugin: {name}")
        version = desc.get("VersionName")
        version_number(version)
        versions.add(version)
    if expected_files is not None and files != expected_files:
        raise ValueError("Kit inventory mismatch; extract a fresh, complete kit")
    if len(versions) != 1:
        raise ValueError("Mixed Afterform versions in " + str(folder))
    return files, versions.pop()


def inspect_install(record, project, raw):
    if not record.is_file():
        raise ValueError("Unmanaged project: restore the installation record and backup or merge by hand. See Docs/Updates.md")
    data = record.read_bytes()
    previous = receipt(data, project, record.parent / "original.uproject.bak")
    names = sorted(previous["plugins"])
    if requires_core(names) and "AfterformCore" not in names:
        raise ValueError("AfterformCore is an unmanaged dependency; merge by hand")
    refs = references(parse(raw))
    for name in names:
        enabled_reference(refs, name)
    files, installed = release(project.parent / "Plugins", names)
    if files != previous["plugins"]:
        raise ValueError("Local plugin changes; merge by hand")
    # Revalidate the reachable history at each inspection, including just before the swap.
    saved = rollback_source(record.parent, project, previous, installed) if "rollback" in previous else None
    return data, previous, installed, saved


def rollback_entry(store, project, previous, installed):
    link = previous["rollback"]
    folder = store / link["directory"]
    backup = folder / "manifest.json"
    if folder.is_symlink() or backup.is_symlink() or not backup.is_file():
        raise ValueError("Missing or redirected rollback backup")
    if {p.name for p in folder.iterdir()} != set(previous["plugins"]) | {"manifest.json"}:
        raise ValueError("Unexpected rollback backup contents")
    data = backup.read_bytes()
    if digest(data) != link["sha256"]:
        raise ValueError("Rollback record verification failed")
    saved = receipt(data, project, store / "original.uproject.bak")
    files, version = release(folder, previous["plugins"])
    if files != saved["plugins"] or version_number(version) >= version_number(installed):
        raise ValueError("Invalid rollback files or version")
    return folder, data, saved, version


def rollback_source(store, project, previous, installed):
    # Bound traversal to the backups present at the start, each at most once.
    remaining = {p.name for p in store.glob("update-*")}
    target = None
    while "rollback" in previous:
        name = previous["rollback"]["directory"]
        if name not in remaining:
            raise ValueError("Missing or repeated rollback backup: " + name)
        remaining.remove(name)
        folder, data, previous, installed = rollback_entry(store, project, previous, installed)
        if target is None:
            target = folder, data, previous["plugins"], installed
    return target


def stage(source, staging, items):
    for name, files in items.items():
        for rel in files:
            target = staging / name / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name / rel, target)


def verify_files(folder, items):
    for name, files in items.items():
        if inventory(folder / name) != files:
            raise ValueError(f"File verification failed: {folder / name}")


def replace_plugins(project, raw, record, data, previous, source, target, restore):
    plugins = project.parent / "Plugins"
    store = record.parent
    with tempfile.TemporaryDirectory(dir=store) as tmp:
        staging = Path(tmp)
        stage(source, staging, target)
        verify_files(staging, target)
        if project.read_bytes() != raw or inspect_install(record, project, raw)[0] != data:
            raise ValueError("Project or installation changed during staging")
        backup = Path(tempfile.mkdtemp(dir=store, prefix="update-"))
        atomic(backup / "manifest.json", data)
        if restore is None:
            link = {"directory": backup.name, "sha256": digest(data)}
            restore = json.dumps(dict(previous, plugins=target, rollback=link), indent=2).encode()
        moved = []
        committing = False
        try:
            for name in target:
                (plugins / name).rename(backup / name)
                moved.append(name)
                (staging / name).rename(plugins / name)
            verify_files(backup, previous["plugins"])
            verify_files(plugins, target)
            if (backup / "manifest.json").read_bytes() != data or record.read_bytes() != data:
                raise ValueError("Plugin swap verification failed")
            committing = True
            atomic(record, restore)
            if project.read_bytes() != raw or inspect_install(record, project, raw)[0] != restore:
                raise ValueError("Final installation verification failed")
        except BaseException:
            # Keep all old directories outside the temporary staging tree, even if recovery itself fails.
            for name in reversed(moved):
                live = plugins / name
                if live.exists() or live.is_symlink():
                    live.rename(backup / ("failed-" + name))
                (backup / name).rename(live)
            if committing and not record.is_symlink() and (not record.exists() or record.read_bytes() != data):
                atomic(record, data)
            raise
    print("Verified. Previous files:", backup, "\nRebuild the Editor target; do not hot-reload.")


def legacy_providers(base):
    callback = re.compile(rb"\bbool\s+(?:\w+::)*AdvanceAfterformExtension_Implementation\s*\(")
    found = []
    for root in (base / "Source", base / "Plugins"):
        if root.is_symlink() or not root.is_dir():
            continue
        for folder, dirs, files in os.walk(root, onerror=walk_error):
            # These names are special at a plugin root, not in C++ source or plugin categories.
            if root == base / "Plugins" and any(f.lower().endswith(".uplugin") for f in files):
                dirs[:] = [d for d in dirs if d not in ("Binaries", "Intermediate", "Saved", "Content", "DerivedDataCache")]
            if Path(folder) == base / "Plugins":
                dirs[:] = [d for d in dirs if d not in PLUGINS.values()]
            for name in files:
                path = Path(folder) / name
                if path.suffix.lower() not in (".h", ".hpp", ".cpp", ".inl", ".cc") or path.is_symlink():
                    continue
                if path.is_file() and callback.search(path.read_bytes()):
                    found.append(path.relative_to(base).as_posix())
    return sorted(found)


def maintain(project, raw, record, apply, status, structured, rollback, ack_legacy_provider):
    data, previous, installed, saved = inspect_install(record, project, raw)
    names = sorted(previous["plugins"])
    changed = digest(raw) != previous["applied"]
    saved_version = saved[3] if saved else None
    if rollback:
        if not saved:
            raise ValueError("No previous update to roll back")
        source, restore, target, version = saved
        state = "rollback"
    else:
        source = ROOT / "Plugins"
        kit, version = release(source, PLUGINS.values(), True)
        target = {name: kit[name] for name in names}
        restore = None
        if version_number(version) < version_number(installed):
            raise ValueError(f"Refusing downgrade {installed} -> {version}; use --rollback for a verified backup")
        if installed == version and target != previous["plugins"]:
            raise ValueError("Same version but different sources; use a clean, newer kit")
        state = "current" if installed == version else "update_available"
    legacy = legacy_providers(project.parent) if "AfterformExtensions" in names and not rollback else []
    if legacy and state == "update_available":
        state = "migration_required"
    if structured:
        print(json.dumps(dict(status=state, installed=installed, kit=version, plugins=names,
                              descriptor_changed=changed, rollback=saved_version, legacy_providers=legacy)))
        return
    print(state, installed, "->", version, ", ".join(names))
    if changed:
        print("Project descriptor changed since install; preserving it byte for byte. --undo is blocked.")
    if saved_version and not rollback:
        print("Rollback available:", saved_version)
    if legacy:
        if state == "current":
            print("Managed plugins match the kit; provider migration still required.")
        print("Legacy provider:", ", ".join(legacy))
        print("Migrate to bool CanAdvanceAfterformExtension (const) and void AdvanceAfterformExtension. See Docs/Updates.md.")
        if state == "migration_required" and not ack_legacy_provider:
            warning = "Migrate first, or explicitly accept the build break with --ack-legacy-provider"
            if apply:
                raise ValueError(warning)
            print("Read only.", warning)
            return
    if status or state == "current":
        return
    if not apply:
        print("Preview only. Close the editor, then repeat with --apply.")
        return
    lock = record.parent / "updating"
    lock.mkdir()
    try:
        replace_plugins(project, raw, record, data, previous, source, target, restore)
    finally:
        lock.rmdir()


def run(project, modules, apply, undo, status=False, structured=False, update=False, rollback=False,
        ack_legacy_provider=False):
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
    lock = store / "updating"
    if lock.is_symlink() or lock.exists():
        raise ValueError("Another update is running or was interrupted. Inspect Saved/AfterformInstall before proceeding.")
    raw = project.read_bytes()
    config = parse(raw)
    if not isinstance(config.get("EngineAssociation", ""), str):
        raise ValueError("Invalid Unreal project")
    association = config.get("EngineAssociation", "")
    if (
        association
        and association[0].isdigit()
        and not (association == "5.9" or association.startswith("5.9."))
    ):
        raise ValueError("This kit targets Unreal 5.9")
    if ack_legacy_provider and not update:
        raise ValueError("--ack-legacy-provider requires --update")
    if structured and not status:
        raise ValueError("--json requires --status")
    if status or update or rollback:
        if modules or (status and apply):
            raise ValueError("No module names allowed; --status is read-only")
        return maintain(project, raw, record, apply, status, structured, rollback, ack_legacy_provider)
    if undo:
        if modules or not record.is_file():
            raise ValueError("Undo needs a previous local installation and no module names")
        original = store / "original.uproject.bak"
        previous = receipt(record.read_bytes(), project, original)
        if digest(raw) != previous["applied"]:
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
    if requires_core(chosen):
        chosen.add("AfterformCore")
    kit, _ = release(ROOT / "Plugins", sorted(chosen), True)
    items = {}
    refs = references(config)
    for name in sorted(chosen):
        dst = plugins / name
        files = kit[name]
        entry = enabled_reference(refs, name, allow_missing=True)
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
    updated = formatted(config)
    manifest = {"file": project.name, "original": digest(raw), "applied": digest(updated), "plugins": items}
    store.mkdir(parents=True, exist_ok=True)
    plugins.mkdir(exist_ok=True)
    original = store / "original.uproject.bak"
    if original.exists() or original.is_symlink():
        raise ValueError("Previous backup exists; inspect Saved/AfterformInstall")
    moved = []
    with tempfile.TemporaryDirectory(dir=store) as tmp:
        staging = Path(tmp)
        stage(ROOT / "Plugins", staging, items)
        verify_files(staging, items)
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
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("project", type=Path)
    cli.add_argument("modules", nargs="*")
    cli.add_argument("--apply", action="store_true")
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument("--undo", action="store_true")
    modes.add_argument("--status", action="store_true", help="inspect a managed installation, read only")
    modes.add_argument("--update", action="store_true", help="update only the recorded layers from this kit")
    modes.add_argument("--rollback", action="store_true", help="restore the previous managed plugin versions")
    cli.add_argument("--json", dest="structured", action="store_true", help="machine-readable --status")
    cli.add_argument("--ack-legacy-provider", action="store_true", help="accept a pending provider migration for --update")
    args = cli.parse_intermixed_args()
    try:
        run(**vars(args))
    except (ValueError, OSError, KeyError) as err:
        if args.status and args.structured:
            print(json.dumps({"status": "blocked", "reason": str(err)}))
            raise SystemExit(2)
        cli.error(str(err))
