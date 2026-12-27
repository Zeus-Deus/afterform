"""Speech to learn from. Every source allows a trained network to be shipped with credit: see README.md.

python clips.py DATA    fetches about 27 GB
"""

import csv
import io
import re
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import numpy as np

MLS = {
    "nl": "dutch",
    "fr": "french",
    "de": "german",
    "es": "spanish",
    "it": "italian",
    "pt": "portuguese",
    "pl": "polish",
}
FLEURS = {
    "nl": "nl_nl",
    "fr": "fr_fr",
    "de": "de_de",
    "es": "es_419",
    "it": "it_it",
    "pt": "pt_br",
    "pl": "pl_pl",
    "ja": "ja_jp",
    "zh": "cmn_hans_cn",
    "hi": "hi_in",
    "ar": "ar_eg",
    "ru": "ru_ru",
}
HUB = "https://huggingface.co/datasets/"
HELD = 20  # LibriSpeech speakers kept out of training


def fetch(data):
    want = {}
    for l in MLS.values():
        for s in ("test", "dev", "1_hours", "9_hours"):
            want[f"mls/{l}-{s}.parquet"] = (
                f"{HUB}facebook/multilingual_librispeech/resolve/"
                f"2e83e61823b4c47dcbcb1980bb88601274127609/{l}/{s}-00000-of-00001.parquet"
            )
    for l in FLEURS.values():
        for s in ("test", "dev", "train"):
            base = f"{HUB}google/fleurs/resolve/70bb2e84b976b7e960aa89f1c648e09c59f894dd/data/{l}"
            want[f"fleurs/{l}-{s}.tsv"] = f"{base}/{s}.tsv"
            want[f"fleurs/{l}-{s}.tar.gz"] = f"{base}/audio/{s}.tar.gz"
    for s in ("dev-clean", "dev-other", "test-clean", "test-other"):
        want[f"{s}.tar.gz"] = f"https://www.openslr.org/resources/12/{s}.tar.gz"
    want["al.zip"] = "https://zenodo.org/records/2619474/files/librispeech_alignments.zip"
    for name, url in want.items():
        to = data / name
        if not to.exists():
            to.parent.mkdir(parents=True, exist_ok=True)
            part = to.with_suffix(to.suffix + ".part")
            subprocess.run(["curl", "-fL", "--retry", "8", "-C", "-", "-o", part, url], check=True)
            part.rename(to)
            if name.endswith(".tar.gz") and "/" not in name:
                with tarfile.open(to) as t:
                    t.extractall(data, filter="data")


def decode(raw):
    import soundfile as sf

    x, rate = sf.read(io.BytesIO(raw), dtype="float32")
    x = x if x.ndim == 1 else x.mean(1)
    if rate != 16000:
        from scipy.signal import resample_poly

        x = resample_poly(x, 16000, rate).astype("f4")
    return x


def mls(data, language, split):
    """(name, speaker, text, bytes)"""
    import pyarrow.parquet as pq

    for batch in pq.ParquetFile(data / f"mls/{MLS[language]}-{split}.parquet").iter_batches(64):
        for r in batch.to_pylist():
            yield f"mls-{language}-{r['id']}", str(r["speaker_id"]), r["transcript"], r["audio"]["bytes"]


def fleurs(data, language, split):
    """The recordings do not say who speaks; its authors keep the speakers of each split apart."""
    name = FLEURS[language]
    text = {
        r[1]: r[3]
        for r in csv.reader(
            open(data / f"fleurs/{name}-{split}.tsv", encoding="utf8"), delimiter="\t", quoting=csv.QUOTE_NONE
        )
    }
    with tarfile.open(data / f"fleurs/{name}-{split}.tar.gz", "r|gz") as t:
        for m in t:
            n = m.name.split("/")[-1]
            if n in text:
                yield f"fleurs-{language}-{n[:-4]}", "", text[n], t.extractfile(m).read()


def libri(data):
    """(name, speaker, words with times, sounds with times, bytes)"""
    z = zipfile.ZipFile(data / "al.zip")
    tier = lambda t: [
        (float(a), float(b), s) for a, b, s in re.findall(r'xmin = ([\d.]+)\s+xmax = ([\d.]+)\s+text = "([^"]*)"', t)
    ]
    for p in sorted((data / "LibriSpeech").glob("*/*/*/*.flac")):
        k = "/".join(p.parts[-4:])[:-5]
        try:
            t = z.read(k + ".TextGrid").decode()
        except KeyError:
            continue
        w, s = t.index('"words"'), t.index('"phones"')
        yield k, k.split("/")[1], tier(t[w:s]), tier(t[s:]), p.read_bytes()


def held(speakers):
    """The LibriSpeech speakers that are only used for measuring."""
    s = np.unique(np.array([int(x) for x in speakers]))
    np.random.RandomState(5).shuffle(s)
    return {str(x) for x in s[:HELD]}


if __name__ == "__main__":
    fetch(Path(sys.argv[1]))
