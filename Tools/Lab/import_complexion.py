"""Reapply separate skin profiles, ensuring the contact field, garment relief and water survive."""

from pathlib import Path
import sys
import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import skin, tension, water_finish

for who in ("Mira", "Theo"):
    profile = skin.profile(who)
    mist = water_finish.texture(who)
    for key in ("", "Short", "Race", "Swim"):
        m = u.load_asset("/Game/Lab/Materials/M_" + who + "_Field" + key + "Base")
        assert m
        m.set_editor_property("subsurface_profile", profile)
        tension.apply(m)
        water_finish.apply(m, mist, key in ("Race", "Swim"))
        assert u.EditorAssetLibrary.save_loaded_asset(m, False)
        print("AF PASS: calibrated " + who + " " + (key or "Training"))
