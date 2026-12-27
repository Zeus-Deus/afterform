"""Finds when each sound is spoken, in any language, for the small network to learn from.

A large open recogniser (facebook/wav2vec2-xlsr-53-espeak-cv-ft, Apache 2.0) writes down which sounds it hears, but
it marks each with a single spike and says nothing about where it starts or ends. So a second, small part is
trained on top of it to name the mouth shape of every 10 ms. It first learns that from English, whose sounds have
known times, then lays the recognised sounds of the other languages over the recording, and learns again from those.
"""

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from sounds import HOP, LIP, UNKNOWN, features, ipa

LAYERS = (8, 14, 20, 24)
GPU = "cuda"


class Head(nn.Module):
    def __init__(self, width=256):
        super().__init__()
        self.norm = nn.ModuleList(nn.LayerNorm(1024) for _ in LAYERS)
        self.down = nn.ModuleList(nn.Linear(1024, width) for _ in LAYERS)
        self.sound = nn.Conv1d(26, width, 5, padding=2)
        self.mix = nn.ModuleList(nn.Conv1d(width, width, 5, padding=2) for _ in range(3))
        self.rest = nn.ModuleList(nn.LayerNorm(width) for _ in range(3))
        self.out = nn.Linear(width, 16)

    def forward(self, hidden, mel):
        x = sum(d(n(h)) for d, n, h in zip(self.down, self.norm, hidden))
        # The recogniser steps by 20 ms and its first step is centred on 12.5 ms.
        k = torch.arange(mel.shape[1], device=x.device)
        at = ((k - 1.25) / 2).clamp(0, x.shape[1] - 1.001)
        i = at.long()
        w = (at - i)[None, :, None]
        x = x[:, i] * (1 - w) + x[:, i + 1] * w + self.sound(mel.transpose(1, 2)).transpose(1, 2)
        for c, n in zip(self.mix, self.rest):
            x = x + F.dropout(F.gelu(c(n(x).transpose(1, 2)).transpose(1, 2)), 0.1, self.training)
        return self.out(x)


