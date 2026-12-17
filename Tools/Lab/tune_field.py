"""Update only the contact differential on all eight existing materials and check every sampler."""

from pathlib import Path
import sys
import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import tension

E = u.MaterialEditingLibrary
P = u.MaterialProperty
for who in ("Mira", "Theo"):
    for key in ("", "Short", "Race", "Swim"):
        mat = u.load_asset("/Game/Lab/Materials/M_" + who + "_Field" + key + "Base")
        assert mat
        normal = E.get_material_property_input_node(mat, P.MP_NORMAL)
        before = [n.get_name() for n in E.get_inputs_for_material_expression(mat, normal)]
        tension.apply(mat)
        after = [n.get_name() for n in E.get_inputs_for_material_expression(mat, normal)]
        assert len(after) == 9 and before == after[: len(before)]
        assert u.EditorAssetLibrary.save_loaded_asset(mat, False)
        print("AF field", who, key, len(after))
