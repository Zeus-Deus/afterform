"""python measure.py DATA LINE Lips.aff [other.aff ...]

DATA    as clips.py, label.py and reference.py left it
LINE    line.cpp, compiled
Prints how often each network hears the right mouth shape without text, and how far word starts are off with text.
All times it is compared with were made by machine, except those of the IFA corpus, which people placed by hand.
"""

import json
import subprocess
import sys
from pathlib import Path

import clips
import numpy as np
import torch
from reference import agreed, plain, shapes, tiers
from sounds import HOP, LIP, RATE, UNKNOWN, features
from train import AHEAD, unpack

# Dutch sounds as the IFA corpus writes them.
IFA = {
    c: [LIP[v]]
    for k, v in {
        "pbm": "Closed",
        "fvw": "Tuck",
        "tdnlrJ": "Ridge",
        "sz": "Hiss",
        "SZ": "Hush",
        "kgxGNh": "Back",
        "aA": "Ah",
        "eEI": "Eh",
        "ij": "Ee",
        "oO": "Oh",
        "uy2": "Oo",
        "@Y": "Uh",
    }.items()
    for c in k
}
IFA |= {"E+": [LIP["Eh"], LIP["Ee"]], "9+": [LIP["Ah"], LIP["Oo"]], "O+": [LIP["Ah"], LIP["Oo"]]}


def heard(net, f):
    """The likeliest mouth shape per 10 ms, as the game would hear it."""
    f = torch.from_numpy(f.astype("f4"))
    # As Listener does: against the loudest moment so far.
    top = f.exp().mean(1).cummax(0)[0].clamp_min(1e-4).log()
    x = ((f - top[:, None] + 5) / 4).clamp(-3, 3)
    with torch.no_grad():
        return net(x.T[None])[0].argmax(0).numpy()


def score(p, y):
    """Right, counted, right while speaking, counted while speaking"""
    n = min(len(p) - AHEAD, len(y))
    p, y = p[AHEAD : AHEAD + n], y[:n]
    known, voice = y != UNKNOWN, (y != UNKNOWN) & (y != 0)
    return np.array([((p == y) & known).sum(), known.sum(), ((p == y) & voice).sum(), voice.sum()])


def frames(nets, recordings):
    r = np.zeros((len(nets), 4))
    for f, y in recordings:
        for i, n in enumerate(nets):
            r[i] += score(heard(n, f), y)
    return ["%.1f%% (speaking %.1f%%)" % (100 * a / b, 100 * c / d) for a, b, c, d in r]


def words(line, language, net, items, folder):
    """items: (sound, text, [(start, word, whether to count it)]). Seconds off for every word that both sides split alike."""
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, (x, text, _) in enumerate(items):
        x.astype("<f4").tofile(folder / f"{i}.f32")
        rows.append(f"{folder / f'{i}.f32'}\t{text}")
    out = subprocess.run(
        [line, "align", language, net], input="\n".join(rows) + "\n", capture_output=True, text=True, check=True
    )
    off, failed = [], 0
    for row, (_, _, ref) in zip(out.stdout.splitlines(), items):
        _, ok, *mine = row.split("\t")
        if ok != "1":
            failed += 1
            continue
        # Letters since the start of the sentence say which word is which, however either side splits them.
        at = {}
        k = 0
        for start, w, sure in ref:
            if sure:
                at[k] = start
            k += len(plain(w))
        k = 0
        for w in mine:
            w, start, _, _ = w.rsplit("|", 3)
            if k in at and float(start) >= 0:
                off.append(float(start) - at[k])
            k += len(plain(w))
    e = np.abs(off)
    return (
        "%5d words, half within %2.0f ms, %.1f%% within 50 ms, %.1f%% within 100 ms, %.1f%% off by more than 250 ms%s"
        % (
            len(e),
            1000 * np.median(e),
            100 * (e <= 0.05).mean(),
            100 * (e <= 0.1).mean(),
            100 * (e > 0.25).mean(),
            f", {failed} not placed" if failed else "",
        )
    )


