"""Bind the unchanged Web kit to the standalone test. Write into a new directory."""

import argparse
import hashlib
import html
import re
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("web", type=Path, help="Extracted Afterform-Web folder")
parser.add_argument("out", type=Path, help="New output directory")
a = parser.parse_args()
root = Path(__file__).resolve().parent


def load(p):
    if p.is_symlink() or not p.is_file():
        parser.error("Missing or redirected input: " + p.name)
    return p.read_bytes()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


# Integrity only. Obtain the Web kit from a trusted source before using it.
manifest = load(a.web / "SHA256SUMS").decode("ascii").splitlines()


def from_kit(name):
    raw = load(a.web / name)
    entries = [line for line in manifest if line.endswith("  " + name)]
    if entries != [digest(raw) + "  " + name]:
        parser.error("Unexpected Web kit input: " + name)
    return raw.decode("utf-8")


water = from_kit("AfterformWater.mjs")
notices = from_kit("WaterRuntime.txt")
policy = load(root / "WaterBudget.mjs").decode("utf-8")
view = load(root / "View.mjs").decode("utf-8")
worker = load(root / "Trial.mjs").decode("utf-8")
if "export const apiVersion=1;" not in water or "export async function createShoal(" not in water:
    parser.error("Expected Web water API 1")
if any(re.search(r"</script", src, re.I) for src in (water, policy, view, worker)):
    parser.error("Unexpected closing tag in JavaScript")
page = load(root / "WaterBudget.html.in").decode("utf-8")
values = {
    "WATER": water,
    "NOTICES": html.escape(notices, quote=False),
    "POLICY": policy,
    "VIEW": view,
    "WORKER": worker,
    "HASH": digest(water.encode()),
}
markers = re.findall(r"@@([A-Z]+)@@", page)
if sorted(markers) != sorted(values):
    parser.error("Incomplete or ambiguous template")
page = re.sub(r"@@([A-Z]+)@@", lambda m: values[m.group(1)], page)
a.out.mkdir(mode=0o700)
f = a.out / "WaterBudget.html"
with f.open("xb") as handle:
    handle.write(page.encode())
print(f.name, digest(page.encode()), len(page.encode()))
