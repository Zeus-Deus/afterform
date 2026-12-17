"""Import garments, mesh, athlete skeletons and masked hair/eye surfaces into UE 5.9."""

from pathlib import Path
import unreal as u
import os, sys

sys.path.insert(0, str(Path(__file__).parent))
import skin, lens, tension, aperture, water_finish, lash_coverage

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
source = root / "SourceArt/Lab"
A = u.EditorAssetLibrary
E = u.MaterialEditingLibrary
T = u.AssetToolsHelpers.get_asset_tools()
P = u.MaterialProperty
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
micro = skin.pores(source / "Maps/WeaveSkin.png")



def task(f, dest="/Game/Lab"):
    t = u.AssetImportTask()
    t.filename = str(f)
    t.destination_path = dest
    t.automated = True
    t.save = True
    t.replace_existing = True
    t.replace_existing_settings = True
    return t


def mesh(name):
    n = "SK_" + name
    path = "/Game/Lab/" + n
    if A.does_asset_exist(path) and not os.getenv("AF_MESH"):
        return u.load_asset(path)
    t = task(source / (n + ".fbx"))
    opt = u.FbxImportUI()
    opt.set_editor_property("automated_import_should_detect_type", False)
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opt.import_as_skeletal = True
    opt.import_mesh = True
    opt.import_animations = False
    opt.import_materials = False
    opt.import_textures = False
    opt.create_physics_asset = False
    if A.does_asset_exist(path + "_Skeleton"):
        opt.skeleton = u.load_asset(path + "_Skeleton")
    d = opt.skeletal_mesh_import_data
    d.set_editor_property("import_morph_targets", True)
    d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    d.set_editor_property("morph_threshold_position", 0.001)
    t.options = opt
    T.import_asset_tasks([t])
    m = u.load_asset(path)
    assert m and len(m.get_all_morph_target_names()) >= 34
    assert A.save_loaded_asset(m.get_editor_property("skeleton"), False)
    return m


def maps(name):
    files = sorted((source / "Maps").glob(name + "_*.png"))
    tasks = [
        task(f, "/Game/Lab/Maps")
        for f in files
        if os.getenv("AF_TEXTURES") or not A.does_asset_exist("/Game/Lab/Maps/" + f.stem)
    ]
    T.import_asset_tasks(tasks)
    textures = {}
    for f in files:
        k = f.stem.split("_")[1]
        tex = u.load_asset("/Game/Lab/Maps/" + f.stem)
        assert tex, f
        if k.endswith("Optics"):
            tex.set_editor_property("srgb", False)
            tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        elif k.endswith(("N", "Rough")):
            tex.set_editor_property("srgb", False)
            tex.set_editor_property(
                "compression_settings",
                u.TextureCompressionSettings.TC_NORMALMAP
                if k.endswith("N")
                else u.TextureCompressionSettings.TC_GRAYSCALE,
            )
        else:
            tex.set_editor_property(
                "compression_settings",
                u.TextureCompressionSettings.TC_BC7
                if k.endswith(("Base", "Eyes", "Hair", "Eyebrows", "Eyelashes"))
                else u.TextureCompressionSettings.TC_DEFAULT,
            )
            tex.set_editor_property("srgb", True)
        tex.set_editor_property("never_stream", True)
        A.save_loaded_asset(tex, False)
        textures[k] = tex
    return textures


