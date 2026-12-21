"""Rehearse the pinned Afterform upgrade on a temporary source copy. Never install into an input."""

import argparse
import hashlib
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

KIT = "Afterform-0.9.0-Plugins.zip"
PIN = "7943778197899bc1542f981e54722833a68eb108ff0d40b6777cef0e051ca8bd"
STORE = Path("Saved/AfterformInstall")
RECEIPT = STORE / "manifest.json"
HANDOFF = Path(".afterform/extensions")
CACHES = {"Binaries", "Intermediate", "Saved", "DerivedDataCache"}


class Stop(Exception):
    """Only constant, project-independent messages may leave the tool."""


def require(ok, message):
    if not ok:
        raise Stop(message)


def regular(path):
    return path.is_file() and not path.is_symlink() and path.resolve() == path


def get_kit(archive, temporary):
    require(regular(archive) and archive.stat().st_size <= 1_000_000, "kit_required")
    data = archive.read_bytes()
    require(hashlib.sha256(data).hexdigest() == PIN, "unexpected_kit")
    # Only the reviewed archive is executable, never an installer found inside a game.
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        package.extractall(temporary)
    return temporary / "Afterform-Kit"


def distinct_keys(pairs):
    fields = dict(pairs)
    require(len(fields) == len(pairs), "invalid_manifest")
    return fields


def optional_stat(path):
    # Python 3.14 exists() also hides EACCES. Only a genuinely absent path is optional.
    try:
        return path.lstat()
    except FileNotFoundError:
        return None


def snapshot(project, kit_names):
    """A bounded tree of ordinary inputs. Paths are relative to the project, never from a manifest."""
    root = project.parent
    require(regular(project) and project.suffix == ".uproject", "project_required")
    for folder in (root / "Saved", root / ".afterform"):
        info = optional_stat(folder)
        require(info is None or stat.S_ISDIR(info.st_mode), "invalid_input")
    lock = root / STORE / "updating"
    require(optional_stat(lock) is None, "update_in_progress")
    files = {}
    remaining = 128 * 1024 * 1024

    def collect(path):
        nonlocal remaining
        info = path.lstat()
        require(not stat.S_ISLNK(info.st_mode), "redirected_input")
        if stat.S_ISREG(info.st_mode):
            require(len(files) < 16384 and info.st_size <= remaining, "input_too_large")
            content = path.read_bytes()
            require(len(content) == info.st_size, "input_changed")
            if path.parent == root / HANDOFF:
                require(path.suffix == ".json" and len(content) <= 65536, "invalid_manifest")
                try:
                    json.loads(content.decode("utf8"), object_pairs_hook=distinct_keys)
                except ValueError:
                    raise Stop("invalid_manifest") from None
            remaining -= len(content)
            files[path.relative_to(root)] = content
            return
        require(stat.S_ISDIR(info.st_mode), "invalid_input")
        require(path.parent != root / HANDOFF, "invalid_manifest")
        children = list(path.iterdir())
        plugin = any(p.suffix == ".uplugin" and p.is_file() for p in children)
        for p in children:
            if plugin and p.name in CACHES | {"Content"}:
                require(p.is_dir() and not p.is_symlink(), "redirected_input")
                # A project plugin may itself have an Afterform prefix. Only the exact
                # stock locations are special. Never trim files out of rollback history.
                stock_plugin = path.parent == root / "Plugins" and path.name in kit_names
                if p.name != "Content" or (path.is_relative_to(root / "Plugins") and not stock_plugin):
                    continue
            collect(p)

    collect(project)
    for area in ("Plugins", "Source", "Config", STORE, HANDOFF):
        path = root / area
        info = optional_stat(path)
        if info is not None:
            require(stat.S_ISDIR(info.st_mode), "invalid_input")
            collect(path)
    return files


def different(a, b):
    return {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)}


def run(tool, *args):
    result = subprocess.run(
        [sys.executable, "-IBS", tool, *args], cwd=tool.parent, timeout=45, capture_output=True, check=False
    )
    if result.returncode and tool.name == "extensions.py":
        raise Stop("invalid_manifest")
    if result.returncode and "--status" in args and result.stdout:
        reason = json.loads(result.stdout).get("reason", "")
        if reason == "Local plugin changes; merge by hand":
            raise Stop("local_stock_changes")
        if reason.startswith("Refusing downgrade "):
            raise Stop("downgrade_refused")
        if "rollback" in reason.lower():
            raise Stop("rollback_record_failed")
        if "symlink" in reason.lower():
            raise Stop("redirected_input")
    require(result.returncode == 0, "kit_check_failed")
    return result.stdout


