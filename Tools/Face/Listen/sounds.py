"""What AFHear.h computes from sound, and which of its 16 mouth shapes every speech sound belongs to."""

import re
import unicodedata

import numpy as np

RATE, HOP, WINDOW, SIZE, BANDS = 16000, 160, 400, 512, 26
NAMES = "Rest Closed Tuck Tongue Ridge Hiss Hush Back Glide Curl Ah Eh Ee Oh Oo Uh".split()
LIP = {n: i for i, n in enumerate(NAMES)}
UNKNOWN = 255


def bank():
    mel = lambda f: 1127 * np.log(1 + f / 700)
    e = 700 * (np.exp(np.linspace(mel(80), mel(7600), BANDS + 2) / 1127) - 1)
    f = np.arange(SIZE // 2 + 1) * RATE / SIZE
    return np.stack(
        [
            np.clip(np.minimum((f - e[i]) / (e[i + 1] - e[i]), (e[i + 2] - f) / (e[i + 2] - e[i + 1])), 0, None)
            for i in range(BANDS)
        ]
    ).astype("f4")


BANK = bank()
SHAPE = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(WINDOW) / WINDOW)).astype("f4")


def features(x):
    """Log energy per band, 100 a second. Frame k is centred on sample k * HOP."""
    x = np.pad(x, (WINDOW // 2 + 1, WINDOW))
    n = (len(x) - 1 - WINDOW - WINDOW // 2) // HOP
    i = np.arange(n)[:, None] * HOP + np.arange(WINDOW) + 1
    y = (x[i] - 0.97 * x[i - 1]) * SHAPE
    return np.log((np.abs(np.fft.rfft(y, SIZE)) ** 2) @ BANK.T + 1e-6).astype("f4")


def lips(names):
    return [LIP[n] for n in names.split()]


ARPABET = {
    s: lips(v)
    for k, v in {
        "M B P": "Closed",
        "F V": "Tuck",
        "TH DH": "Tongue",
        "T D N L": "Ridge",
        "S Z": "Hiss",
        "SH ZH CH JH": "Hush",
        "K G NG HH": "Back",
        "W": "Glide",
        "Y IY": "Ee",
        "R ER": "Curl",
        "AA AE": "Ah",
        "AH": "Uh",
        "EH IH": "Eh",
        "AO": "Oh",
        "UW UH": "Oo",
        "AY": "Ah Ee",
        "EY": "Eh Ee",
        "OW": "Oh Oo",
        "AW": "Ah Oo",
        "OY": "Oh Ee",
    }.items()
    for s in k.split()
}

# One letter of the International Phonetic Alphabet at a time. A rolled or tapped r is a tongue tip sound and a
# French or German r sits in the throat: neither rounds the lips the way an English r does.
IPA = {
    c: LIP[v]
    for k, v in {
        "mbpβɸɓ": "Closed",
        "fvʋɱ": "Tuck",
        "θð": "Tongue",
        "tdnlrɾɲʎɳʈɖɽɭɫɬɟ": "Ridge",
        "sz": "Hiss",
        "ʃʒɕʑʂʐ": "Hush",
        "kgɡŋxɣhɦqχħʕʁɴçʝcʀ": "Back",
        "wɥ": "Glide",
        "ɹɻɚɝ": "Curl",
        "aɑæä": "Ah",
        "eɛɪɨᵻ": "Eh",
        "ij": "Ee",
        "oɔɒœ": "Oh",
        "uʊyøʉ": "Oo",
        "əɐʌɜɯɤɘʏɵ": "Uh",
    }.items()
    for c in k
}


def ipa(token):
    """The mouth shapes of one transcribed sound, which may be a diphthong or carry tone and length marks."""
    if token in ("ɜː", "ɜ"):
        return [LIP["Curl"]]
    if token in ("i.", "i̪") or re.fullmatch(r"i[.̪][ɜː\d]", token):
        return [LIP["Eh"]]  # the vowel of Mandarin si and shi: teeth almost together, no smile
    t = unicodedata.normalize("NFD", token).rstrip("ɜ")  # the recogniser marks a Mandarin tone this way
    for a, b in (
        ("tʃ", "ʃ"),
        ("dʒ", "ʒ"),
        ("tɕ", "ɕ"),
        ("dʑ", "ʑ"),
        ("tS", "ʃ"),
        ("dZ", "ʒ"),
        ("S", "ʃ"),
        ("N", "ŋ"),
        ("X", "x"),
        ("ɯᵝ", "u"),
        ("tsh", "ts"),
        ("onɡ", "oŋ"),
        ("ər", "əɻ"),
    ):
        t = t.replace(a, b)
    if len(t) > 1 and t[-1] == "h":
        t = t[:-1]
    out = []
    for i, c in enumerate(t):
        # A glide towards i ends in a smile even when it is written with the laxer letter.
        k = LIP["Ee"] if i and c in "ɪɨ" and out else IPA.get(c)
        if k is not None and (not out or out[-1] != k):
            out.append(k)
    return out
