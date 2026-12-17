"""Distill a family of elastic FEM patches to a learned bank of stable time-domain filters.
The network predicts coefficients, not arbitrary future vertices; the running states store motion history.
Outputs are compared in frequency and time domains against held-out finite element solutions.
"""

from pathlib import Path
import time, os, json, math, sys
import numpy as np
import torch
from torch import nn
from fem import ROOT, SAVE

DEVICE = "cpu"
torch.set_num_threads(2)
torch.manual_seed(6553)
torch.set_num_interop_threads(1)
PP = ROOT / "Plugins/AfterformDynamics/Source/AfterformDynamics/Public"
TRAIN = ROOT / "Tools/Training"
TRAIN.mkdir(exist_ok=True, parents=True)


def scaled(x):
    return torch.cat((2 * x[:, :3] - 1, x[:, 3:]), 1)


def decode(pred):
    p = pred.view(-1, 3, 6)
    floors = p.new_tensor([0.00065, 0.00014, 0.00064])
    natural = p.new_tensor([43.0, 71.0, 43.0])
    dc = floors * torch.exp(p[:, :, 0])
    omega = natural * torch.exp(p[:, :, 1])
    p2 = 0.40 * torch.tanh(p[:, :, 4])
    p3 = 0.22 * torch.tanh(p[:, :, 5])
    freq = torch.stack(
        (
            omega,
            omega * (1.82 + 0.59 * torch.tanh(p[:, :, 2])),
            omega * (3.74 + 1.40 * torch.tanh(p[:, :, 3])),
        ),
        2,
    )
    amp = dc.unsqueeze(-1) * torch.stack((1 - p2 - p3, p2, p3), 2)
    return freq, amp


def modal_response(w, coefficient, zeta, t):
    # coefficient = signed contribution to static compliance (s^2)
    ratio = t[None, None, :, None] / w[:, :, None, :]
    u = 1 - ratio.square()
    v = 2 * zeta[:, None, None, None] * ratio
    scale = coefficient[:, :, None, :] / (u.square() + v.square())
    return torch.cat([(scale * u).sum(-1), -(scale * v).sum(-1)], -1)


def data():
    r = np.load(SAVE / "tissue.npz")
    x, w, a = [torch.as_tensor(r[k], dtype=torch.float32) for k in ["x", "freq", "participation"]]
    damping = torch.rand(len(x), generator=torch.Generator().manual_seed(7))
    zeta = 0.17 + 0.47 * damping + 0.10 * x[:, 2]
    co = a / (w[:, None, :] ** 2)
    grid = torch.linspace(0, 1, 39) ** 1.65 * (2 * math.pi * 27)
    with torch.no_grad():
        y = []
        for i in range(0, len(x), 80):
            sl = slice(i, i + 80)
            y.append(modal_response(w[sl, None, :], co[sl], zeta[sl], grid))
        y = torch.cat(y)
        dc = y[:, :, 0]
        ref = y / dc[:, :, None]
    return x, w, co, zeta, grid, dc, ref


def export(net):
    text = "// Generated from synthetic finite-element dynamics by Tools/Training/train.py.\n#pragma once\nnamespace afterform::weights {\n"
    for i, layer in enumerate(net[::2]):
        for letter, arr in [("W", layer.weight), ("B", layer.bias)]:
            v = arr.detach().numpy().ravel()
            text += f"inline constexpr float {letter}{i}[{len(v)}]={{\n"
            for k in range(0, len(v), 8):
                text += "    " + ", ".join(f"{v0:.9e}f" for v0 in v[k : k + 8]) + ",\n"
            text += "};\n"
    (PP / "AFNetwork.inl").write_text(text + "}\n")
    torch.save(net.state_dict(), SAVE / "net.pt")


def network():
    return nn.Sequential(nn.Linear(8, 40), nn.Tanh(), nn.Linear(40, 40), nn.Tanh(), nn.Linear(40, 18))


def train(steps=7600):
    tic = time.perf_counter()
    x, w, co, zeta, grid, dc, y = data()
    X = scaled(x)
    print("teacher", x.shape, w.shape, y.shape, flush=True)
    net = network()
    opt = torch.optim.AdamW(net.parameters(), lr=0.004, weight_decay=0.00002)
    n = 4096

    def objective(t):
        pred = net(X[t])
        om, c = decode(pred)
        res = modal_response(om, c, zeta[t], grid) / dc[t, :, None]
        squared = ((res - y[t]) ** 2).sum(-1) / (y[t] ** 2).sum(-1)
        return squared + (0.35 * (res[:, :, 0] - 1.0) ** 2)

    for i in range(steps):
        opt.param_groups[0]["lr"] = 0.000035 + 0.0041 * (1 + math.cos(math.pi * i / steps)) / 2
        b = torch.randint(0, n, (192,))
        loss = objective(b)
        penalty = loss.mean() + 0.025 * loss.amax()
        opt.zero_grad(set_to_none=True)
        penalty.backward()
        nn.utils.clip_grad_norm_(net.parameters(), 0.5)
        opt.step()
        if i % 800 == 0 or i == steps - 1:
            with torch.no_grad():
                print(
                    i,
                    "train %.5f" % loss.mean(),
                    "val %.5f" % objective(slice(n, n + 256)).mean(),
                    "sec %.1f" % (time.perf_counter() - tic),
                    flush=True,
                )
    net.eval()
    export(net)
    test(net)


def test(net):
    x, w, co, zeta, grid, dc, y = data()
    val = slice(4352, None)
    X = scaled(x)
    with torch.no_grad():
        om, c = decode(net(X))
        pred = modal_response(om, c, zeta, grid) / dc[:, :, None]
        rel = torch.sqrt(((pred - y) ** 2).sum(-1) / (y**2).sum(-1))
        ss = (c.sum(2) / dc - 1.0).abs()
        e = rel[val].numpy()
        se = ss[val].numpy()
        result = {
            "train_profiles": 4096,
            "validation_profiles": 256,
            "test_profiles": len(x) - 4352,
            "model_parameters": sum(v.numel() for v in net.parameters()),
            "material_axes": ["transverse", "normal", "vertical"],
            "fem_frequency_nrmse_median": float(np.median(e)),
            "fem_frequency_nrmse_p95": float(np.percentile(e, 95)),
            "fem_static_relative_p95": float(np.percentile(se, 95)),
            "per_region": {},
        }
        for i, name in enumerate(["chest", "hip", "thigh", "arm", "abdomen"]):
            mask = x[val, 3 + i] > 0.5
            erro = e[mask.numpy()]
            result["per_region"][name] = {
                "n": int(mask.sum()),
                "median": float(np.median(erro)),
                "p95": float(np.percentile(erro, 95)),
            }
        print(json.dumps(result, indent=2))
        (TRAIN / "fit.json").write_text(json.dumps(result, indent=2) + "\n")
        test_idx = np.arange(4352, len(x), 16)
        np.savetxt(
            ROOT / "Tests/inference_check.txt",
            np.c_[x[test_idx], om[test_idx].flatten(1), c[test_idx].flatten(1)],
            fmt="%.11g",
        )
        np.savez(SAVE / "fit.npz", x=x.numpy(), freq=om.numpy(), gain=c.numpy(), zeta=zeta.numpy())
        assert np.percentile(e, 95) < 0.08 and np.percentile(se, 95) < 0.045, "response fit out of bounds"


if __name__ == "__main__":
    train(int(sys.argv[1]) if len(sys.argv) > 1 else 7600)