def machine(data, language, kind):
    """What the Montreal Forced Aligner made of recordings in DATA/check: (sound, text, words, sounds, starts of the
    words that Whisper puts at the same moment)"""
    import soundfile as sf

    second = data / f"check/{language}-whisper.json"
    second = json.loads(second.read_text(encoding="utf8")) if second.exists() else None
    for p in sorted((data / f"check/{language}-times").glob(f"{kind}*/*.TextGrid")):
        wav = data / "check" / language / p.parent.name / (p.stem + ".wav")
        w, s = tiers(p)
        if any(x[2] in ("spn", "<unk>") for x in w + s):
            continue
        sure = agreed(w, second[p.stem]) if second else {a for a, _, _ in w}
        yield sf.read(wav, dtype="float32")[0], wav.with_suffix(".lab").read_text(encoding="utf8"), w, s, sure


def english(data):
    everyone = list(clips.libri(data))
    held = clips.held([c[1] for c in everyone])
    count = {}
    for name, who, w, s, raw in everyone:
        if who in held and count.get(who, 0) < 12:
            count[who] = count.get(who, 0) + 1
            w = [x for x in w if x[2]]
            if not any(x[2] == "<unk>" for x in w):
                yield clips.decode(raw), " ".join(x[2] for x in w), w, s, {a for a, _, _ in w}


def by_hand(data):
    """The IFA corpus: Dutch, segmented by people. (sound, mouth shape per 10 ms, [start of each word, word])"""
    import soundfile as sf
    from scipy.signal import resample_poly

    for p in sorted((data / "ifa").glob("*.phoneme")):
        rows = {}
        for part in p.read_text(encoding="latin1").split('"IntervalTier"\n')[1:]:
            t = part.split("\n")
            rows[t[0]] = [
                (float(t[i]), float(t[i + 1]), t[i + 2].strip('"').split("__")[0].replace("''", "'"))
                for i in range(4, 4 + 3 * int(t[3]), 3)
            ]
        x, rate = sf.read(next((data / "ifa").glob(p.name.split("_")[0] + "_hm.*")), dtype="float32")
        x = resample_poly(x, RATE, int(rate)).astype("f4")
        y = np.full(len(x) // HOP, UNKNOWN, "u1")
        at = np.arange(len(y)) * HOP / RATE
        for a, b, s in rows['"PHONEMES"']:
            lips = [0] if s[:1] in "*#" else IFA.get(s[:2]) or IFA.get(s[:1], [])
            edge = np.linspace(a, b, len(lips) + 1)
            for i, l in enumerate(lips):
                y[(at >= edge[i]) & (at < edge[i + 1])] = l
        yield x, y, [(a, s) for a, _, s in rows['"WORDS"'] if s.strip("*#")]


def main(data, line, *files):
    nets = [unpack(Path(f).read_bytes()) for f in files]
    print("Right mouth shape, sound alone, against the labels of label.py")
    for p in sorted((data / "heard").glob("*-test.npz")):
        d = np.load(p)
        F, Y, E = d["F"], d["Y"], d["E"]
        print(f"  {p.stem:16}", *frames(nets, ((F[a:b], Y[a:b]) for a, b in zip(E[:-1], E[1:]))), sep="  ", flush=True)
    print("The same against the Montreal Forced Aligner")
    for l in clips.MLS:
        items = [(features(x), shapes(s, len(x) // HOP)) for x, _, _, s, _ in machine(data, l, "")]
        if items:
            print(f"  {l:16}", *frames(nets, items), sep="  ", flush=True)
    hand = list(by_hand(data))
    if hand:
        print("  nl, by hand     ", *frames(nets, [(features(x), y) for x, y, _ in hand]), sep="  ", flush=True)
    print("Start of words with the text known")
    sets = [("en", "books", list(english(data)))]
    for l in clips.MLS:
        sets += [(l, "books", list(machine(data, l, "mls"))), (l, "sentences", list(machine(data, l, "fleurs")))]
    spoken = lambda w, sure: [(a, s, a in sure) for a, _, s in w if s and s != "sil"]
    sets = [(l, kind, [(x, text, spoken(w, sure)) for x, text, w, _, sure in items]) for l, kind, items in sets]
    # Words that broke off carry a star there.
    sets.append(
        (
            "nl",
            "by hand",
            [
                (x, " ".join(s for _, s in w), [(a, s, True) for a, s in w])
                for x, _, w in hand
                if w and not any("*" in s for _, s in w)
            ],
        )
    )
    for l, kind, rows in sets:
        for f in files:
            if rows:
                print(f"  {l} {kind:9} {Path(f).stem:8}", words(line, l, f, rows, data / "check/sound"), flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), *sys.argv[2:])
