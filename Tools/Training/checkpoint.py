"""Rehydrate exactly the shipped C++ constants as PyTorch tensors; no pickle or network access."""

import re
from pathlib import Path
import torch
from train import PP, network, test

if __name__ == "__main__":
    weights = (PP / "AFNetwork.inl").read_text()
    net = network()
    with torch.no_grad():
        for i, layer in enumerate(net[::2]):
            for k, t in [("W", layer.weight), ("B", layer.bias)]:
                field = re.search(rf"float {k}{i}\[\d+\]\s*=\s*\{{(.*?)\}};", weights, re.S)
                assert field
                arr = [float(v.strip().removesuffix("f")) for v in field.group(1).split(",") if v.strip()]
                assert len(arr) == t.numel()
                t.copy_(torch.tensor(arr).reshape(t.shape))
    test(net.eval())
