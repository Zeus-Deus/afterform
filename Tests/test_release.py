"""Freshly extracted archives only. No studio build cache, capture state, usernames or dev paths."""

import json
import os
import stat
import sys
import zipfile
from pathlib import Path

if not __debug__:
    raise SystemExit("Assertions must be enabled")

src = Path(sys.argv[1])
assert src.is_file(), f"No deliverable at {src}"
print(src.name, src.stat().st_size)
roots = {
    "Afterform-0.12.0-Linux.zip": "Afterform-Linux",
    "Afterform-0.12.0-UE59-source.zip": "Afterform",
    "Afterform-0.12.0-Plugins.zip": "Afterform-Kit",
    "Afterform-0.8.0-Linux.zip": "Afterform-Linux",
    "Afterform-0.8.0-UE59-source.zip": "Afterform",
    "Afterform-0.8.0-Plugins.zip": "Afterform-Kit",
    "Afterform-0.6.1-Linux.zip": "Afterform-Linux",
    "Afterform-0.6.1-UE59-source.zip": "Afterform",
    "AfterformDynamics-0.6.0.zip": "AfterformDynamics",
}
name = roots[src.name]
with zipfile.ZipFile(src) as z:
    names = z.namelist()
    assert len(names) == len(set(names))
    # Check raw ZIP names before path libraries collapse slashes or dot components.
    for member in names:
        parts = member.removesuffix("/").split("/")
        assert not ({"", ".", ".."} & set(parts)) and "\\" not in member and ":" not in member, (
            "Non-canonical archive member", member
        )
    files = {x[len(name) + 1 :] for x in names if not x.endswith("/")}
    assert all(x.startswith(name + "/") for x in names)
    if src.name.startswith("Afterform-0.12.0-") and name in ("Afterform", "Afterform-Kit"):
        version = src.name.split("-")[1]
        for plugin in (p for p in files if p.startswith("Plugins/") and p.endswith(".uplugin")):
            actual = json.loads(z.read(f"{name}/{plugin}"))["VersionName"]
            assert actual == version, ("Version mismatch", plugin, actual, version)
        if name == "Afterform":
            config = z.read("Afterform/Config/DefaultGame.ini").decode("utf-8-sig")
            versions = [line.strip() for line in config.splitlines() if line.strip().startswith("ProjectVersion=")]
            assert versions == [f"ProjectVersion={version}"], ("Version mismatch", "DefaultGame.ini")
    for i in z.infolist():
        if i.is_dir():
            continue
        f = i.filename
        rel = f[len(name) + 1 :]
        parts = Path(f).parts
        assert not (
            set(parts)
            & {
                "Saved",
                "Intermediate",
                "DerivedDataCache",
                ".git",
                ".hermes",
                ".playrelay",
                "PlayRelay",
                ".env",
                "Local",
                "__pycache__",
                ".ruff_cache",
                "Developers",
            }
        ) and not f.endswith((".log", ".pyc", ".pdb", ".sym", ".ini.bak", ".blend1")), f
        assert not stat.S_ISLNK(i.external_attr >> 16), f
        stream = z.open(i)
        prev = b""
        while chunk := stream.read(2**20):
            b = prev + chunk
            prev = b[-112:]
            for k in (
                b"Security" + b"Token=",
                os.fsencode(str(Path.home())) + b"/",
                b"-----BEGIN " + b"PRIVATE KEY-----",
                b"Bearer " + b"eyJ",
                b"/.hermes/" + b"cache/",
            ):
                assert k not in b and k.decode().encode("UTF-16LE") not in b, (
                    f,
                    "private configuration or development path",
                )
        if rel.endswith(".sh"):
            assert (i.external_attr >> 16) & 0o111, rel
    if name == "Afterform-Linux":
        required = [
            "Play.sh",
            "Afterform.sh",
            "READ-ME.txt",
            "Start.html",
            "Credits.md",
            "Afterform/Binaries/Linux/Afterform-Linux-Shipping",
            "Afterform/Content/Paks/Afterform-Linux.pak",
            "Afterform/Content/Paks/Afterform-Linux.utoc",
            "Afterform/Content/Paks/Afterform-Linux.ucas",
        ]
        assert (z.getinfo(name + "/" + required[5]).external_attr >> 16) & 0o111
    elif name == "Afterform":
        required = [
            "Afterform.uproject",
            "Source/Afterform/Interaction.cpp",
            "Tools/Lab/halter.py",
            "Tools/Lab/import_halter.py",
            "Tests/test_halter.py",
            "Tests/test_halter_live.py",
            "Tests/test_guide_halter.py",
            "Content/Lab/Materials/M_Mira_FieldHalterBase.uasset",
            *[f"SourceArt/Lab/Maps/Mira_Halter{k}.png" for k in ("Base", "Rough", "Optics", "N")],
            *[f"Content/Lab/Maps/Mira_Halter{k}.uasset" for k in ("Base", "Rough", "Optics", "N")],
            "Source/Afterform/Framing.cpp",
            "Source/Afterform/SurfaceLight.cpp",
            "Source/Afterform/GroomLayer.cpp",
            "Source/Afterform/Repeat.cpp",
            "Source/Afterform/StudioGlove.cpp",
            "Config/DefaultEngine.ini",
            "Tools/build.sh",
            "Plugins/AfterformDynamics/AfterformDynamics.uplugin",
            "Docs/Credits.md",
            "Docs/Start.html",
            "README.md",
            "Content/Hall/L_Gallery.umap",
            "Content/Studio/L_Torso.umap",
            "Content/Study/SK_Torso.uasset",
            "SourceArt/Torso.blend",
            "Tools/Training/waveforms.json",
            "Tools/Training/reproduce.sh",
            "Tools/Lab/fittings.py",
            "Tests/test_sweep.py",
            "Tests/test_depth_take.py",
            "Tests/test_cap_views.py",
            "Tests/test_forward.py",
            "Tests/test_repeat.py",
            "Tests/test_room_cut.py",
            "Tests/test_pupil_response.py",
            "Tests/test_step.py",
            "Tests/test_guide_variants.py",
            "Tests/test_guide_advance.py",
            "Tests/test_guide_release.py",
            "Tests/test_guide_photos.py",
            "Tests/test_guide_pair_timing.py",
            "Tests/test_guide_synchrony.py",
            "Tests/test_guide_handoff.py",
            "Tests/test_looks_live.py",
            "Tests/lighting_alignment.py",
            "Tests/test_relight_guard.py",
            "Tests/test_moving_lights.py",
            "Tests/test_comparison_labels.py",
            "Tests/test_tour_ink.py",
            "Tests/test_side_profile.py",
            "Tests/test_side_viewer.py",
            "Tests/SideProfile.py",
            "Tools/Release/side_study.py",
            "Tools/Release/SideStudy.html.in",
            "Docs/Rebound.html",
            "Docs/Side/Side.json",
            "Docs/Side/Trace.csv",
            *[f"Docs/Side/Side-{n:02d}.png" for n in range(25)],
            "Tests/tour_contrast.py",
            "Tests/test_doc_metrics.py",
            "Tests/test_return_hud.py",
            "Tests/ReturnTest.cpp",
            "Source/Afterform/ReturnWindow.h",
            "Tools/Lab/check_complexion.py",
            "Tools/Lab/check_cornea.py",
            "Tests/test_eye_control.py",
            "Tools/Release/control_takes.py",
            "Tools/Lab/check_brow_coverage.py",
            "Tools/Lab/check_lash_coverage.py",
            "Tools/Release/photo_board.py",
            "Tools/Release/controls_card.py",
            "Tests/test_controls_card.py",
            "Docs/Images/Afterform-Controls.jpg",
            "Docs/Images/Afterform-Photo.jpg",
            "Tests/test_guide_axes.py",
            "Tests/LiveProof.py",
            "Tests/test_live_proof.py",
            "Tests/test_live_film.py",
            "Tests/test_live_evidence.py",
            "Tools/Release/live_film.py",
            "Tools/Release/live_evidence.py",
            "Docs/Validation/Live.json",
            "Docs/Examples/Live.csv",
            "Tests/test_quickstart.py",
            "Tools/Lab/check_aperture.py",
            "Tools/Lab/check_mist.py",
            "Tools/Lab/check_strands.py",
            "Tools/Lab/check_surface.py",
            "Tools/Release/check_axes.py",
            "Docs/Examples/DepthSide.csv",
            "Docs/Examples/Depth.csv",
        ]
        for n in ("Mira", "Theo"):
            required += [f"Content/Motion/{n}." + x for x in ("afm", "afc", "afg")] + [
                f"Content/Lab/SK_{n}.uasset",
                f"Content/Lab/Materials/SP_Complexion{n}.uasset",
                f"SourceArt/Lab/SK_{n}.fbx",
                f"SourceArt/Lab/SK_{n}.blend",
                f"Content/Lab/Pool/SM_{n}Cap.uasset",
                f"SourceArt/Pool/SM_{n}Cap.blend",
                f"SourceArt/Pool/SM_{n}Cap.fbx",
                f"Content/Lab/Pool/{n}Mist.uasset",
                f"SourceArt/Pool/{n}Mist.png",
                f"Content/Lab/Groom/GR_{n}.uasset",
                f"Content/Lab/Groom/M_Strand{n}.uasset",
                f"SourceArt/Groom/GR_{n}.abc",
                f"SourceArt/Groom/GR_{n}.blend",
            ]
            for f in ("Base", "ShortBase", "RaceBase", "SwimBase"):
                required.extend(
                    [f"Content/Lab/Materials/M_{n}_Field{f}.uasset", f"SourceArt/Lab/Maps/{n}_{f}.png"]
                )
        assert not any("/Binaries/" in f or f.startswith("Binaries/") for f in files)
    elif name == "Afterform-Kit":
        required = [
            "README.md",
            "Docs/Integration.md",
            "Docs/Extensions.md",
            "Docs/Garments.md",
            "Tools/Shore/install.py",
            "Tools/Afterform/extensions.py",
            "Tools/Shore/export_garment.py",
            "Examples/Crew.blend",
            "Examples/Extensions/animal_fur.json",
            "Examples/Extensions/seat_pressure.json",
            "Tests/Shore/test_starter.py",
            "Afterform-Blender.zip",
        ]
        assert not any(
            set(Path(f).parts).intersection({"Content", "Binaries", "Intermediate", "SourceArt"})
            for f in files
        )
    else:
        required = [
            "AfterformDynamics.uplugin",
            "README.md",
            "Source/AfterformDynamics/AfterformDynamics.Build.cs",
            "Source/AfterformDynamics/Public/AFNetwork.inl",
            "Source/AfterformDynamics/Public/AfterformComponent.h",
            "Source/AfterformDynamics/Public/AfterformContact.h",
            "Source/AfterformDynamics/Private/AfterformComponent.cpp",
        ]
        assert all(not x.startswith(("Content/", "Binaries/", "Intermediate/")) for x in files)
    if src.name.startswith("Afterform-0.12.0-"):
        if name == "Afterform-Linux":
            required += ["Film.py", "Shoal.md"]
        if name == "Afterform-Kit":
            required += ["Plugins/Afterform-SHA256.json"]
        if name == "Afterform":
            required += ["Web/README.md", "Web/Bridge.h", "Web/Runtime.js", "Web/Allocate.cpp",
                         "Web/Steps/AfterformSteps.mjs", "Web/Three/AfterformThree.mjs", "Web/Render/AfterformRender.mjs",
                         "Web/Tidewalk/Game.mjs", "Tools/Web/build.py", "Tools/Web/tidewalk.py", "Tools/Web/portable.py",
                         "Portable/CMakeLists.txt", "Portable/Example.cpp", "Companions/Keel/build.py", "Docs/Tidewalk.jpg"]
            required += [f"Web/{layer}/Module.cpp" for layer in ("Core", "Hair", "Dynamics", "Motion", "Face", "Cloth", "Environment")]
            required += ["Source/Afterform/ShoalStudy.cpp", "Source/Afterform/ShoalMirror.h",
                         "Source/Afterform/RoomBudget.h", "Tests/Shore/CoveRoom.cpp", "Tests/Shore/room_input.py",
                         "Tests/Shore/test_capture_exit.py", "Tests/Shore/test_render_log.py",
                         "Source/Afterform/ShoalRunup.h", "Tools/Water/Stack.ush", "Tests/Shore/CoveRunup.cpp",
                         "Tests/Shore/test_shoal_runup.py", "Tests/Shore/test_shoal_recovery.py",
                     "Source/Afterform/ShoalMooring.h", "Tests/Shore/CoveMooring.cpp", "Tests/Shore/test_shoal_mooring.py",
                         "Tools/Water/Shoal.ush", "Tools/Water/film.py", "Tests/Shore/test_shoal_film.py",
                         "Tests/Shore/test_shoal_trace.py", "Tests/Shore/test_shoal_spray.py", "Tests/Shore/test_shoal_optics.py", "Docs/Shoal.md",
                "Tests/Shore/test_shoal_gameplay.py", "Tests/Shore/shoal_live.py", "Tests/Shore/test_shoal_budget.py",
                         *[f"Content/Hall/Shoal/{key}.uasset" for key in ("M_Shoal", "M_Burst", "Contour", "M_CapeRock", "M_Basalt", "SM_CapeRock", "SM_Basalt", "Sunrise", "ShelfDawn")]]
        if name != "Afterform-Linux":
            required += ["Plugins/AfterformCore/Source/AfterformCore/Public/AFHydro.h",
                "Plugins/AfterformEnvironment/Source/AfterformEnvironment/Public/AFMetricSource.h",
                "Plugins/AfterformEnvironment/Source/AfterformEnvironment/Public/AFSpray.h",
                "Tests/Shore/test_update_release.py", "Tests/Shore/WaterMetric.cpp", "Tests/Shore/WaterSpray.cpp", "Tests/Shore/WaterTrail.cpp", "Tests/Shore/WaterStroke.cpp",
                "Examples/Water/FoamTrail.h", "Tests/Shore/test_consumer_inputs.py", "Tests/Shore/cloth_consumer.py",
                "Plugins/AfterformEnvironment/Source/AfterformEnvironment/Public/AfterformFlowComponent.h",
                "Plugins/AfterformEnvironment/Source/AfterformEnvironment/Public/AFShallows.h",
                "Examples/Water/Web/Module.cpp", "Examples/Water/Web/Game.js", "Tests/Shore/test_water_game.py",
                "Examples/Water/Web/FrameClock.js", "Tests/Shore/test_water_clock.py",
                "Examples/Water/Web/AfterformWater.d.mts",
                "Examples/Water/Web/Example.mjs", "Examples/Water/Web/README.md", "Tests/Shore/test_water_bundle.py",
                "Examples/Water/Web/Ballast.html.in", "Examples/Water/Web/Ballast.js", "Examples/Water/Web/Harbour.js", "Tests/Shore/test_ballast.py",
                "Examples/Extensions/estuary.json", "Docs/Hydro.md", "Docs/Updates.md",
                "Source/Afterform/Shoal.h" if name == "Afterform" else "Examples/Water/Shoal.h"]
    if src.name.startswith(("Afterform-0.8.0-", "Afterform-0.12.0-")):
        if name != "Afterform-Linux":
            for k in ("Core", "Hair", "Cloth", "Environment", "Interaction", "Dynamics", "Extensions", "Motion", "Face"):
                m = "Afterform" + k
                required += [f"Plugins/{m}/{m}.uplugin", f"Plugins/{m}/Source/{m}/{m}.Build.cs"]
        if name == "Afterform":
            required += [
                "Content/Motion/TideCape.afu",
                "Content/Motion/TideCape.afw",
                "SourceArt/Shore/TideCape.blend",
                "SourceArt/Shore/Crew.blend",
                "Content/Hall/Shore/M_Cape.uasset",
                "Source/Afterform/ShoreLab.cpp",
                "Source/Afterform/ShorePool.cpp",
                "Docs/Waterline.html",
                "Tools/Release/files.txt",
                "Content/Hall/Shore/M_Voile.uasset",
                "Content/Hall/Shore/SM_Natatorium.uasset",
                "Tools/Shore/install.py",
            ]
            required += [f"Content/Motion/{n}.{k}" for n in ("Mira", "Theo") for k in ("afa", "afw", "afu")]
            assert b'"PlayRelay"' not in z.read("Afterform/Afterform.uproject")
        if name == "Afterform-Linux":
            required += ["Waterline.html", "Waterline.md"]
    assert set(required) <= files, (name, sorted(set(required) - files))
    print(
        "PASS",
        name,
        len(files),
        "files, required assets, permissions, paths, streaming CRC and privacy checks",
    )
