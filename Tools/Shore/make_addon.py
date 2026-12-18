"""Package the local Blender panel and the same exporter used by the CLI."""

from pathlib import Path
import sys, zipfile, stat

SOURCES = {
    "__init__.py": "blender_addon.py",
    "export_garment.py": "export_garment.py",
    "pattern.py": "pattern.py",
}


def package(destination):
    folder = Path(__file__).resolve().parent
    destination = Path(destination)
    if destination.suffix.lower() != ".zip":
        raise ValueError("Specify a new .zip file")
    for name in SOURCES.values():
        if (folder / name).resolve() != folder / name or not (folder / name).is_file():
            raise ValueError("Missing source or symlink: " + name)
    with zipfile.ZipFile(destination, "x", zipfile.ZIP_DEFLATED) as z:
        for entry, name in SOURCES.items():
            info = zipfile.ZipInfo("afterform_garment/" + entry, (2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, (folder / name).read_bytes())
    with zipfile.ZipFile(destination) as z:
        assert z.testzip() is None
    return destination


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Specify an unused .zip filename")
    print(package(sys.argv[1]))
