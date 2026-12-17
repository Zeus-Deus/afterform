"""Write a conventional release file checksum list and verify all files relative to the list."""

from pathlib import Path
import hashlib, sys, subprocess

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path("Dist").resolve()
assert root.is_dir()
archives = {"Afterform-0.6.0-Linux.zip", "Afterform-0.6.0-UE59-source.zip", "AfterformDynamics-0.6.0.zip"}
films = {"Afterform-" + name + ".mp4" for name in ("Gameplay", "Comparison", "Hands", "Walkthrough", "Live")}
looks = {
    "Afterform-" + name + ".jpg"
    for name in (
        "Hand",
        "Controls",
        "Lighting",
        "Portraits",
        "Wardrobe",
        "Depth",
        "Repeat",
        "Relight",
        "Step",
        "Strands",
        "Eyes",
        "Photo",
        "Water",
    )
}
required = archives | films | looks | {"Afterform-Guide.html", "Afterform-Rebound.html", "Afterform-Live.csv"}
actual = {p.name for p in root.iterdir() if p.is_file() and p.name != "SHA256SUMS"}
assert actual == required, (required - actual, actual - required)
entries = []
for name in sorted(required):
    p = root / name
    assert p.is_file() and not p.is_symlink() and p.stat().st_size > 2048
    with p.open("rb") as f:
        entries.append(hashlib.file_digest(f, "sha256").hexdigest() + "  " + name + "\n")
(root / "SHA256SUMS").write_text("".join(entries))
subprocess.run(["sha256sum", "-c", "SHA256SUMS", "--strict", "--quiet"], cwd=root, check=True)
print("PASS: verified all", len(entries), "files in", root)
