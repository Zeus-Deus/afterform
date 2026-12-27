"""python train.py DATA Lips.aff [width] [steps]    trains the network of AFHear.h on DATA/heard and writes its weights"""

import struct
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from sounds import BANDS, NAMES, UNKNOWN

SPAN = 300  # 3 s at a time
AHEAD = 6  # Listener::Delay
GPU = "cuda"
# How often each language is practised. The rest shares what is left.
SHARE = {"en": 0.40, "nl": 0.092, "fr": 0.092, "de": 0.062, "es": 0.062, "it": 0.054, "pt": 0.054, "pl": 0.054}
QUIET = 0.6  # how much hearing silence counts against hearing a sound


class Net(nn.Module):
    def __init__(self, width):
        super().__init__()
        self.a = nn.Conv1d(BANDS, width, 5)
        self.b = nn.ModuleList(nn.Conv1d(width, width, 3, dilation=k) for k in (1, 2, 4))
        self.c = nn.Conv1d(width, len(NAMES), 1)

    def forward(self, x):
        x = torch.tanh(self.a(F.pad(x, (4, 0))))
        for l in self.b:
            x = x + torch.tanh(l(F.pad(x, (2 * l.dilation[0], 0))))
        return self.c(x)


def pack(net):
    """The file that Ear::load reads: 8 bits a weight, one scale per output."""
    out = b"AFL1"
    for l in (net.a, *net.b, net.c):
        w, bias = l.weight.detach().cpu().numpy(), l.bias.detach().cpu().numpy()
        o, i, k = w.shape
        scale = np.abs(w).reshape(o, -1).max(1) / 127
        q = np.round(w / scale[:, None, None]).astype("i1")
        out += struct.pack("<3i", o, i, k) + scale.astype("<f4").tobytes() + bias.astype("<f4").tobytes()
        out += q.transpose(0, 2, 1).tobytes()
    return out + b"\0" * (-len(out) % 4)


def unpack(data):
    at, layers = 4, []
    for _ in range(5):
        o, i, k = struct.unpack_from("<3i", data, at)
        scale = np.frombuffer(data, "<f4", o, at + 12)
        bias = np.frombuffer(data, "<f4", o, at + 12 + 4 * o)
        q = np.frombuffer(data, "i1", o * i * k, at + 12 + 8 * o).reshape(o, k, i).transpose(0, 2, 1)
        layers.append((torch.tensor(q * scale[:, None, None], dtype=torch.float32), torch.tensor(bias.copy())))
        at += 12 + 8 * o + o * i * k
    net = Net(layers[0][0].shape[0])
    for l, (w, b) in zip((net.a, *net.b, net.c), layers):
        l.weight.data, l.bias.data = w, b
    return net.eval()


def small(f):
    """Bands in one byte each: steps of a tenth, from -14 up."""
    return np.clip((f + 14) * 10 + 0.5, 0, 255).astype("u1")


def load(folder, kind):
    """{language: (bands, shapes, first window positions)}"""
    parts = {}
    for p in sorted(folder.glob("*.npz")):
        if p.stem.endswith("test") == (kind == "test"):
            parts.setdefault(p.stem.split("-")[0], []).append(np.load(p))
    out = {}
    for l, ds in parts.items():
        f, y, at, base = [], [], [], 0
        for d in ds:
            f.append(small(d["F"].astype("f4")))
            y.append(d["Y"])
            for a, b in zip(d["E"][:-1], d["E"][1:]):
                at.extend(range(base + a, base + b - SPAN, SPAN // 2))
            base += len(y[-1])
        out[l] = (
            torch.from_numpy(np.concatenate(f)).to(GPU),
            torch.from_numpy(np.concatenate(y)).to(GPU),
            torch.tensor(at, device=GPU),
        )
    return out


def batch(source, start, vary):
    bands, shapes, _ = source
    i = start[:, None] + torch.arange(SPAN, device=GPU)
    x = bands[i].float() / 10 - 14
    y = shapes[i].long()
    n = len(start)
    if vary:
        # Another microphone and room: a different tone, and some noise.
        q = torch.linspace(-1, 1, BANDS, device=GPU)
        c = torch.randn(n, 4, device=GPU)
        x = x + (c[:, :1] * 2.2 * q + c[:, 1:2] * 1.6 * torch.sin(3 * q + c[:, 2:3]) + c[:, 3:] * 1.5)[:, None]
        loudest = x.exp().mean(2).amax(1).log()[:, None, None]
        x = torch.logaddexp(x, loudest + torch.rand(n, 1, 1, device=GPU) * 8 - 14 + 0.4 * torch.randn_like(x))
    # Listener compares with the loudest moment so far. At the start of a recording that is the noise of the room.
    mean = x.exp().mean(2)
    top = mean.cummax(1)[0].clamp_min(1e-4).log()
    if vary:
        late = torch.rand(n, device=GPU) < 0.6  # someone who has been speaking for a while
        top[late] = mean[late].amax(1, True).log()
    x = x - top[:, :, None]
    y = torch.cat([torch.full((n, AHEAD), UNKNOWN, device=GPU), y[:, :-AHEAD]], 1)
    return ((x + 5) / 4).clamp(-3, 3).transpose(1, 2), y


def check(net, test):
    r = {}
    with torch.no_grad():
        for l, s in test.items():
            good = total = 0
            for at in s[2][:3000].split(256):
                x, y = batch(s, at, False)
                known = y != UNKNOWN
                known[:, :40] = False
                good += ((net(x).argmax(1) == y) & known).sum().item()
                total += known.sum().item()
            r[l] = round(good / total, 3)
    return r


def main(data, to, width=92, steps=45000, size=256):
    torch.manual_seed(5)
    np.random.seed(5)
    train, test = load(data / "heard", "train"), load(data / "heard", "test")
    rest = [l for l in train if l not in SHARE]
    share = {l: SHARE.get(l) or (1 - sum(SHARE.values())) / len(rest) for l in train}
    counts = {l: round(size * s) for l, s in share.items()}
    net = Net(width).to(GPU)
    print(
        "weights",
        sum(p.numel() for p in net.parameters()),
        "hours",
        {l: round(len(s[1]) / 360000, 1) for l, s in train.items()},
        "a batch has",
        counts,
        flush=True,
    )
    o = torch.optim.AdamW(net.parameters(), 3e-3, weight_decay=1e-4)
    plan = torch.optim.lr_scheduler.OneCycleLR(o, 4e-3, steps)
    count = torch.ones(len(NAMES), device=GPU)
    count[0] = QUIET
    start = time.time()
    for k in range(steps):
        some = [
            batch(train[l], train[l][2][torch.randint(len(train[l][2]), (n,), device=GPU)], True)
            for l, n in counts.items()
        ]
        x, y = torch.cat([a for a, _ in some]), torch.cat([b for _, b in some])
        loss = F.cross_entropy(net(x), y, ignore_index=UNKNOWN, label_smoothing=0.05, weight=count)
        o.zero_grad()
        loss.backward()
        o.step()
        plan.step()
        if k % 5000 == 4999:
            print(k + 1, round(loss.item(), 3), round(time.time() - start), "s", check(net, test), flush=True)
    Path(to).write_bytes(pack(net))


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2], *map(int, sys.argv[3:]))
