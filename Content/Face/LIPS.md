# Lips.aff

A small network that hears which of 16 mouth shapes a voice is making, 100 times a second. `AFHear.h` runs it. It has 89,992 weights, takes 93 KB and needs about 3 ms of one processor core for each second of speech. `Tools/Face/embed.py` compiles it into the plugin.

## How well it works

Measured on speakers it never heard. The first number is the first version, which only knew English and English spelling. The second is this one.

| | Right shape, sound alone | Words starting within 0.1 s, audiobooks | The same, short modern sentences |
|---|---|---|---|
| English | 64% → 67% | 93% → 96% | |
| Dutch | 60% → 70% | 85% → 94% | 81% → 94% |
| French | 56% → 69% | 80% → 96% | 72% → 94% |
| German | 57% → 68% | 88% → 96% | 81% → 96% |
| Spanish | 59% → 75% | 87% → 98% | 77% → 97% |
| Italian | 58% → 76% | 82% → 96% | 78% → 95% |
| Portuguese | 53% → 64% | 85% → 96% | 80% → 96% |
| Polish | 51% → 69% | 80% → 99% | 80% → 98% |
| Dutch, checked by hand | 54% → 64% | 77% → 92% | |

Without text only: Japanese 55% → 73%, Hindi 56% → 70%, Russian 57% → 72%, Mandarin 59% → 68%, Arabic 51% → 69%.

**Read these with care.** Only the row checked by hand was compared with times that people placed: 7 Dutch speakers of the [IFA corpus](https://www.fon.hum.uva.nl/IFA-SpokenLanguageCorpora/IFAcorpus/), partly in casual speech. All other times were made by machine. "Right shape" compares with the labels that the training method makes, which agree with the hand-placed Dutch shapes about three times in four. Word starts compare with the [Montreal Forced Aligner](https://github.com/MontrealCorpusTools/Montreal-Forced-Aligner), and outside English count only the words that Whisper puts at the same moment, which leaves out the hardest ones. The spelling rules were corrected while looking at some of the same recordings; the network was not trained on them.

Portuguese is spelled the Brazilian way and Spanish the Latin American way. Singing, shouting, children and noisy recordings have not been measured.

## What it is made from

All of these are licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The recordings were converted to sound levels per frequency band and mouth shapes, and are not included. Keep this credit if you ship the file or a network trained from it.

- LibriSpeech by Vassil Panayotov, Guoguo Chen, Daniel Povey and Sanjeev Khudanpur, https://www.openslr.org/12
- LibriSpeech Alignments by Loren Lugosch, https://zenodo.org/records/2619474
- Multilingual LibriSpeech by Vineel Pratap, Qiantong Xu, Anuroop Sriram, Gabriel Synnaeve and Ronan Collobert, https://www.openslr.org/94
- FLEURS by Alexis Conneau, Min Ma, Simran Khanuja, Yu Zhang, Vera Axelrod, Siddharth Dalmia, Jason Riesa, Clara Rivera and Ankur Bapna, https://huggingface.co/datasets/google/fleurs

Outside English, the sounds were written down by wav2vec2-xlsr-53-espeak-cv-ft by Qiantong Xu, Alexei Baevski and Michael Auli, https://huggingface.co/facebook/wav2vec2-xlsr-53-espeak-cv-ft, Apache License 2.0. `Tools/Face/Listen` has the programs that made the file and explains how.
