"""python label.py DATA RECOGNISER    writes DATA/heard/*.npz: bands and mouth shapes for every recording"""

import itertools
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import Pool
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # many small sums, better one per process
import clips
import numpy as np
import torch
from sounds import HOP, UNKNOWN, features, ipa
from teacher import Fit, Teacher, english

# A Dutch s is drawn back so far that the recogniser often writes sh, which would round the lips.
MEANT = {"nl": {"ʃ": "s"}}
HOURS = {"mls-9_hours": 9, "mls-1_hours": 1, "mls-dev": 3, "mls-test": 1.5, "fleurs-train": 6.5, "fleurs-test": 1}


def sources(data):
    for l in clips.FLEURS:
        for split in ("train", "test"):
            yield f"fleurs-{split}", l, lambda l=l, s=split: clips.fleurs(data, l, s)
        if l in clips.MLS:
            for split in ("9_hours", "1_hours", "dev", "test"):
                yield f"mls-{split}", l, lambda l=l, s=split: clips.mls(data, l, s)


def spread(source, hours):
    """Recordings from the whole of a source, a fair share of each speaker, up to a number of hours."""
    per = {}
    for name, who, text, raw in source:
        per.setdefault(who, []).append((name, who, text, raw))
    for i, v in enumerate(per.values()):
        np.random.RandomState(i).shuffle(v)
    left = hours * 3600
    with ThreadPoolExecutor(8) as pool:
        turn = (c for row in itertools.zip_longest(*per.values()) for c in row if c)
        while left > 0 and (some := list(itertools.islice(turn, 64))):
            for c, x in zip(some, pool.map(lambda c: clips.decode(c[3]), some)):
                if 16000 < len(x) < 25 * 16000 and left > 0 and np.abs(x).max() > 1e-3:
                    left -= len(x) / 16000
                    yield c[0], c[1], c[2], x


def groups(it, seconds=100, ahead=256):
    """Recordings of like length together."""
    it = iter(it)
    while some := list(itertools.islice(it, ahead)):
        some.sort(key=lambda c: len(c[3]))
        now = []
        for c in some:
            if now and len(c[3]) * (len(now) + 1) > seconds * 16000:
                yield now
                now = []
            now.append(c)
        yield now


def endless(pool, seconds=100):
    while True:
        np.random.shuffle(pool)
        for g in groups(((None, None, y, x) for x, y in pool), seconds):
            yield [c[3] for c in g], [c[2] for c in g]


def faster(x, y, by):
    """Played faster or slower, which also stands in for shorter and longer throats."""
    z = np.interp(np.arange(0, len(x) - 1, by), np.arange(len(x)), x).astype("f4")
    f = features(z)
    k = np.minimum((np.arange(len(f)) * by + 0.5).astype(int), len(y) - 1)
    return f, y[k]


def lay(job):
    """The labels of one recording, and unless `by` is 1 those of a faster or slower copy."""
    who, name, x, f, p, spikes, fit, lips, by = job
    y = fit.align(p, spikes, lips)
    return [(who, name, f, y)] + ([] if by == 1 else [(who, name, *faster(x, y, by))])


def main(data, recogniser):
    crew = Pool(5)  # before the graphics card is touched
    torch.set_num_threads(2)
    torch.manual_seed(5)
    np.random.seed(5)
    out = data / "heard"
    out.mkdir(exist_ok=True)
    t = Teacher(recogniser)
    libri = list(clips.libri(data))
    held = clips.held([c[1] for c in libri])
    with ThreadPoolExecutor(8) as pool:
        sound = list(pool.map(lambda c: clips.decode(c[4]), libri))
    known = [english(c[3], len(x) // HOP) for c, x in zip(libri, sound)]
    train = [(x, y) for c, x, y in zip(libri, sound, known) if c[1] not in held and len(x) < 25 * 16000]

    def agreement():
        good = total = 0
        test = [(None, None, y, x) for c, x, y in zip(libri, sound, known) if c[1] in held and len(x) < 25 * 16000][::4]
        for g in groups(test):
            for c, (f, p, _) in zip(g, t.hear([c[3] for c in g])):
                y = c[2][: len(f)]
                good += ((p.argmax(1)[: len(y)] == y) & (y != UNKNOWN)).sum()
                total += (y != UNKNOWN).sum()
        return round(good / total, 3)

    saved = out / "teacher.pt"
    if saved.exists():
        s = torch.load(saved, weights_only=False)
        t.head.load_state_dict(s["head"])
        fit = s["fit"]
        t.head.eval()
    else:
        t.learn(endless(train), 1400)
        print("English only: right on held-out English", agreement(), flush=True)
        some = []
        fit = Fit()
        for kind, l, source in sources(data):
            if kind in ("fleurs-train", "mls-9_hours"):
                for g in groups(spread(source(), 1.0)):
                    for c, (f, p, spikes) in zip(g, t.hear([c[3] for c in g])):
                        fit.add(p, spikes)
                        some.append((l, c[3], p.astype("f2"), spikes))
        fit.done()
        more = [(x, fit.align(p.astype("f4"), s, t.lips)) for _, x, p, s in some]
        print("other languages", len(more), "recordings", flush=True)
        t.learn(endless(train + more), 2600)
        print("all languages: right on held-out English", agreement(), flush=True)
        fit = Fit()
        for g in groups((None, None, None, x) for _, x, _, _ in some):
            for f, p, spikes in t.hear([c[3] for c in g]):
                fit.add(p, spikes)
        fit.done()
        torch.save({"head": t.head.state_dict(), "fit": fit}, saved)

    def save(name, rows):
        F, Y, S, N, E = [], [], [], [], [0]
        for who, clip, f, y in rows:
            F.append(f.astype("f2"))
            Y.append(y)
            S.append(who)
            N.append(clip)
            E.append(E[-1] + len(f))
        Y = np.concatenate(Y)
        np.savez(out / name, F=np.concatenate(F), Y=Y, S=np.array(S), N=np.array(N), E=np.array(E))
        print(
            name,
            round(E[-1] / 360000, 1),
            "hours",
            len(set(S)),
            "speakers,",
            round((Y == UNKNOWN).mean(), 3),
            "unsure",
            flush=True,
        )

    r = np.random.RandomState(7)
    speed = lambda: r.uniform(0.80, 0.93) if r.rand() < 0.5 else r.uniform(1.07, 1.2)
    for test in (False, True):
        if (out / f"en-libri-{'test' if test else 'train'}.npz").exists():
            continue
        rows = []
        for c, x, y in zip(libri, sound, known):
            if (c[1] in held) == test:
                f = features(x)
                rows.append((c[1], c[0], f, y))
                if not test:
                    rows.append((c[1], c[0], *faster(x, y, speed())))
        save("en-libri-" + ("test" if test else "train"), rows)
    sound.clear()
    train.clear()
    for kind, l, source in sources(data):
        if (out / f"{l}-{kind}.npz").exists():
            continue
        rows, waiting = [], []
        lips = t.lips | {t.vocab[a]: ipa(b) for a, b in MEANT.get(l, {}).items()}
        for g in groups(spread(source(), HOURS[kind])):
            jobs = [
                (c[1], c[0], c[3], f, p, spikes, fit, lips, 1 if kind.endswith("test") else speed())
                for c, (f, p, spikes) in zip(g, t.hear([c[3] for c in g]))
            ]
            waiting.append(crew.map_async(lay, jobs))
            while len(waiting) > 6:
                rows += itertools.chain(*waiting.pop(0).get())
        for w in waiting:
            rows += itertools.chain(*w.get())
        save(f"{l}-{kind}", rows)


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