class Teacher:
    def __init__(self, folder):
        import json

        from transformers import Wav2Vec2ForCTC

        self.net = (
            Wav2Vec2ForCTC.from_pretrained(folder, dtype=torch.float16, attn_implementation="sdpa").to(GPU).eval()
        )
        self.vocab = json.load(open(f"{folder}/vocab.json", encoding="utf8"))
        self.lips = {i: ipa(s) for s, i in self.vocab.items() if i > 3}
        self.head = Head().to(GPU)

    def hidden(self, sounds):
        """Bare recordings in; what the recogniser makes of them, as deep layers, sounds and bands, out."""
        n = [len(x) for x in sounds]
        x = torch.zeros(len(n), max(max(n), 1600))
        mask = torch.zeros_like(x, dtype=torch.long)
        for i, s in enumerate(sounds):
            s = torch.from_numpy(s)
            x[i, : n[i]] = (s - s.mean()) / (s.var() + 1e-7).sqrt()
            mask[i, : n[i]] = 1
        with torch.no_grad():
            r = self.net(x.to(GPU).half(), attention_mask=mask.to(GPU), output_hidden_states=True)
        mel = [features(s) for s in sounds]
        frames = [len(m) for m in mel]
        m = torch.full((len(n), max(frames), 26), -3.0)
        for i, f in enumerate(mel):
            top = np.log(np.exp(f).mean(1).max())
            m[i, : len(f)] = torch.from_numpy(((f - top + 5) / 4).clip(-3, 3))
        return [r.hidden_states[k].float() for k in LAYERS], r.logits, m.to(GPU), mel

    def learn(self, batches, steps, rate=1e-3):
        """`batches` gives (recordings, a mouth shape for every 10 ms of each)."""
        o = torch.optim.AdamW(self.head.parameters(), rate, weight_decay=1e-2)
        plan = torch.optim.lr_scheduler.OneCycleLR(o, rate, steps)
        self.head.train()
        seen = right = 0
        for k in range(steps):
            sounds, labels = next(batches)
            h, _, m, _ = self.hidden(sounds)
            y = torch.full(m.shape[:2], UNKNOWN)
            for i, l in enumerate(labels):
                y[i, : len(l)] = torch.from_numpy(l.astype("i8"))[: y.shape[1]]
            y = y.to(GPU)
            p = self.head(h, m)
            loss = F.cross_entropy(p.transpose(1, 2), y, ignore_index=UNKNOWN, label_smoothing=0.03)
            o.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(self.head.parameters(), 1.0)
            o.step()
            plan.step()
            seen += (y != UNKNOWN).sum().item()
            right += ((p.argmax(2) == y) & (y != UNKNOWN)).sum().item()
            if k % 200 == 199:
                print("  step", k + 1, "agrees with", round(right / seen, 3), flush=True)
                seen = right = 0
        self.head.eval()

    def hear(self, sounds):
        """For each recording: bands, chance of each mouth shape per 10 ms, and the recognised sounds with the 10 ms
        at which the recogniser was surest of them."""
        h, logits, m, mel = self.hidden(sounds)
        with torch.no_grad():
            p = self.head(h, m).softmax(2).cpu().numpy()
        best = logits.float().softmax(2).max(2)
        sure, name = best.values.cpu().numpy(), best.indices.cpu().numpy()
        out = []
        for i, f in enumerate(mel):
            n = min(name.shape[1], max(1, (len(sounds[i]) - 80) // 320))
            spikes, last = [], 0
            for t in range(n):
                s = int(name[i, t])
                if s > 3 and self.lips[s]:
                    if s == last:
                        if sure[i, t] > spikes[-1][2]:
                            spikes[-1] = (s, 2 * t + 1, sure[i, t])
                    else:
                        spikes.append((s, 2 * t + 1, sure[i, t]))
                last = s
            out.append((f, p[i, : len(f)], [(s, min(t, len(f) - 1)) for s, t, _ in spikes]))
        return out


class Fit:
    """How each recognised sound looks to the head. Found from the recordings, so that the French u is allowed to look
    like whatever it looks like."""

    def __init__(self, count=400):
        self.sum = np.full((count, 16), 0.02)
        self.usual = np.ones(16)

    def add(self, p, spikes):
        self.usual += p.sum(0)
        for s, t in spikes:
            self.sum[s] += p[t]

    def done(self):
        w = self.sum.copy()
        w[:, 0] *= 0.1  # a sound is not silence
        self.log = w / w.sum(1, keepdims=True)
        self.prior = self.usual / self.usual.sum()

    def align(self, p, spikes, lips):
        """The most likely stretch of time for every sound, with silence wherever it was silent."""
        T, N = len(p), len(spikes)
        label = np.full(T, UNKNOWN, "u1")
        if N == 0:
            return label
        q = p / np.sqrt(self.prior)  # rare shapes deserve a chance
        score = np.log(q @ self.log[[s for s, _ in spikes]].T + 1e-4)
        rest = np.log(q[:, 0] + 1e-4)
        # A sound may not run past the moment its neighbour was clearly heard.
        t = np.arange(T)[:, None]
        at = np.array([a for _, a in spikes])
        before, after = np.concatenate([[-99], at[:-1]]), np.concatenate([at[1:], [T + 99]])
        score -= 6 * ((t < before + 1) | (t > after))
        # Three states per sound: its first 10 ms, the rest of it, and the silence that may follow.
        far = -1e9
        first, on, quiet = np.full(N + 1, far), np.full(N + 1, far), np.full(N + 1, far)
        quiet[0] = 0
        back = np.zeros((T, 3, N + 1), "i1")
        s0 = np.concatenate([np.full((T, 1), far), score], 1)
        for k in range(T):
            come = np.stack([np.concatenate([[far], on[:-1] - 0.1]), np.concatenate([[far], quiet[:-1] - 0.1])])
            b0 = come.argmax(0)
            n0 = come.max(0) + s0[k]
            stay = np.stack([first, on])
            b1 = stay.argmax(0)
            n1 = stay.max(0) + s0[k]
            hush = np.stack([on - 2.5, quiet])
            b2 = hush.argmax(0)
            n2 = hush.max(0) + rest[k]
            first, on, quiet = n0, n1, n2
            back[k] = b0, b1, b2
        state, n = (1, N) if on[N] > quiet[N] else (2, N)
        if max(on[N], quiet[N]) < far / 2:
            return label
        own = np.zeros(T, int)
        for k in range(T - 1, -1, -1):
            own[k] = n if state < 2 else 0
            b = back[k, state, n]
            if state == 0:
                state, n = (1 if b == 0 else 2), n - 1
            elif state == 1:
                state = 0 if b == 0 else 1
            else:
                state = 1 if b == 0 else 2
        label[own == 0] = 0
        for i, (s, _) in enumerate(spikes):
            where = np.flatnonzero(own == i + 1)
            for part, l in zip(np.array_split(where, len(lips[s])), lips[s]):
                label[part] = l
        # Say nothing where the head is sure it is something else.
        off = np.where(
            own > 0, np.take_along_axis(np.concatenate([rest[:, None], score], 1), own[:, None], 1)[:, 0], rest
        )
        label[off < np.log(0.03)] = UNKNOWN
        return label


def english(tier, frames):
    """The LibriSpeech Alignments as mouth shapes."""
    from sounds import ARPABET

    label = np.full(frames, UNKNOWN, "u1")
    t = np.arange(frames) * HOP / 16000
    for a, b, s in tier:
        s = s.rstrip("012")
        lips = [LIP["Rest"]] if s in ("", "sil", "sp") else ARPABET.get(s)
        if lips:
            edge = np.linspace(a, b, len(lips) + 1)
            for i, l in enumerate(lips):
                label[(t >= edge[i]) & (t < edge[i + 1])] = l
    return label
