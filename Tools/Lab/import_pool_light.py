"""Upgrade only the water surface. The shared stage mesh and room lighting are untouched."""

from pathlib import Path
import sys
import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import pool_light

m = u.load_asset("/Game/Hall/Stage/M_Water")
assert m
pool_light.apply(m)
assert u.EditorAssetLibrary.save_loaded_asset(m, False)
print("AF PASS independent water clock installed")
