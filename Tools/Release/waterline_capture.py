"""Capture or recheck Waterline from an extracted Linux build. Never capture into the installation.

Use --plan to inspect the shot list. For actual captures, supply --player and --out.
Requires Python 3.11+, Vulkan, and the original Tools/ship_take.sh. No window and no network needed.
"""

from pathlib import Path
import argparse, csv, hashlib, json, math, os, subprocess as sp

ROOT = Path(__file__).resolve().parents[2]


def plan():
    shots = []

    def shot(name, mode, frames, *params, rate=24, warm=42, width=1440, height=900, hud=False, lumen=False):
        flags = ["-AFShore=" + str(mode), "-AFLumen" if lumen else "-AFHDR"]
        if not hud:
            flags.append("-AFClean")
        shots.append(
            dict(
                name=name,
                mode=mode,
                frames=frames,
                params=flags + list(params),
                rate=rate,
                warm=warm,
                width=width,
                height=height,
            )
        )

    shot("Controls", 1, 8, "-AFClosure=1", hud=True, warm=43)
    for tag, opts in [("Knit", []), ("Opaque", ["-AFOpaque"]), ("Repeat", []), ("WetShell", ["-AFShell"])]:
        shot(tag, 1, 14, "-AFLens=4", "-AFWet", *opts, width=1344, height=896, warm=44)
    for tag, opts in [("Pressure", []), ("Direct", ["-AFOneWay"])]:
        shot(tag, 3, 106, "-AFPerform", *opts, width=1408, height=880)
    for tag, opts in [("Drawcord", []), ("Cape", ["-AFCape"])]:
        shot(tag, 1, 140, "-AFClosure=1", "-AFPerform", "-AFCheckCord", "-AFLens=4", *opts, warm=46)
    for tag, mode in [("Slider", 0), ("Rupture", 2), ("CapeZip", 0), ("CapeRip", 2)]:
        options = ["-AFCape"] if tag.startswith("Cape") else ["-AFLens=4"]
        shot(tag, 1, 194, "-AFClosure=" + str(mode), "-AFPerform", *options, warm=46)
    for tag, opts in [("Hair", []), ("Rigid", ["-AFNoGuides"]), ("WetHair", ["-AFWet"])]:
        shot(tag, 2, 128, *opts)
    for tag, opts in [("Cotton", []), ("Shell", ["-AFShell"]), ("Theo", ["-AFShell", "-AFTheo"])]:
        shot(tag, 0, 186, "-AFQuality=2", *opts, width=1280, height=720, rate=15, warm=43)
    for tag, opts in [("Pool", []), ("PoolRef", ["-AFReference"])]:
        shot(tag, 0, 372, *opts, width=1920, height=1080, rate=30, warm=76, lumen=True)
    return shots


def digest(f):
    with f.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def identity(player):
    names = ["Play.sh", "Afterform.sh", "Afterform/Binaries/Linux/Afterform-Linux-Shipping"]
    packs = player / "Afterform/Content/Paks"
    expected = {
        "Afterform-Linux.pak",
        "Afterform-Linux.utoc",
        "Afterform-Linux.ucas",
        "global.ucas",
        "global.utoc",
    }
    if not expected.issubset({p.name for p in packs.glob("*")}):
        raise ValueError("Missing cooked data")
    names.extend(str(p.relative_to(player)) for p in sorted(packs.iterdir()))
    for name in names:
        f = player / name
        if f.is_symlink() or f.resolve() != f or not f.is_file():
            raise ValueError("Missing or redirected runtime file: " + name)
    return {name: digest(player / name) for name in names}


def begin(out, recipe, resume):
    meta = out / "Waterline.json"
    if meta.exists():
        if not resume or json.loads(meta.read_bytes()) != recipe:
            raise ValueError("Use a new folder, or --resume with the same build and capture plan")
    else:
        if resume or out.exists() and any(out.iterdir()):
            raise ValueError("Choose an empty capture folder")
        out.mkdir(exist_ok=True, parents=True)
        with meta.open("x") as f:
            json.dump(recipe, f, indent=2)
            f.write("\n")


