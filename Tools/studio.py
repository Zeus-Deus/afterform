import unreal as u

V = u.Vector
Rot = u.Rotator
Color = u.LinearColor
A = u.EditorAssetLibrary
E = u.MaterialEditingLibrary
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
tools = u.AssetToolsHelpers.get_asset_tools()
model = u.load_asset("/Game/Study/SK_Torso")
assert model.has_vertex_colors()
print("AF Input " + str(model.get_bounds()))


def material(name, rgb, lit):
    path = "/Game/Studio/" + name
    mat = (
        u.load_asset(path)
        if A.does_asset_exist(path)
        else tools.create_asset(name, "/Game/Studio", u.Material, u.MaterialFactoryNew())
    )
    E.delete_all_material_expressions(mat)
    if not lit:
        mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    else:
        mat.set_editor_property("used_with_skeletal_mesh", True)
        mat.set_editor_property("used_with_morph_targets", True)
    col = E.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -360, -110)
    col.set_editor_property("constant", Color(*rgb, 1))
    E.connect_material_property(
        col,
        "",
        u.MaterialProperty.MP_BASE_COLOR if lit else u.MaterialProperty.MP_EMISSIVE_COLOR,
    )
    if lit:
        for i, (p, value) in enumerate(
            [
                (u.MaterialProperty.MP_ROUGHNESS, 0.62),
                (u.MaterialProperty.MP_SPECULAR, 0.32),
                (u.MaterialProperty.MP_EMISSIVE_COLOR, 0.046),
            ]
        ):
            x = E.create_material_expression(mat, u.MaterialExpressionConstant, -320, 140 + i * 120)
            x.set_editor_property("r", value)
            E.connect_material_property(x, "", p)
    assert A.save_loaded_asset(mat, False)
    return mat


clay = material("M_Porcelain", (0.49, 0.65, 0.82), True)
bg = material("M_Midnight", (0.016, 0.024, 0.049), False)
slot = u.SkeletalMaterial()
slot.set_editor_property("material_interface", clay)
slot.set_editor_property("material_slot_name", "Porcelain")
model.set_editor_property("materials", [slot])
assert A.save_loaded_asset(model, False)
path = "/Game/Studio/L_Torso"
if A.does_asset_exist(path):
    assert levels.load_level(path)
    for o in actors.get_all_level_actors():
        if o.get_actor_label().startswith("AF | "):
            actors.destroy_actor(o)
else:
    assert levels.new_level(path)


def spawn(kind, label, loc, rot=None):
    o = actors.spawn_actor_from_class(kind, loc, rot if rot is not None else Rot())
    o.set_actor_label("AF | " + label)
    return o


target = V(0, 3.8, 23.7)
loc = V(86, 115, 56)
rot = u.MathLibrary.find_look_at_rotation(loc, target)
hero = spawn(u.SkeletalMeshActor, "Torso", V())
component = hero.skeletal_mesh_component
component.set_skeletal_mesh_asset(model)
component.set_material(0, clay)
back = spawn(u.StaticMeshActor, "Backdrop", V(-90, -112, 10), Rot(yaw=-37))
bc = back.static_mesh_component
bc.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
bc.set_material(0, bg)
bc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
back.set_actor_scale3d(V(10, 0.02, 8))
cam = spawn(u.CameraActor, "Study camera", loc, rot)
cam.set_editor_property("auto_activate_for_player", u.AutoReceiveInput.PLAYER0)
cam.camera_component.set_field_of_view(38.0)
cam.camera_component.set_editor_property("constrain_aspect_ratio", True)
cam.camera_component.set_editor_property("aspect_ratio", 16 / 9)
spawn(u.PlayerStart, "Start", V(300, 300, 120), rot)
for name, source, intensity, color, shadow in [
    ("Key", V(-44, 58, 104), 2.45, (1, 0.96, 0.91), False),
    ("Fill", V(79, 24, 33), 0.89, (0.58, 0.74, 1), False),
    ("Edge", V(22, -60, 72), 2.15, (0.63, 0.8, 1), False),
]:
    lamp = spawn(
        u.DirectionalLight,
        name,
        source,
        u.MathLibrary.find_look_at_rotation(source, target),
    )
    lc = lamp.get_component_by_class(u.DirectionalLightComponent)
    lc.set_mobility(u.ComponentMobility.MOVABLE)
    lc.set_intensity(intensity)
    lc.set_light_color(Color(*color, 1))
    lc.set_cast_shadows(shadow)
    lc.set_editor_property("light_source_angle", 5.0)
actors.set_selected_level_actors([])
assert levels.save_current_level()
print("AF Studio saved")
