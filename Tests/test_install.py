"""Match a pristine extracted distribution byte for byte, including installed execute bits.
Run before and after the private desktop tests. No current-display or real profile access.
"""

from pathlib import Path
import hashlib, stat, sys, zipfile

source = Path(sys.argv[1]).resolve()
install = Path(sys.argv[2]).resolve()
assert install.is_dir() and source.is_file() and not install.is_relative_to(source)
with zipfile.ZipFile(source) as z:
    entries = [p for p in z.infolist() if not p.is_dir()]
    actual = {p.relative_to(install).as_posix() for p in install.rglob("*") if p.is_file()}
    expected = {f.filename.split("/", 1)[1] for f in entries}
    assert len(entries) == len(expected) and actual == expected, (
        "Installation contents differ from the archive",
        sorted(expected - actual),
        sorted(actual - expected),
    )
    n = 0
    for p in entries:
        name = Path(p.filename)
        assert name.parts[0] == install.name and ".." not in name.parts
        f = install.joinpath(*name.parts[1:])
        assert (
            not f.is_symlink() and f.resolve().is_relative_to(install) and f.stat().st_size == p.file_size
        ), f
        assert bool(f.stat().st_mode & stat.S_IXUSR) == bool((p.external_attr >> 16) & stat.S_IXUSR), (
            p.filename
        )
        with z.open(p) as a, f.open("rb") as b:
            assert hashlib.file_digest(a, "sha256").digest() == hashlib.file_digest(b, "sha256").digest(), (
                p.filename
            )
        n += p.file_size
    print(
        "PASS: extracted",
        install.name,
        len(entries),
        "files,",
        n,
        "bytes, contents and execute bits unchanged",
    )
