"""Exercise the actual reflected UE API including input rejection and rig readiness."""

import unreal as u

c = u.AfterformComponent()
assert c.get_editor_property("b_neural") if hasattr(c, "b_neural") else c.get_editor_property("neural")
assert (
    hasattr(c, "add_region_impulse")
    and hasattr(c, "set_region_pressure")
    and hasattr(c, "clear_region_loads")
)
b = u.AfterformBinding()
b.set_editor_property("bone", "chest")
b.set_editor_property("morph_prefix", "TissueChestL")
c.set_editor_property("bindings", [b])
mesh = u.SkeletalMeshComponent()
mesh.set_skeletal_mesh_asset(u.load_asset("/Game/Lab/SK_Mira"))
c.bind_mesh(mesh)
assert c.validate_bindings()
assert c.add_region_impulse(0, u.Vector(0, 0, -12))
assert not c.add_region_impulse(-1, u.Vector(0, 0, -12))
assert not c.set_region_pressure(1, u.Vector(5, 9, 0))
assert c.set_region_pressure(0, u.Vector(0, 9, 0))
c.clear_region_loads()
c.reset_motion()
assert c.get_offset(0).length() < 0.0001
b.set_editor_property("morph_prefix", "NotAnAfterformMorph")
c.set_editor_property("bindings", [b])
assert not c.validate_bindings()
print("AF PASS Blueprint loads and rig validation")
