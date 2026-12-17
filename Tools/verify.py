import unreal as u

levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
assert u.EditorAssetLibrary.does_asset_exist("/Game/Studio/L_Torso"), "Missing studio"
assert levels.load_level("/Game/Studio/L_Torso")
actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
print("AF SCENE " + str([x.get_actor_label() for x in actors]))
(cam,) = [a for a in actors if isinstance(a, u.CameraActor)]
assert cam.get_editor_property("auto_activate_for_player") == u.AutoReceiveInput.PLAYER0
(model,) = [a for a in actors if isinstance(a, u.SkeletalMeshActor)]
sm = model.skeletal_mesh_component
m = sm.get_skeletal_mesh_asset()
assert m.has_vertex_colors()
assert sm.get_material(0).get_name() == "M_Porcelain"
assert sm.get_num_bones() >= 3 and m.get_editor_property("skeleton") is not None
assert 22 < m.get_bounds().box_extent.z < 25
names = m.get_all_morph_target_names()
assert len(names) == 3
for n in names:
    sm.set_morph_target(n, 0.75)
    assert abs(sm.get_morph_target(n) - 0.75) < 0.001
    sm.clear_morph_targets()
print("AF PASS " + str(names) + " bones: " + str(sm.get_num_bones()) + " bounds: " + str(m.get_bounds()))
