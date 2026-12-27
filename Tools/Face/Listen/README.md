# How Lips.aff is made

Everything needed to train the network behind AfterformFace again, or to teach it more languages. None of this is needed to use the plugin.

You need Linux, about 40 GB of disk, an NVIDIA card with 8 GB free, a C++20 compiler and Python 3.12:

    pip install torch transformers numpy scipy soundfile pyarrow
    cd Tools/Face/Listen
    python clips.py DATA                       # fetch the speech
    hf download facebook/wav2vec2-xlsr-53-espeak-cv-ft --revision 2c733782da5604684829819a5eb744c193fe9398 --local-dir RECOGNISER
    python label.py DATA RECOGNISER            # find out when each sound is spoken
    python train.py DATA ../../../Content/Face/Lips.aff
    python ../embed.py                         # compile it into the plugin

To measure it, compile `line.cpp` as its first lines say, follow the first lines of `reference.py`, and run `python measure.py DATA ./line Lips.aff`. Dutch can also be measured against times placed by hand: put recordings and `.phoneme` files of the [IFA corpus](https://www.fon.hum.uva.nl/IFA-SpokenLanguageCorpora/IFAcorpus/) in `DATA/ifa`.

## What it learns from

| | License | Used for |
|---|---|---|
| [LibriSpeech](https://www.openslr.org/12), dev and test sets | CC BY 4.0 | English |
| [LibriSpeech Alignments](https://zenodo.org/records/2619474) | CC BY 4.0 | when each English sound is spoken |
| [Multilingual LibriSpeech](https://www.openslr.org/94/) | CC BY 4.0 | Dutch, French, German, Spanish, Italian, Portuguese, Polish |
| [FLEURS](https://huggingface.co/datasets/google/fleurs) | CC BY 4.0 | the same, and Japanese, Mandarin, Hindi, Arabic, Russian |
| [wav2vec2-xlsr-53-espeak-cv-ft](https://huggingface.co/facebook/wav2vec2-xlsr-53-espeak-cv-ft) | Apache 2.0 | writing down which sounds are spoken |

Only used to check the result, never to learn from: the [Montreal Forced Aligner](https://github.com/MontrealCorpusTools/Montreal-Forced-Aligner) (MIT) with its [models](https://github.com/MontrealCorpusTools/mfa-models) (CC BY 4.0, Dutch and Italian CC0), [Whisper](https://github.com/openai/whisper) (MIT) through [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT), and the IFA corpus (GPL).

## How the times are found

The recogniser is good at naming sounds but marks each with one spike, without a start or an end. `teacher.py` trains a small part on top of it that names the mouth shape of every 10 ms, first on English, whose times are known. That lays the recognised sounds of the other languages over the recordings. The part then learns again from all languages together, and its second answer is what the small network is trained on. A Dutch s is often written down as sh, so that is put right first. Moments it doubts are left out.

To add a language, add it to `FLEURS` in `clips.py`. That is enough for speech without text. For known text, add its spelling to `build()` in `AFSpell.h`, and look at the result with `./line spell`.
