"""Apply the two eye surfaces only. This commandlet never reimports or resaves the skeleton."""

from pathlib import Path
import sys
import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import aperture

for who in ("Mira", "Theo"):
    m = u.load_asset("/Game/Lab/Materials/M_" + who + "_DetailEyes")
    aperture.apply(m)
    assert u.EditorAssetLibrary.save_loaded_asset(m, False)
    print("AF PASS: installed ray interface on " + who + " eyes")
