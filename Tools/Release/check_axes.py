"""Read signed deltas from UE's imported LOD0. Build the optional staging probe before running."""

import unreal as u

errors = []
for n in ("Mira", "Theo"):
    mesh = u.load_asset("/Game/Lab/SK_" + n)
    results = []
    for key in ("ChestL", "ChestR", "Belly", "HipL", "HipR", "LegL", "LegR", "ArmL", "ArmR"):
        for j, axis in enumerate("XYZ"):
            v = u.AfterformAxisCheck.get_peak(mesh, "Tissue" + key, j)
            m = [v.x, v.y, v.z]
            results.append(round(m[j], 3))
            if not (m[j] > 1.0 and max(abs(x) for x in m) <= m[j] + 0.001):
                errors.append((n, key, axis, round(m[j], 3)))
    print("AF SIGN " + n + " " + str(results))
assert not errors, errors
print("AF PASS all 54 imported tissue shapes move along the expected positive mesh axis")
