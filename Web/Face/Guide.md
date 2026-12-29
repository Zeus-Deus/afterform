# Face

One `createFace()` per character. The module contains the lip model, speech analyser, text aligner and face solver. You provide mono PCM and the animation clock; it never opens a microphone, plays audio, loads a mesh or talks to a server. Keep the included model credits with the module.

```js
import {createFace} from './AfterformFace.mjs';

const face = await createFace({seed: 5});
const pose = face.step(1 / 60, {listener: [-0.2, 0.05], mood: {joy: 0.3}});
console.log(pose.weights.jawOpen, pose.weights.eyeBlinkLeft, pose.headYaw);
```

Call `step(dt, input)` even on quiet frames. `dt` is elapsed seconds in `[0.000001, 0.125]`; skip paused frames and subdivide long updates. Each result is a snapshot, not a view into WebAssembly. Calls after creation are synchronous. For repeatable motion use the same seed (integer 1–4294967295, default 77) and sequence of inputs.

## A recorded line

```js
// mono: Float32Array, e.g. getChannelData(0) on a mono AudioBuffer.
function prepareLine(mono, sampleRate) {
    const clip = face.speak(mono, sampleRate, {text: 'Bonjour, été !', language: 'fr'});
    if (clip.aligned) console.table(clip.words);
    return clip.duration;
}

// Call this at render time; playbackSeconds is relative to the start of the clip.
function animateLine(dt, playbackSeconds) {
    return face.step(dt, {time: playbackSeconds, attention: 1});
}
```

- Use finite samples in `[-1, 1]`, integer sample rate in Hz (8,000–48,000), one nonempty clip of up to 30 seconds. Mix multiple channels down first. `speak` analyses the whole clip before returning. Prepare before starting playback; use a worker for long lines if the game must stay responsive.
- `speak(mono, sampleRate)` works without words. The model estimates 16 lip shapes at 100 Hz. Recorded animation compensates for the network's 60 ms delay and looks ahead another 30 ms. Don't advance the audio clock yourself to compensate.
- Optional `text` is a **known transcript**, not speech recognition. Up to 512 UTF-8 bytes, no NUL or unpaired surrogates. `language` defaults to `en`. Spelling rules cover `en`, `nl`, `fr`, `de`, `es` (Latin American), `it`, `pt` (Brazilian) and `pl`. Region suffixes such as `nl-BE` don't change the rules. You can spell a word with ARPAbet in braces, e.g. `{M AA}`. Digits get a time slot with lip motion inferred from sound.
- Returns `{duration, aligned, words, sounds}`. Times are seconds relative to the clip. Each word has `{text, start, end}`; each sound has `{lip, start, end, word}` with a zero-based word index or `-1` for pauses. Estimates are approximate; alignment can be wrong if the recording differs from the text. No transcript, unsupported language or script, no detected voice, or a failed alignment yields `aligned: false`, empty arrays and audio-only animation.
- Without `input.time`, the playhead starts at zero and advances by `dt`. Supply a nonnegative `time` to synchronise to your own clock. The face still eases from its previous pose: seeking is not a stateless pose query. `frame.time` is the current recording time through a 0.15 s tail, then `null`. You can still reposition that clip until `stop()`, `reset()`, `hear()` or the next `speak()`.

## Live audio

```js
// At packet arrival, in chronological order:
function receive(monoChunk, sampleRate) {
    face.hear(monoChunk, sampleRate);
}
// Independently, at animation rate:
function animateLive(dt) {
    return face.step(dt);
}
```

`hear` takes a nonempty chunk up to one second, same PCM format as above. Live rates must be multiples of 25 Hz; 16,000, 44,100 and 48,000 all work. Short chunks, including 128 samples, keep resampling phase and convolution history. Feed near real time: `step` uses the latest completed estimate, not a playback queue. Expect the 60 ms model delay plus analysis window, packet and resampling latency. A rate change restarts analysis. After 0.25 s of updates without packets, the stream clears and the mouth relaxes. The live path doesn't use text or `input.time`.

`stop()` clears speech without resetting gaze and mood. `reset()` also restores the initial performer and seed. Both are synchronous. Invalid inputs throw; don't call back into the same instance from input getters.

## Acting and rigging

Inputs are per frame: omitted fields take their defaults, not the last value. All angles are radians. For `listener` and `carried`, pass `[yaw, pitch]` relative to the body, yaw positive toward the character's **left**, pitch positive up. For a local vector `[x, y, z]` from the eyes (+X forward, +Y right, +Z up), use `[Math.atan2(-y, x), Math.atan2(z, Math.hypot(x, y))]`. Aim ranges are ±π yaw, ±π/2 pitch; the solver limits the actual look.

| Input | Meaning |
| --- | --- |
| `listener` | Where the character looks; default `[0, 0]`. |
| `carried` | Head orientation already supplied by your animation, default `[0, 0]`. |
| `mood` | Mix `joy`, `anger`, `sadness`, `fear`, `surprise`, `disgust` independently from 0 to 1. Defaults to neutral. |
| `attention` | 0 lets the eyes wander, 1 stays mostly on target (default). |
| `energy`, `unevenness` | Speech motion and left/right variation, each 0–2, default 1. |

Trigger `face.glance([yaw, pitch], seconds)` once for a temporary target (0–60 seconds, default 0.8), or `face.flinch(strength)` for a startle (0–1, default 1). The solver also blinks, breathes and nods automatically.

- `frame.weights` has 52 standard, character-relative expression names in `[0, 1]`. Some channels, such as `tongueOut`, stay zero. Use matching morph targets; this code doesn't create missing shapes. For glTF, use your loader's morph-name mapping, not a presumed array order:

```js
function applyMorphs(frame, targetNames, influences) {
    for (let i = 0; i < targetNames.length; ++i) {
        const name = targetNames[i];
        if (Object.hasOwn(frame.weights, name)) influences[i] = frame.weights[name];
    }
}
```

- `headYaw`, `headPitch`, `headRoll` are additional head angles; positive roll leans left. `eyeYaw` and `eyePitch` are relative to the head. Convert to your skeleton's axes and layer on the base pose each frame. Avoid rotating the eyes twice if `eyeLook…` morphs already move the eyeballs. `breath` ranges from 0 to 1 for chest and shoulder motion.
- `level` is relative speech level (0–1). `probabilities` is a copied `Float32Array` of acoustic probabilities ordered by the exported `faceLips` array. They're not morph weights: the performer adds timing, smoothing, mood and gestures.
