# Lips.aff

A small network that hears which of 16 mouth shapes a voice is making, 100 times a second. `AFHear.h` runs it. It has 46,480 weights and takes 48 KB. `Tools/Face/embed.py` compiles it into the plugin.

It is trained on LibriSpeech by Vassil Panayotov, Guoguo Chen, Daniel Povey and Sanjeev Khudanpur, https://www.openslr.org/12, and the LibriSpeech Alignments by Loren Lugosch, https://zenodo.org/records/2619474. Both are licensed CC BY 4.0. The recordings were converted to sound levels per frequency band and mouth shapes, and are not included. Keep this credit if you ship the file or a network trained from it.

| Checked on speakers it never heard | Result |
|---|---|
| Right shape, sound alone | 65% of moments |
| Start of a word when the text is given | half are within 10 ms, 93% within 100 ms |

It learned from English audiobooks. Other languages, singing, shouting and noisy recordings have not been measured.
