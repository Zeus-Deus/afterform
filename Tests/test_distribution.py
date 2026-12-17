"""Check filenames for source import privacy and keep original render data intact."""

from pathlib import Path
import sys, subprocess

root = Path(sys.argv[1])
for base in ("Content", "SourceArt"):
    bad = []
    for p in (root / base).rglob("*"):
        if not p.is_file():
            continue
        d = p.read_bytes()
        if p.suffix == ".blend" and d[:4] == bytes.fromhex("28b52ffd"):
            d = subprocess.check_output(["zstd", "-qcd", str(p)])
        for k in ("/home/", "/Users/", "AppData\\Local\\Temp", "/.hermes/"):
            if k.encode() in d or k.encode("utf-16le") in d:
                bad.append(str(p.relative_to(root)))
                break
    print(base, len(bad), "private absolute paths", bad[:4])
    assert not bad
print("PASS: no user-directory references in exported artwork")
