"""Check filenames for source import privacy and keep original render data intact."""

import subprocess
import sys
from pathlib import Path

if not __debug__:
    raise SystemExit("Assertions must be enabled")

root = Path(sys.argv[1]).absolute()
assert root.is_dir() and root.resolve() == root, "Missing or redirected art stage"
for base in ("Content", "SourceArt"):
    folder = root / base
    assert folder.is_dir() and not folder.is_symlink(), f"Missing or redirected {base}"
    bad = []
    checked = 0
    for p in folder.rglob("*"):
        assert not p.is_symlink(), f"Redirected asset: {p.relative_to(root)}"
        if p.is_dir():
            continue
        assert p.is_file(), f"Irregular asset: {p.relative_to(root)}"
        d = p.read_bytes()
        checked += 1
        if p.suffix == ".blend" and d[:4] == bytes.fromhex("28b52ffd"):
            d = subprocess.check_output(["zstd", "-qcd", str(p)])
        for k in ("/home/", "/Users/", "AppData\\Local\\Temp", "/.hermes/"):
            if k.encode() in d or k.encode("utf-16le") in d:
                bad.append(str(p.relative_to(root)))
                break
    assert checked, f"Empty {base} folder"
    print(base, checked, "files checked;", len(bad), "private absolute paths", bad[:4])
    assert not bad
print("PASS: no user-directory references in exported artwork")
