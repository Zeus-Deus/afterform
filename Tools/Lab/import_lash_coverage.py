"""Rebuild only the two lash materials and preserve their original texture and slot."""

from pathlib import Path
import sys
import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import lash_coverage

for who in ("Mira", "Theo"):
    m = u.load_asset("/Game/Lab/Materials/M_" + who + "_Eyelashes")
    lash_coverage.apply(m)
    assert u.EditorAssetLibrary.save_loaded_asset(m, False)
    print("AF PASS: installed area coverage on " + who + " lashes")