def material(name, part, tex):
    n = (
        "M_"
        + name
        + "_"
        + ("Field" if part.endswith("Base") else "Detail" if part in ("Eyes", "Hair", "Eyebrows") else "")
        + part
    )
    path = "/Game/Lab/Materials/" + n

    # Retain each stable material path. Modify only our own named nodes when upgrading
    # the runtime. Never clear referenced graphs during commandlet import.
    def finish(mat):
        if part.endswith("Base"):
            mat.set_editor_property("subsurface_profile", profile)
            skin.with_textile(mat, tex[part[:-4] + "Optics"])
            tension.apply(mat)
            water_finish.apply(mat, mist, part in ("RaceBase", "SwimBase"))
        elif part == "Eyes":
            emission = E.get_material_property_input_node(mat, P.MP_EMISSIVE_COLOR)
            assert emission.get_editor_property("description") == "Curved corneal reflection"
            emission.set_editor_property("code", lens.CODE)
            aperture.apply(mat)
        elif part in ("Eyelashes", "Eyebrows"):
            lash_coverage.apply(mat)
        elif part == "Hair":
            rough = E.get_material_property_input_node(mat, P.MP_ROUGHNESS)
            spec = E.get_material_property_input_node(mat, P.MP_SPECULAR)
            rough.set_editor_property("r", 0.572 if name == "Theo" else 0.556)
            spec.set_editor_property("r", 0.184 if name == "Theo" else 0.198)
            mat.set_editor_property("opacity_mask_clip_value", 0.37 if name == "Theo" else 0.335)
            if not E.get_material_property_input_node(mat, P.MP_ANISOTROPY):
                fibre = E.create_material_expression(mat, u.MaterialExpressionConstant, -92, 360)
                fibre.set_editor_property("r", 0.395)
                assert E.connect_material_property(fibre, "", P.MP_ANISOTROPY)
        assert A.save_loaded_asset(mat, False)
        return mat

    if A.does_asset_exist(path):
        return finish(u.load_asset(path))
    m = T.create_asset(n, "/Game/Lab/Materials", u.Material, u.MaterialFactoryNew())
    assert m
    m.set_editor_property("used_with_skeletal_mesh", True)
    m.set_editor_property("used_with_morph_targets", True)

    def add(c, x, y):
        return E.create_material_expression(m, c, x, y)

    def texture(slot, prop, y, output="RGB"):
        a = add(u.MaterialExpressionTextureSample, -510, y)
        a.set_editor_property("texture", tex[slot])
        a.set_editor_property(
            "sampler_type",
            u.MaterialSamplerType.SAMPLERTYPE_NORMAL
            if slot.endswith("N")
            else (
                u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
                if slot.endswith("Rough")
                else u.MaterialSamplerType.SAMPLERTYPE_COLOR
            ),
        )
        assert E.connect_material_property(a, output, prop)
        return a

    def value(p, v, y):
        a = add(u.MaterialExpressionConstant, -210, y)
        a.set_editor_property("r", v)
        assert E.connect_material_property(a, "", p)

    color = texture(part, P.MP_BASE_COLOR, -390)
    if part in ["Hair", "Eyelashes", "Eyebrows", "Eyes"]:
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
        m.set_editor_property("two_sided", True)
        m.set_editor_property("opacity_mask_clip_value", 0.28 if part != "Hair" else 0.31)
        assert E.connect_material_property(color, "A", P.MP_OPACITY_MASK)
    if part.endswith("Base"):
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
        m.set_editor_property("opacity_mask_clip_value", 0.48)
        assert E.connect_material_property(color, "A", P.MP_OPACITY_MASK)
        key = part[:-4]
        texture(key + "Rough", P.MP_ROUGHNESS, -60, "R")
        skin.apply(m, add, key, tex, micro, profile)
    else:
        value(P.MP_ROUGHNESS, {"Hair": 0.62, "Eyes": 0.34, "Shoes": 0.55}.get(part, 0.69), 120)
        value(P.MP_SPECULAR, {"Eyes": 0.13, "Hair": 0.155, "Shoes": 0.245}.get(part, 0.14), -12)
        if part == "Eyes":
            lens.glints(add)
        if part == "Hair":
            texture("HairN", P.MP_NORMAL, 275)
    return finish(m)


# On small machines run one actor per commandlet to release the transient FBX
# buffers and the Interchange texture translators between characters.
selected = os.getenv("AF_ACTOR", "")
assert selected in ("", "Mira", "Theo"), "AF_ACTOR must identify an available athlete"
for name in ["Mira", "Theo"]:
    if selected and name != selected:
        continue
    m = mesh(name)
    profile = skin.profile(name)
    tex = maps(name)
    mist = water_finish.texture(name)
    slots = []
    print(
        "AF START "
        + name
        + " "
        + str([str(x.get_editor_property("material_slot_name")) for x in m.get_editor_property("materials")])
    )
    for item in m.get_editor_property("materials"):
        n = str(item.get_editor_property("material_slot_name"))
        label = n.split("_")[-1]
        assert label in tex, n
        mat = material(name, label, tex)
        s = u.SkeletalMaterial()
        s.set_editor_property("material_slot_name", n)
        s.set_editor_property("material_interface", mat)
        slots.append(s)
    for tag in ["ShortBase", "RaceBase", "SwimBase"]:
        material(name, tag, tex)
    m.set_editor_property("materials", slots)
    m.set_editor_property("positive_bounds_extension", u.Vector(26, 65, 56))
    m.set_editor_property("negative_bounds_extension", u.Vector(26, 65, 18))
    assert A.save_loaded_asset(m, False)
    print("AF SAVED " + name)
