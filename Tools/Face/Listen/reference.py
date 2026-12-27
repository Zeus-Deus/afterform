"""Word and sound times from someone else, to measure against. They are never used for learning.

python reference.py DATA             writes DATA/check/LANGUAGE/SPEAKER/*.wav and .lab from recordings of held-out speakers
mfa align DATA/check/fr french_mfa french_mfa DATA/check/fr-times --g2p_model_path french_mfa --clean
                                     the Montreal Forced Aligner (MIT), once for each language
python reference.py DATA listen      asks Whisper (MIT, pip install faster-whisper) for word times too, to find the
                                     words where the aligner itself lost its way
"""

import difflib
import json
import re
import sys
from pathlib import Path

import clips
import numpy as np
from sounds import HOP, LIP, RATE, UNKNOWN, ipa


def cut(data, mls=300, fleurs=100):
    import soundfile as sf
    from label import spread

    for l in clips.MLS:
        for source, most in ((clips.mls, mls), (clips.fleurs, fleurs)):
            n = 0
            for name, who, text, x in spread(source(data, l, "test"), 5):
                if n == most or re.search(r"\d", text) or len(x) > 20 * RATE:
                    continue
                to = data / "check" / l / (f"mls{who}" if who else f"fleurs{n:03}")
                to.mkdir(parents=True, exist_ok=True)
                sf.write(to / f"{name}.wav", x, RATE, subtype="PCM_16")
                (to / f"{name}.lab").write_text(text, encoding="utf8")
                n += 1
                if n == most:
                    break
            print(l, source.__name__, n, flush=True)


def tiers(path):
    """(words, sounds), each a list of (start, end, name)"""
    t = path.read_text(encoding="utf8")
    out = []
    for part in t.split("item [")[2:4]:
        out.append(
            [
                (float(a), float(b), s)
                for a, b, s in re.findall(r'xmin = ([\d.]+)\s+xmax = ([\d.]+)\s+text = "([^"]*)"', part)
            ]
        )
    return out


def shapes(sounds, frames):
    """Sounds in phonetic letters as a mouth shape for every 10 ms."""
    y = np.full(frames, UNKNOWN, "u1")
    t = np.arange(frames) * HOP / RATE
    for a, b, s in sounds:
        lips = [LIP["Rest"]] if s in ("", "sil", "sp") else ipa(s) if s != "spn" else []
        edge = np.linspace(a, b, len(lips) + 1)
        for i, l in enumerate(lips):
            y[(t >= edge[i]) & (t < edge[i + 1])] = l
    return y


def listen(data):
    import soundfile as sf
    from faster_whisper import WhisperModel

    model = WhisperModel("medium")
    for l in clips.MLS:
        out = {}
        for p in sorted((data / "check" / l).glob("*/*.wav")):
            found, _ = model.transcribe(sf.read(p, dtype="float32")[0], language=l, word_timestamps=True, beam_size=1)
            out[p.stem] = [(round(w.start, 2), round(w.end, 2), w.word.strip()) for s in found for w in s.words]
        (data / f"check/{l}-whisper.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf8")


def plain(word):
    return re.sub(r"[\W_]", "", word).lower()


def agreed(times, other):
    """The words that two unrelated programs put at about the same moment, from two lists of (start, end, word).
    Whisper is only right to a tenth of a second or so, which is enough to notice an aligner that got lost."""
    a, b = ([(x, plain(x[2])) for x in t if plain(x[2])] for t in (times, other))
    same = difflib.SequenceMatcher(None, [w for _, w in a], [w for _, w in b], False).get_matching_blocks()
    return {a[m.a + i][0][0] for m in same for i in range(m.size) if abs(a[m.a + i][0][0] - b[m.b + i][0][0]) < 0.2}


if __name__ == "__main__":
    (listen if sys.argv[2:] == ["listen"] else cut)(Path(sys.argv[1]))