def check(folder, shot, existing):
    cert = folder / "checked.json"
    if existing and not cert.is_file():
        raise ValueError("No verified record: " + str(folder))
    stats = folder / "report.json"
    trace = folder / "layers.csv"
    report = json.loads(stats.read_bytes())
    if not report.get("shore") or report["shore_mode"] != shot["mode"] or not report["bindings_ok"]:
        raise ValueError("Wrong mode or failed binding: " + str(folder))
    for key in ("frames", "width", "height"):
        if report[key] != shot[key]:
            raise ValueError((folder, key, report[key], shot[key]))
    if (
        report["reference"] != ("-AFReference" in shot["params"])
        or report["shell"] != ("-AFShell" in shot["params"])
        or report["artist_pattern"] != ("-AFCape" in shot["params"])
    ):
        raise ValueError("Wrong variant: " + str(folder))
    if report["athletes"] != (2 if "-AFTheo" in shot["params"] else 1):
        raise ValueError("Wrong wearer")
    with trace.open() as handle:
        rows = list(csv.DictReader(handle))
    n = shot["frames"]
    if len(rows) != n or len(list(folder.glob("frame*.png"))) != n:
        raise ValueError("Missing images or telemetry")
    hashes = {stats.name: digest(stats), trace.name: digest(trace)}
    for i, r in enumerate(rows):
        if (
            not all(math.isfinite(float(v)) for v in r.values())
            or int(r["frame"]) != i
            or abs(float(r["time_s"]) - (i + 1) / shot["rate"]) > 0.002
        ):
            raise ValueError(("Invalid sample", i, folder))
        f = folder / f"frame{i:05}.png"
        if f.stat().st_size < 16384:
            raise ValueError("Suspect frame: " + str(f))
        with f.open("rb") as im:
            header = im.read(24)
        if (
            header[:8] != b"\x89PNG\r\n\x1a\n"
            or int.from_bytes(header[16:20], "big") != shot["width"]
            or int.from_bytes(header[20:24], "big") != shot["height"]
        ):
            raise ValueError("Wrong image size: " + str(f))
        hashes[f.name] = digest(f)
    if existing:
        if hashes != json.loads(cert.read_bytes()):
            raise ValueError("Take changed: " + str(folder))
    else:
        with cert.open("x") as f:
            json.dump(hashes, f, indent=2)
            f.write("\n")
    return digest(cert)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--player", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    shots = plan()
    print(len(shots), "takes;", sum(s["frames"] for s in shots), "frames", flush=True)
    if args.plan:
        for s in shots:
            print(s["name"], s["frames"], s["rate"], " ".join(s["params"]))
        return
    if not args.player or not args.out:
        ap.error("Specify --player /path/to/Afterform-Linux and --out /fresh/path")
    player = args.player.resolve()
    out = args.out.resolve()
    if out.is_relative_to(player) or player.is_relative_to(out):
        ap.error("Use a separate capture folder")
    recipe = {"runtime": identity(player), "shots": shots}
    begin(out, recipe, args.resume or args.verify)
    takes = out / "Saved/Takes"
    verified = {}
    for j, s in enumerate(shots, 1):
        name = s["name"]
        folder = takes / name
        existing = folder.exists()
        print(j, "/", len(shots), name, "verify" if existing else "render", flush=True)
        if existing and not (args.resume or args.verify):
            raise ValueError("Stale folder: " + str(folder))
        if not existing:
            if args.verify:
                raise ValueError("Missing shot: " + name)
            env = {
                k: v
                for k, v in os.environ.items()
                if k not in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "PYTHONPATH")
            }
            env.update(
                BUILD_ROOT=str(player),
                OUTPUT_ROOT=str(out),
                **{k.upper(): str(s[k]) for k in ("rate", "warm", "width", "height")},
            )
            with (out / (name + ".log")).open("xb") as log:
                sp.run(
                    ["bash", "Tools/ship_take.sh", name, str(s["frames"]), *s["params"]],
                    env=env,
                    cwd=ROOT,
                    stdout=log,
                    stderr=sp.STDOUT,
                    check=True,
                    timeout=900,
                )
        verified[name] = check(folder, s, existing)
    if identity(player) != recipe["runtime"]:
        raise ValueError("Runtime changed during capture")
    final = out / "Checks.json"
    if final.exists():
        if json.loads(final.read_bytes()) != verified:
            raise ValueError("Checks changed")
    elif args.verify:
        raise ValueError("Missing final checks")
    else:
        final.write_text(json.dumps(verified, indent=2) + "\n")
    print("PASS all unmodified captures and runtime match")


if __name__ == "__main__":
    main()