def inspect(project, other, kit, work):
    inventory = json.loads((kit / "Plugins/Afterform-SHA256.json").read_bytes())
    kit_names = frozenset(inventory)
    before = snapshot(project, kit_names)
    require(RECEIPT in before, "missing_receipt")
    second = snapshot(other, kit_names) if other else None
    clone = work / "Isolated game" / project.name
    for name, data in before.items():
        dest = clone.parent / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as handle:
            handle.write(data)
    require(snapshot(clone, kit_names) == before, "incomplete_snapshot")
    install = kit / "Tools/Shore/install.py"
    run(kit / "Tools/Afterform/extensions.py", clone.parent / HANDOFF)

    def status():
        return json.loads(run(install, clone, "--status", "--json"))

    info = status()
    # A source snapshot omits generated files. The kit also checks redirects
    # in those folders and the exact shape of the reachable rollback chain.
    # Only the read-only status call is ever allowed to see the real project.
    require(json.loads(run(install, project, "--status", "--json")) == info, "status_mismatch")
    layers = info["plugins"]
    managed = {Path("Plugins") / n for n in layers}

    def stock(data):
        return {p: v for p, v in data.items() if Path(*p.parts[:2]) in managed}

    def game(data):
        return {p: v for p, v in data.items() if p.parts[0] != "Saved" and Path(*p.parts[:2]) not in managed}

    original = stock(before)
    target = {
        Path("Plugins") / n / p: (kit / "Plugins" / n / p).read_bytes() for n in layers for p in inventory[n]
    }
    report = {
        "installed": info["installed"],
        "kit": info["kit"],
        "layers": layers,
        "stock_files": len(original),
        "descriptor_changed": info["descriptor_changed"],
        "rollback": info["rollback"],
        "manifests": sum(p.parent == HANDOFF for p in before),
        "legacy_files": len(info["legacy_providers"]),
        "changed_stock_files": len(different(original, target)),
        "copy": None,
        "rehearsal": None,
    }
    code = 0
    if info["legacy_providers"]:
        report.update(result="migration_required", next="review_provider")
        code = 3
    elif info["status"] == "current":
        require(original == target, "stock_mismatch")
        report.update(result="current", next="verify_runtime")
    else:
        require(info["status"] == "update_available", "unexpected_status")
        run(install, clone, "--update")
        require(snapshot(clone, kit_names) == before, "preview_changed_files")
        run(install, clone, "--update", "--apply")
        updated = status()
        after = snapshot(clone, kit_names)
        require(
            updated["status"] == "current"
            and updated["installed"] == info["kit"]
            and updated["rollback"] == info["installed"]
            and stock(after) == target
            and game(after) == game(before),
            "update_mismatch",
        )
        run(install, clone, "--rollback")
        require(snapshot(clone, kit_names) == after, "preview_changed_files")
        run(install, clone, "--rollback", "--apply")
        final = snapshot(clone, kit_names)
        require(
            status() == info
            and all(final.get(k) == v for k, v in before.items())
            and game(final) == game(before)
            and stock(final) == original,
            "rollback_mismatch",
        )
        report.update(
            result="rehearsed",
            next="review_at_checkpoint",
            rehearsal={
                "updated": updated["installed"],
                "restored": info["installed"],
                "game_preserved": True,
                "receipt_restored": True,
                "modules_restored": True,
            },
        )
    if second is not None:
        other_stock = stock(second)
        match = (
            "matches_install"
            if other_stock == original
            else "matches_kit"
            if other_stock == target
            else "different"
        )
        changes = different(game(before), game(second))
        areas = {"Config": "config", "Source": "source", ".afterform": "extensions", "Plugins": "plugins"}
        report["copy"] = {
            "stock": match,
            "game_differences": len(changes),
            "has_receipt": RECEIPT in second,
            "stock_differences": len(different(original, other_stock)),
            "candidate_differences": len(different(target, other_stock)),
            "areas": Counter(areas.get(k.parts[0], "project") for k in changes),
        }
        if not code and (changes or match != "matches_install"):
            report["next"] = "preserve_copy_edits" if changes else "review_copy_stock"
            code = 4
    require(
        before == snapshot(project, kit_names) and (not other or second == snapshot(other, kit_names)),
        "input_changed",
    )
    return code, report


