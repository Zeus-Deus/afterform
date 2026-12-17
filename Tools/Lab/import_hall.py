import unreal as u
from pathlib import Path
import json, os

R = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
src = R / "SourceArt/Hall"
A = u.EditorAssetLibrary
E = u.MaterialEditingLibrary
T = u.AssetToolsHelpers.get_asset_tools()
P = u.MaterialProperty
C = u.LinearColor
V = u.Vector
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")


def task(f, dest="/Game/Hall"):
    t = u.AssetImportTask()
    t.filename = str(f)
    t.destination_path = dest
    t.automated = True
    t.save = True
    t.replace_existing = True
    t.replace_existing_settings = True
    return t


files = sorted(src.glob("*.png")) + [src / "Ambient.hdr"]
tasks = [
    task(f, "/Game/Hall/Maps")
    for f in files
    if os.getenv("AF_MAPS") or not A.does_asset_exist("/Game/Hall/Maps/" + f.stem)
]
T.import_asset_tasks(tasks)
textures = {}
for f in files:
    tex = u.load_asset("/Game/Hall/Maps/" + f.stem)
    assert tex, f
    if f.stem.endswith(("_N", "_R")):
        tex.set_editor_property("srgb", False)
        tex.set_editor_property(
            "compression_settings",
            u.TextureCompressionSettings.TC_NORMALMAP
            if f.stem.endswith("_N")
            else u.TextureCompressionSettings.TC_GRAYSCALE,
        )
    A.save_loaded_asset(tex, False)
    textures[f.stem] = tex
print("AF sky " + str(textures["Ambient"]))


def material(label, spec):
    n = "M_" + label
    path = "/Game/Hall/Surfaces/" + n
    rgb, rough, metal, glow = spec
    if A.does_asset_exist(path) and not os.getenv("AF_SURFACES"):
        return u.load_asset(path)
    m = (
        u.load_asset(path)
        if A.does_asset_exist(path)
        else T.create_asset(n, "/Game/Hall/Surfaces", u.Material, u.MaterialFactoryNew())
    )
    E.delete_all_material_expressions(m)

    def add(c, x, y):
        return E.create_material_expression(m, c, x, y)

    def image(slot, prop, y, output="RGB"):
        a = add(u.MaterialExpressionTextureSample, -510, y)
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
        assert E.connect_material_property(a, output, prop)
        return a

    def value(p, v, y):
        a = add(u.MaterialExpressionConstant, -210, y)
        a.set_editor_property("r", v)
        assert E.connect_material_property(a, "", p)

    def color(p, c, y):
        a = add(u.MaterialExpressionConstant3Vector, -364, y)
        a.set_editor_property("constant", C(*c, 1))
        assert E.connect_material_property(a, "", p)

    if label == "Outside":
        m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
        m.set_editor_property("two_sided", True)
        m.set_editor_property("is_sky", True)
        image("Vista", P.MP_EMISSIVE_COLOR, -100)
    else:
        if isinstance(rgb, str):
            image(rgb, P.MP_BASE_COLOR, -375)
            image(rgb + "_N", P.MP_NORMAL, 270)
            image(rgb + "_R", P.MP_ROUGHNESS, -60, "R")
        else:
            color(P.MP_BASE_COLOR, rgb, -140)
            value(P.MP_ROUGHNESS, rough, 100)
            if glow:
                color(P.MP_EMISSIVE_COLOR, [v * glow for v in rgb], 280)
        value(P.MP_METALLIC, metal, 5)
    assert A.save_loaded_asset(m, False)
    return m


spec = json.loads((src / "surfaces.json").read_text())
spec["Outside"] = ["Vista", 0, 0, 0]
mats = {k: material(k, v) for k, v in spec.items()}


def model(n):
    path = "/Game/Hall/" + n
    if not A.does_asset_exist(path) or os.getenv("AF_HALL"):
        t = task(src / (n + ".fbx"))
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
    print("AF hall " + str(m.get_bounds()))
    for i, slot in enumerate(m.get_editor_property("static_materials")):
        label = str(slot.get_editor_property("material_slot_name"))
        m.set_material(i, mats[label])
    A.save_loaded_asset(m, False)
    return m


hall = model("SM_Gallery")
sky = model("SM_Vista")
level = "/Game/Hall/L_Gallery"
if A.does_asset_exist(level):
    assert levels.load_level(level)
    for a in actors.get_all_level_actors():
        if a.get_actor_label().startswith("AF | "):
            actors.destroy_actor(a)
else:
    assert levels.new_level(level)


def spawn(kind, label, pos, rot=None):
    obj = actors.spawn_actor_from_class(kind, pos, rot or u.Rotator())
    obj.set_actor_label("AF | " + label)
    return obj


for mesh in [hall, sky]:
    a = spawn(u.StaticMeshActor, mesh.get_name(), V())
    c = a.static_mesh_component
    c.set_static_mesh(mesh)
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    c.set_cast_shadow(mesh == hall)
for name, source, intensity, color, shadow in [
    ("Sun", V(430, -480, 875), 3.35, (1, 0.89, 0.76), True),
    ("Bounce", V(-440, 510, 490), 0.99, (0.75, 0.85, 1), False),
    ("Softbox", V(800, 280, 240), 1.1, (1, 0.96, 0.93), False),
]:
    a = spawn(u.DirectionalLight, name, source, u.MathLibrary.find_look_at_rotation(source, V()))
    c = a.get_component_by_class(u.DirectionalLightComponent)
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_intensity(intensity)
    c.set_light_color(C(*color, 1))
    c.set_cast_shadows(shadow)
    c.set_editor_property("light_source_angle", 3.65)
    c.set_editor_property("dynamic_shadow_distance_movable_light", 3200.0)
    c.set_editor_property("dynamic_shadow_cascades", 4)
a = spawn(u.SkyLight, "Window light", V(0, 0, 460))
sk = a.get_component_by_class(u.SkyLightComponent)
sk.set_mobility(u.ComponentMobility.MOVABLE)
sk.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
sk.set_cubemap(textures["Ambient"])
sk.set_intensity(0.51)
sk.set_lower_hemisphere_color(C(0.33, 0.31, 0.29, 1))
sk.set_cast_shadows(False)
spawn(u.PlayerStart, "Start", V(0, 0, 95))
actors.set_selected_level_actors([])
settings = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world().get_world_settings()
settings.set_editor_property("default_game_mode", u.load_class(None, "/Script/Afterform.LabGameMode"))
assert levels.save_current_level()
print("AF gallery complete")
