"""Validate project-owned Afterform extension manifests.

Manifests describe a project's providers; they never execute code, grant authority,
or contain paths, commands or credentials. Runtime providers register separately
through the optional AfterformExtensions UE plugin.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

_NAME = re.compile(r"[A-Za-z0-9_.:-]{1,64}\Z")
_CAPABILITIES = frozenset({"contact", "tissue", "guides", "fasteners", "materials", "water"})
_MAX_FILES = 32
_MAX_BYTES = 64 * 1024


class ExtensionContractError(ValueError):
    """A project extension manifest is outside the public contract."""


def _name(value: Any, label: str) -> str:
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        raise ExtensionContractError(f"invalid {label}: use 1-64 ASCII letters, digits, _ . : or -")
    return value


def _names(value: Any, label: str, minimum: int, maximum: int) -> list[str]:
    if not isinstance(value, list) or not minimum <= len(value) <= maximum:
        raise ExtensionContractError(f"invalid {label}: expected {minimum}-{maximum} names")
    result = [_name(item, label[:-1] if label.endswith("s") else label) for item in value]
    if len(set(result)) != len(result):
        raise ExtensionContractError(f"duplicate {label[:-1] if label.endswith('s') else label}")
    return result


def validate_manifest(manifest: Any) -> dict[str, Any]:
    """Validate and return one manifest without accepting unknown fields."""
    if not isinstance(manifest, dict) or set(manifest) != {"id", "version", "capabilities", "providers"}:
        raise ExtensionContractError("expected only id, version, capabilities and providers")
    ident = _name(manifest["id"], "id")
    version = manifest["version"]
    if type(version) is not int or not 1 <= version < 2**31:
        raise ExtensionContractError("invalid version: expected a positive int32")
    capabilities = _names(manifest["capabilities"], "capabilities", 1, len(_CAPABILITIES))
    unknown = set(capabilities) - _CAPABILITIES
    if unknown:
        raise ExtensionContractError("unknown capability: " + sorted(unknown)[0])
    providers = _names(manifest["providers"], "providers", 1, 64)
    return {"id": ident, "version": version, "capabilities": capabilities, "providers": providers}


def read_manifests(folder: Path) -> list[dict[str, Any]]:
    """Read a flat, symlink-free manifest directory in deterministic order."""
    folder = Path(folder)
    if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
        raise ExtensionContractError("extension directory must be a real directory")
    if not folder.exists():
        return []
    paths = sorted(folder.iterdir(), key=lambda p: p.name)
    if len(paths) > _MAX_FILES:
        raise ExtensionContractError(f"expected at most {_MAX_FILES} JSON manifests")
    manifests: list[dict[str, Any]] = []
    ids: set[str] = set()
    providers: set[str] = set()
    for path in paths:
        if path.is_symlink():
            raise ExtensionContractError("refusing extension symlink: " + path.name)
        if path.is_dir():
            raise ExtensionContractError("extension directory must be flat: " + path.name)
        if not path.is_file() or path.suffix != ".json":
            raise ExtensionContractError("expected JSON extension manifests only: " + path.name)
        raw = path.read_bytes()
        if len(raw) > _MAX_BYTES:
            raise ExtensionContractError("extension manifest exceeds 64 KiB: " + path.name)
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ExtensionContractError(f"invalid JSON in {path.name}: {exc}") from None
        item = validate_manifest(parsed)
        if item["id"] in ids:
            raise ExtensionContractError("duplicate extension id: " + item["id"])
        overlap = providers.intersection(item["providers"])
        if overlap:
            raise ExtensionContractError("duplicate provider: " + sorted(overlap)[0])
        ids.add(item["id"])
        providers.update(item["providers"])
        manifests.append(item)
    return sorted(manifests, key=lambda item: item["id"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="project .afterform/extensions directory")
    args = parser.parse_args()
    try:
        items = read_manifests(args.folder)
    except (OSError, ExtensionContractError) as exc:
        parser.error(str(exc))
    for item in items:
        print(json.dumps(item, sort_keys=True))
    print(f"PASS {len(items)} Afterform extension manifest(s)")


if __name__ == "__main__":
    main()