def resolve(value):
    # Keep '..' until we can check its actual parent. In particular a link/..
    # may select another project even if the apparent file name is identical.
    path = Path(value)
    normalized = Path(os.path.abspath(path))
    if ".." in path.parts:
        require(not any(p.is_symlink() for p in path.parents), "redirected_input")
        require(path.resolve(strict=True) == normalized, "redirected_input")
    return normalized


def check(args):
    require(args.scratch, "set_scratch")
    scratch = resolve(args.scratch)
    project = resolve(args.project)
    other = resolve(args.copy) if args.copy else None
    archive = resolve(args.kit)
    require(scratch.is_dir() and scratch.resolve() == scratch, "invalid_scratch")
    for p in (project, other):
        if p:
            require(regular(p) and p.suffix == ".uproject", "project_required")
            require(not scratch.is_relative_to(p.parent), "scratch_inside_project")
    if other:
        require(
            not project.is_relative_to(other.parent) and not other.is_relative_to(project.parent),
            "independent_copy_required",
        )
    with tempfile.TemporaryDirectory(dir=scratch, prefix="Afterform rehearsal ") as td:
        work = Path(td)
        return inspect(project, other, get_kit(archive, work), work)


ACTIONS = {
    "review_at_checkpoint": "Review the update at a safe checkpoint; back up the project and receipt first.",
    "verify_runtime": "Sources match this kit. Verify the actual running build separately.",
    "review_provider": "Migrate the project-owned provider before considering this update.",
    "preserve_copy_edits": "Preserve or merge the build copy's edits before refreshing it.",
    "review_copy_stock": "Review the build copy separately; its managed sources differ.",
}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse's diagnostic can include private paths. Never forward it.
        raise Stop("invalid_arguments")


def main():
    parser = Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("project", type=Path, help="managed .uproject")
    parser.add_argument("--copy", type=Path, help="optional working copy's .uproject")
    parser.add_argument("--kit", type=Path, default=Path(__file__).resolve().with_name(KIT))
    parser.add_argument("--scratch", default=os.environ.get("TMPDIR"), help="outside both projects")
    parser.add_argument("--json", action="store_true", help="path-free, machine-readable result")
    # Parsing can fail before argparse reaches the output flag.
    as_json = "--json" in sys.argv[1:]
    try:
        args = parser.parse_args()
        as_json = args.json
        code, result = check(args)
    except (
        Stop,
        OSError,
        subprocess.SubprocessError,
        ValueError,
        RecursionError,
        zipfile.BadZipFile,
    ) as exc:
        code, result = (
            2,
            {"result": "blocked", "reason": str(exc) if isinstance(exc, Stop) else "input_or_tool_error"},
        )
    if as_json:
        print(
            json.dumps(
                dict(schema=1, runtime="not_checked", writes_to_inputs=False, **result), sort_keys=True
            )
        )
    elif result.get("reason") == "invalid_arguments":
        print("Blocked: missing or unrecognized arguments. See --help.", file=sys.stderr)
    elif code == 2:
        print("Blocked:", result["reason"], "· No input changed. See README.md.")
    else:
        print(
            f"Installed {result['installed']} · preview kit {result['kit']} · {result['stock_files']} stock files"
        )
        print(", ".join(result["layers"]))
        if result["rehearsal"]:
            print("Temporary update and rollback passed. Game files and receipt restored byte for byte.")
        if copy := result["copy"]:
            print(
                "Build copy:",
                copy["stock"],
                "· game differences:",
                copy["game_differences"],
                "· receipt:",
                "present" if copy["has_receipt"] else "absent",
            )
            if copy["areas"]:
                print("Review:", ", ".join(f"{area} ({n})" for area, n in sorted(copy["areas"].items())))
            if not copy["has_receipt"]:
                print(
                    "Do not run an update inside this copy. Refresh it from the managed project after merging."
                )
        print(ACTIONS[result["next"]])
        print("No live changes. Native updates need a rebuild and restart. Running code was not checked.")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
