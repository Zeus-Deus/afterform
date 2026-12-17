"""Prove that the two layers of animated pool normals use the movement clock, not wall time."""

import unreal as u

E = u.MaterialEditingLibrary
P = u.MaterialProperty
water = u.load_asset("/Game/Hall/Stage/M_Water")
assert water
mesh = u.load_asset("/Game/Hall/Stage/SM_Deck")
assert mesh
labels = [
    s
    for s in mesh.get_editor_property("static_materials")
    if str(s.get_editor_property("material_slot_name")) == "Water"
]
assert len(labels) == 1 and labels[0].get_editor_property("material_interface") == water
normal = E.get_material_property_input_node(water, P.MP_NORMAL)
assert (
    isinstance(normal, u.MaterialExpressionCustom)
    and normal.get_editor_property("description") == "Crossing swells"
), "No secondary water motion"
seen = set()
todo = [normal]
while todo:
    n = todo.pop()
    if n and n not in seen:
        seen.add(n)
        todo += list(E.get_inputs_for_material_expression(water, n))
clocks = [
    n
    for n in seen
    if isinstance(n, u.MaterialExpressionScalarParameter)
    and str(n.get_editor_property("parameter_name")) == "PoolTime"
]
assert len(clocks) == 1, "The moving pool has no single time source"
flows = [n for n in seen if isinstance(n, u.MaterialExpressionPanner)]
assert len(flows) == 2
for x in flows:
    assert clocks[0] in E.get_inputs_for_material_expression(water, x), "Panner uses wall time"
assert flows[0].get_editor_property("speed_y") * flows[1].get_editor_property("speed_y") < 0
assert E.get_material_property_input_node(water, P.MP_METALLIC).get_editor_property("r") == 0.0
print("AF PASS two counter-moving pool normals, no metallic component, explicit clock")
