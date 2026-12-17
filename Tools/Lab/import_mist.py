"""Install the moisture optics over the original pressure and knit functions on the eight wardrobe materials."""

from pathlib import Path
import unreal as u
import sys, os

sys.path.insert(0, str(Path(__file__).parent))
import water_finish

for who in ("Mira", "Theo"):
    tex = water_finish.texture(who, bool(os.getenv("AF_MIST_REIMPORT")))
    for key in ("", "Short", "Race", "Swim"):
        m = u.load_asset("/Game/Lab/Materials/M_" + who + "_Field" + key + "Base")
        assert m
        water_finish.apply(m, tex, key in ("Race", "Swim"))
        assert u.EditorAssetLibrary.save_loaded_asset(m, False)
        print("AF PASS:", who, key or "Training", "film installed")
