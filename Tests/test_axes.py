"""Check the signed response of every stored proxy delta, not just its magnitude."""

from pathlib import Path
import struct
import numpy as np
import sys

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
errors = []
count = 0
for n in ("Mira", "Theo"):
    with (root / f"Content/Motion/{n}.afc").open("rb") as f:
        magic, N, T, M, original, dz = struct.unpack("<4sIIIIf", f.read(24))
        assert magic == b"AFC1" and M == 36
        f.seek(32 * N + 4 * T, 1)
        seen = set()
        for m in range(M):
            tag, k = struct.unpack("<24si", f.read(28))
            f.seek(4 * k, 1)
            delta = np.fromfile(f, "<f4", k * 3).reshape(-1, 3)
            label = tag.decode("ascii").rstrip("\0")
            if not label.startswith("Tissue"):
                continue
            j = "XYZ".index(label[-1])
            vec = delta[np.argmax(np.abs(delta[:, j]))]
            assert label not in seen
            seen.add(label)
            assert np.isfinite(delta).all() and np.argmax(np.sum(np.abs(delta), axis=0)) == j
            if vec[j] <= 0 or delta[:, j].sum() <= 0:
                errors.append((n, label, float(vec[j])))
            count += 1
        assert len(seen) == 27
print("Verified", count, "signed channels; inconsistent channels:", len(errors), errors[:3])
assert not errors, errors
