"""Offline teacher for the game. Small-strain tetrahedral elasticity about a dressed rest pose.
This synthetic model is for animation, not an estimate of an individual's tissue properties.
Run with OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1; see reproduce.sh.
"""

import itertools, os, sys, time
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from scipy.linalg import eigh
from scipy.stats import qmc

ROOT = Path(__file__).resolve().parents[2]
SAVE = ROOT / "Saved/Lab/Cache"
SAVE.mkdir(exist_ok=True, parents=True)
# Nominal patch radii and thickness (metres) at size=0, size=1, region compliance multiplier.
PROFILES = [
    ((0.043, 0.050, 0.028), (0.074, 0.088, 0.098), 0.497),
    ((0.060, 0.073, 0.040), (0.115, 0.130, 0.105), 1.32),
    ((0.044, 0.097, 0.032), (0.088, 0.169, 0.079), 1.5),
    ((0.033, 0.061, 0.022), (0.067, 0.097, 0.062), 1.38),
    ((0.084, 0.080, 0.036), (0.177, 0.159, 0.136), 1.06),
]


def volume_grid(N=5):
    g = np.linspace(-1.0, 1.0, N)
    V = np.array([(x, (y + 1) * 0.5, z) for y in g for x in g for z in g])
    ids = np.arange(N**3).reshape(N, N, N)
    T = []
    for cell in np.ndindex(*(N - 1,) * 3):
        for perm in itertools.permutations(np.eye(3, dtype=int)):
            chain = cell + np.vstack((np.zeros((1, 3), int), np.cumsum(perm, axis=0)))
            T.append(ids[tuple(chain.T)])
    T = np.array(T)
    x, y, z = V.T.copy()
    V[:, 0] = x * np.sqrt(1 - 0.42 * z * z)
    V[:, 2] = z * np.sqrt(1 - 0.42 * x * x)
    V[:, 1] = y * (1.0 - 0.275 * (V[:, 0] ** 2 + V[:, 2] ** 2))
    return V, T, y, np.maximum(abs(x), abs(z)), N * N


V, T, layer, rim, fixed = volume_grid()
idx = (T[:, :, None] * 3 + np.arange(3)).reshape(len(T), 12)
di = idx[:, :, None]
dj = idx[:, None, :]


def response(row, keep=300, debug=False):
    size, firmness, support = row[:3]
    region = int(np.argmax(row[3:]))
    base, high, material = PROFILES[region]
    rx, rz, h = np.array(base) * (1 - size) + np.array(high) * size
    coords = V * np.array([rx, h, rz])
    elem = coords[T]
    B = np.ones((len(T), 4, 4))
    B[:, :, 1:] = elem
    vol = np.abs(np.linalg.det(B)) / 6
    assert vol.min() > 1e-10
    grad = np.linalg.inv(B)[:, 1:, :].transpose(0, 2, 1)
    E = material * (1900.0 + 9700.0 * firmness**1.7) * (1.0 + 0.32 * support)
    deep = layer[T].mean(1) < 0.45
    young = E * np.where(deep, 1.75 + 1.10 * firmness, 1.0)
    nu = 0.422
    mu = young / (2 * (1 + nu))
    lam = young * nu / ((1 + nu) * (1 - 2 * nu))
    density = np.where(deep, 1040.0, 965.0)
    # K_ia,jb = integral [lambda N_i,a N_j,b + mu(N_i,b N_j,a + delta_ab gradNi dot gradNj)] dV
    gram = grad @ grad.transpose(0, 2, 1)
    tensor = grad[:, :, :, None, None] * grad[:, None, None, :, :]
    K = tensor * (vol * lam)[:, None, None, None, None]
    K += (tensor.transpose(0, 1, 4, 3, 2) + gram[:, :, None, :, None] * np.eye(3)[None, None, :, None, :]) * (
        vol * mu
    )[:, None, None, None, None]
    stiffness = np.zeros((3 * len(V), 3 * len(V)))
    np.add.at(stiffness, (di, dj), K.reshape(len(T), 12, 12))
    mass = np.bincount(T.ravel(), weights=np.repeat(vol * density * 0.25, 4), minlength=len(V))
    # Fixed deep fascia and a compliant distributed garment on the outer face plus lateral attachments.
    anch = (
        (rim > 0.99) * (0.08 + 0.52 * support) * layer + (layer > 0.99) * support * (0.36 + 1.3 * support)
    ) * (16.0 / (0.48 + size)) ** 2
    stiffness.ravel()[:: len(stiffness) + 1] += np.repeat(mass * anch, 3)
    M = np.repeat(mass[fixed:], 3)
    w = 1.0 / np.sqrt(M)
    a = stiffness[3 * fixed :, 3 * fixed :] * w[:, None] * w[None, :]
    ew, U = (
        eigh(a, check_finite=False, driver="evd")
        if keep >= len(M)
        else eigh(a, subset_by_index=(0, keep - 1), check_finite=False, driver="evr")
    )
    assert np.all(ew > 0)
    omega = np.sqrt(ew)
    modes = (U * w[:, None]).reshape(-1, 3, len(ew))
    patch = (layer[fixed:] > 0.99) * np.exp(-2.2 * (V[fixed:, 0] ** 2 + V[fixed:, 2] ** 2))
    patch /= patch.sum()
    observe = (modes * patch[:, None, None]).sum(0)
    drive = (modes * mass[fixed:, None, None]).sum(0)
    alpha = observe * drive
    if debug:
        print(
            "mass kg",
            mass.sum(),
            "freq range Hz",
            omega[[0, -1]] / (2 * np.pi),
            "1 g response (cm)",
            (981 * alpha / ew).sum(1),
        )
    return omega, alpha


if __name__ == "__main__":
    if "--sample" in sys.argv:
        for r in range(5):
            for size in [0.19, 0.6, 0.87]:
                response(np.r_[size, 0.4, 0.25, np.eye(5)[r]], debug=True)
    else:
        start = time.perf_counter()
        count = 1024
        rows = []
        for region in range(5):
            x = qmc.Sobol(3, scramble=True, seed=483 + region).random_base2(10)
            rows.append(np.c_[x, np.tile(np.eye(5)[region], (count, 1))])
        x = np.concatenate(rows)
        x = np.random.default_rng(411).permutation(x, axis=0)
        stats = []
        with Pool(processes=4) as pool:
            for i, res in enumerate(pool.imap(response, x, chunksize=20)):
                stats.append(res)
                if (i + 1) % 1000 == 0:
                    print(
                        "simulated",
                        i + 1,
                        "of",
                        len(x),
                        round(time.perf_counter() - start, 1),
                        "s",
                        flush=True,
                    )
        freq, a = map(np.stack, zip(*stats))
        np.savez(SAVE / "tissue.npz", x=x, freq=freq, participation=a)
        print(
            "elements", len(T), "nodes", len(V), "modes", freq.shape, "elapsed", time.perf_counter() - start
        )
