"""Import matched HDR probes, location backdrops, deck, mat, and portrait cove."""

from pathlib import Path
import unreal as u
import json, os, sys

sys.path.insert(0, str(Path(__file__).parent))
import pool_light

R = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
src = R / "SourceArt/Stage"
A = u.EditorAssetLibrary
E = u.MaterialEditingLibrary
T = u.AssetToolsHelpers.get_asset_tools()
P = u.MaterialProperty
C = u.LinearColor
V = u.Vector
root = "/Game/Hall/Stage"
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")


def task(f, dest):
    t = u.AssetImportTask()
    t.filename = str(f)
    t.destination_path = dest
    t.automated = True
    t.save = True
    t.replace_existing = True
    t.replace_existing_settings = True
    return t


files = sorted(src.glob("*.png")) + sorted(src.glob("*.hdr"))
tasks = [
    task(f, root + "/Maps")
    for f in files
    if os.getenv("AF_MAPS") or not A.does_asset_exist(root + "/Maps/" + f.stem)
]
T.import_asset_tasks(tasks)
textures = {}
for f in files:
    tex = u.load_asset(root + "/Maps/" + f.stem)
    assert tex, f
    if f.stem.endswith(("_N", "_R")):
        tex.set_editor_property("srgb", False)
        tex.set_editor_property(
            "compression_settings",
            u.TextureCompressionSettings.TC_NORMALMAP
            if f.stem.endswith("_N")
            else u.TextureCompressionSettings.TC_GRAYSCALE,
        )
    if f.suffix == ".png":
        tex.set_editor_property("never_stream", True)
    if f.suffix == ".hdr":
        assert isinstance(tex, u.TextureCube)
    A.save_loaded_asset(tex, False)
    textures[f.stem] = tex


def material(label, spec):
    n = "M_" + label
    path = root + "/" + n
    rgb, rough, metal, glow = spec
    if A.does_asset_exist(path):
        current = u.load_asset(path)
        if label == "Water":
            pool_light.apply(current)
            assert A.save_loaded_asset(current, False)
        return current
    m = T.create_asset(n, root, u.Material, u.MaterialFactoryNew())
    assert m

    def add(c, x, y):
        return E.create_material_expression(m, c, x, y)

    def link(a, b, name, output=""):
        assert E.connect_material_expressions(a, output, b, name), (label, name)

    def out(a, p, o=""):
        assert E.connect_material_property(a, o, p), (label, str(p))

    def image(slot, y, uv=None):
        a = add(u.MaterialExpressionTextureSample, -660, y)
        a.set_editor_property("texture", textures[slot])
        a.set_editor_property(
            "sampler_type",
            u.MaterialSamplerType.SAMPLERTYPE_NORMAL
            if slot.endswith("_N")
            else (
                u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
                if slot.endswith("_R")
                else u.MaterialSamplerType.SAMPLERTYPE_COLOR
            ),
        )
        if uv:
            link(uv, a, "UVs")
        return a

    def value(v, y):
        a = add(u.MaterialExpressionConstant, -320, y)
        a.set_editor_property("r", v)
        return a

    def color(c, y):
        a = add(u.MaterialExpressionConstant3Vector, -364, y)
        a.set_editor_property("constant", C(*c, 1))
        return a

    def mul(a, x, y):
        k = add(u.MaterialExpressionMultiply, -158, y)
        k.set_editor_property("const_b", x)
        link(a, k, "A")
        return k

    if label.startswith("Wall"):
        m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
        m.set_editor_property("two_sided", True)
        out(mul(image(label, -100), glow, -100), P.MP_EMISSIVE_COLOR)
    else:
        if isinstance(rgb, str):
            flow = None
            if label == "Water":
                flow = add(u.MaterialExpressionPanner, -1070, 178)
                flow.set_editor_property("speed_x", 0.018)
                flow.set_editor_property("speed_y", -0.031)
            col = image(rgb, -404)
            out(col, P.MP_BASE_COLOR, "RGB")
            out(image(rgb + "_N", 280, flow), P.MP_NORMAL, "RGB")
            out(image(rgb + "_R", -60), P.MP_ROUGHNESS, "R")
            if glow:
                out(mul(col, glow, 712), P.MP_EMISSIVE_COLOR)
        else:
            out(color(rgb, -180), P.MP_BASE_COLOR)
            out(value(rough, 100), P.MP_ROUGHNESS)
            if glow:
                out(color([v * glow for v in rgb], 280), P.MP_EMISSIVE_COLOR)
        out(value(metal, 0), P.MP_METALLIC)
        if label == "Water":
            pool_light.apply(m)
    assert A.save_loaded_asset(m, False)
    return m


spec = json.loads((src / "surfaces.json").read_text())
mats = {k: material(k, v) for k, v in spec.items()}
for n in ["SM_Gym", "SM_Deck", "SM_Cove"]:
    path = root + "/" + n
    if not A.does_asset_exist(path) or os.getenv("AF_STAGE") in ("1", n):
        t = task(src / (n + ".fbx"), root)
        opt = u.FbxImportUI()
        opt.set_editor_property("automated_import_should_detect_type", False)
        opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        opt.import_as_skeletal = False
        opt.import_mesh = True
        opt.import_materials = False
        opt.import_textures = False
        d = opt.static_mesh_import_data
        d.set_editor_property("combine_meshes", True)
        d.set_editor_property("generate_lightmap_u_vs", False)
        d.set_editor_property("auto_generate_collision", False)
        d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        t.options = opt
        T.import_asset_tasks([t])
    m = u.load_asset(path)
    assert m, n
    print("AF room " + n + " " + str(m.get_bounds()))
    labels = []
    for i, slot in enumerate(m.get_editor_property("static_materials")):
        label = str(slot.get_editor_property("material_slot_name"))
        m.set_material(i, mats[label])
        labels.append(label)
    assert labels and A.save_loaded_asset(m, False)
    print("AF Stage " + n + " " + str(labels))
print("AF PASS stages")
