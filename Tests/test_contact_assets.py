from pathlib import Path
import struct
import numpy as np

R = Path(__file__).resolve().parents[1]
for n in ("Mira", "Theo"):
    with open(R / f"Content/Motion/{n}.afc", "rb") as f:
        magic, N, T, M, original, sole = struct.unpack("<4sIIIIf", f.read(24))
        assert magic == b"AFC1" and M == 36

        def load(t, n):
            return np.fromfile(f, dtype=t, count=n)

        V = load("<f4", N * 3).reshape(N, 3)
        bones = load("u1", N * 4)
        W = load("<f4", N * 4).reshape(N, 4)
        T = load("<i4", T).reshape(-1, 3)
        assert T.max() < N and np.isfinite(V).all() and np.allclose(W.sum(1), 1) and bones.max() < 20
        regions = {}
        for j in range(M):
            label, nv = struct.unpack("<24si", f.read(28))
            label = label.decode().strip("\x00")
            vi = load("<i4", nv)
            delta = load("<f4", nv * 3).reshape(-1, 3)
            assert nv > 0 and vi.max() < N and np.isfinite(delta).all()
            if label.endswith("Z"):
                regions[label] = np.round(V[vi[delta[:, 2].argmax()]], 1).tolist()
        assert len(regions) == 9 and f.read() == b""
        print(n, N, len(T), round(sole, 2), "cm above sole. Contact maxima:", regions)
