"""Make compact authoring test fixtures. No original BVH files or undressed textures.
Use --build only from a completed artist workspace. By default verify, unpack to a private
test workspace and run read-only checks against shipped content without modifying it.
"""

from pathlib import Path
import hashlib, io, os, json, shutil, subprocess, sys, zipfile, tempfile
from PIL import Image
import numpy as np

R = Path(__file__).resolve().parents[1]
Z = R / "Tests/Fixtures/geometry.zip"
cache = R / "Saved/Lab/Cache"


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def fixtures():
    Z.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(Z, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=7) as z:
        truth = {}
        for n in ("Mira", "Theo"):
            for k in ("bind", "pose"):
                p = cache / f"{n}_{k}.json"
                obj = json.loads(p.read_bytes())
                z.writestr(p.name, json.dumps(obj, separators=(",", ":")))
            for label, fields in [
                ("contact", ("position", "weights", "triangles", "delta", "names")),
                ("atlas", ("tris", "uvt")),
                # The profile checks need the visible accessory triangles and
                # their texture coordinates, not intermediate rigs or textures.
                ("extras", ("f", "materials", "uv", "p", "blink")),
                ("effort", ("Exhale", "Brace")),
                ("brow", ("BrowL", "BrowR")),
                ("groom", ("p", "radius", "zone", "root_gap", "height")),
                ("sole_detail", ("points", "tris", "top", "cuff_clearance")),
                ("tailor", ("p", "added", "slot", "fringe", "centres")),
                ("cap", ("v", "f", "uv", "rgb", "rings", "clearance")),
            ]:
                f = cache / f"{n}_{label}.npz"
                a = np.load(f, allow_pickle=False)
                b = io.BytesIO()
                np.savez(b, **{k: a[k] for k in fields})
                z.writestr(f.name, b.getvalue())
            lid = cache / (n + "_lid_arc.npy")
            z.writestr(lid.name, lid.read_bytes())
            # Keep only sparse face differences at identical trim and coverage.
            for variant in ("", "Short", "Race", "Swim"):
                f = n + "_" + variant + "Base.png"
                base = np.array(Image.open(R / "SourceArt/Lab/Maps" / f), dtype=np.uint8)
                original = np.array(Image.open(R / "Saved/Lab/PreFace" / f), dtype=np.uint8)
                truth[f] = hashlib.sha256(original.tobytes()).hexdigest()
                z.writestr(f + ".xor", np.bitwise_xor(base, original).tobytes())
        paths = [
            *sorted((R / "Content/Motion").glob("*.af?")),
            *sorted((R / "SourceArt/Lab/Maps").glob("*.png")),
            *sorted((R / "SourceArt/Pool").glob("*.png")),
            *sorted((R / "SourceArt/Touch").glob("*.png")),
        ]
        z.writestr(
            "provenance.json",
            json.dumps(
                {"pixels_before": truth, "release": {str(p.relative_to(R)): digest(p) for p in paths}},
                indent=2,
            ),
        )
    print("Archived reference data", Z.stat().st_size, "bytes", flush=True)


def verify():
    assert Z.is_file(), Z
    staging = R / "Saved/Lab"
    staging.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=staging, prefix="art-verification-") as tmp, zipfile.ZipFile(Z) as z:
        copy = Path(tmp)
        C = copy / "Saved/Lab/Cache"
        C.mkdir(parents=True)
        O = copy / "Saved/Lab/PreFace"
        O.mkdir()
        for p in ("Tests", "Tools/Lab", "Source/Afterform"):
            dst = copy / p
            dst.mkdir(parents=True, exist_ok=True)
            for src in (R / p).glob("*"):
                if src.is_file() and src.suffix in [".py", ".h", ".cpp"]:
                    shutil.copyfile(src, dst / src.name)
        shutil.copyfile(R / "Afterform.uproject", copy / "Afterform.uproject")
        shutil.copyfile(
            R / "Source/Afterform/Afterform.Build.cs", copy / "Source/Afterform/Afterform.Build.cs"
        )
        for p in ("Content", "SourceArt"):
            (copy / p).symlink_to(R / p, target_is_directory=True)
        manifest = json.loads(z.read("provenance.json"))
        for path, checksum in manifest["release"].items():
            assert digest(R / path) == checksum, path
        for fn in z.namelist():
            if fn.endswith((".npz", ".json", ".npy")) and fn != "provenance.json":
                assert Path(fn).name == fn
                (C / fn).write_bytes(z.read(fn))
        for f, checksum in manifest["pixels_before"].items():
            assert Path(f).name == f
            image = np.asarray(Image.open(R / "SourceArt/Lab/Maps" / f))
            delta = np.frombuffer(z.read(f + ".xor"), np.uint8).reshape(image.shape)
            pixels = np.bitwise_xor(image, delta)
            assert hashlib.sha256(pixels.tobytes()).hexdigest() == checksum
            Image.fromarray(pixels).save(O / f, compress_level=1)
        subprocess.run(
            [
                os.environ.get("CXX", "clang++"),
                "-O2",
                "-std=c++20",
                "-ISource/Afterform",
                "Tests/PoseFit.cpp",
                "-o",
                "Saved/Lab/PoseFit",
            ],
            cwd=copy,
            check=True,
        )
        for entry in [
            "Tools/Lab/test_motion.py",
            "Tests/test_contact_assets.py",
            "Tests/test_corners.py",
            "Tests/test_ground.py",
            "Tests/test_clearance.py",
            "Tests/test_polish.py optics",
            "Tests/test_polish.py feet",
            "Tests/test_hairline.py",
            "Tests/test_hair_flow.py",
            "Tests/test_fringe.py",
            "Tests/test_groom.py",
            "Tests/test_brow_mips.py",
            "Tests/test_brow_roots.py",
            "Tests/test_crown_clearance.py",
            "Tests/test_facial_fit.py",
            "Tests/test_fringe_depth.py",
            "Tests/test_haircards.py",
            "Tests/test_glove_asset.py",
            "Tests/test_lashes.py",
            "Tests/test_iris_detail.py",
            "Tests/test_iris_fibres.py",
            "Tests/test_eyelids.py",
            "Tests/test_effort.py",
            "Tests/test_expression_brow.py",
            "Tests/test_lash_islands.py",
            "Tests/test_strand_source.py",
            "Tests/test_groom_guides.py",
            "Tests/test_groom_margin.py",
            "Tests/test_hair_feathering.py",
            "Tests/test_breakaway.py",
            "Tests/test_binding_trim.py",
            "Tests/test_mist_map.py",
            "Tests/test_mist_grain.py",
            "Tests/test_face_response.py",
            "Tests/test_root_fade.py",
            "Tests/test_temples.py",
            "Tests/test_axes.py",
            "Tests/test_surface_finish.py",
            "Tests/test_finish_depth.py",
            "Tests/test_caps.py",
            "Tests/test_face_maps.py",
        ]:
            print("Checking", entry, flush=True)
            subprocess.run(
                [sys.executable, *entry.split()],
                cwd=copy,
                check=True,
                env={**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"},
            )
    print("PASS: contact proxy, motion, corner sweep, support, arm clearance, footwear, hair and face maps")


if __name__ == "__main__":
    if sys.argv[1:] == ["--build"]:
        fixtures()
    verify()
