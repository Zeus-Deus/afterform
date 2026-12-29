function faceOptions(value, label) {
    if (!value || typeof value !== 'object' || Array.isArray(value) || ArrayBuffer.isView(value))
        throw new TypeError(`${label} must be an object`);
    return value;
}

function faceAim(value, label) {
    const [yaw, pitch] = vector(value, label, 2, Math.PI);
    return [yaw, scalar(pitch, `${label} pitch`, -Math.PI / 2, Math.PI / 2)];
}

export const faceLips = Object.freeze([
    'rest', 'closed', 'tuck', 'tongue', 'ridge', 'hiss', 'hush', 'back',
    'glide', 'curl', 'ah', 'eh', 'ee', 'oh', 'oo', 'uh'
]);

export async function createFace(options = {}) {
    const {seed = 77} = faceOptions(options, 'Face options');
    integer(seed, 'seed', 1, 0xffffffff);
    const api = await openSolver();
    const decoder = new TextDecoder();
    function stringAt(address) {
        const bytes = new Uint8Array(api.memory.buffer, address);
        return decoder.decode(bytes.subarray(0, bytes.indexOf(0)));
    }
    const count = api.start(seed);
    if (!count) throw new Error('Face model could not be loaded');
    let duration = 0, elapsed = 0;
    const names = Array.from({length: count}, (_, i) => stringAt(api.shapeName(i)));

    // Input properties may have getters; reject nested calls even during validation.
    let busy = false;
    const guarded = fn => (...args) => {
        if (busy) throw new TypeError('Reentrant Face call');
        busy = true;
        try { return fn(...args); } finally { busy = false; }
    };

    // Use the built-in getters: an input can shadow .length, and a view can
    // come from another window with a different Float32Array constructor.
    const typedArray = Object.getPrototypeOf(Float32Array.prototype);
    function upload(pcm, sampleRate, live) {
        integer(sampleRate, 'sampleRate', 8000, 48000);
        if (live && sampleRate % 25) throw new RangeError('Live sample rate must be a multiple of 25 Hz');
        if (Reflect.get(typedArray, Symbol.toStringTag, pcm) !== 'Float32Array')
            throw new TypeError('Expected mono Float32Array');
        const length = integer(Reflect.get(typedArray, 'length', pcm), 'samples', 1, (live ? 1 : 30) * sampleRate);
        const address = api.samples(length);
        if (!address) throw new RangeError('Too many samples');
        const data = new Float32Array(api.memory.buffer, address, length);
        data.set(pcm);
        // Validate the actual snapshot, including input backed by shared memory.
        for (let i = 0; i < length; ++i) {
            if (!(data[i] >= -1 && data[i] <= 1)) throw new RangeError(`Invalid PCM sample at ${i}`);
        }
        return length;
    }

    function hear(pcm, sampleRate) {
        upload(pcm, sampleRate, true);
        api.hear(sampleRate);
        duration = elapsed = 0;
    }

    const encoder = new TextEncoder();
    function speak(pcm, sampleRate, options = {}) {
        const {text = '', language = 'en'} = faceOptions(options, 'Face line');
        if (typeof text !== 'string' || text.length > 512 || /[\0\uD800-\uDFFF]/u.test(text))
            throw new TypeError('Expected text without NUL or unpaired surrogates, up to 512 UTF-8 bytes');
        if (typeof language !== 'string' || language.length > 32 || !/^[a-z]{2,3}([-_][a-z0-9]+)*$/i.test(language))
            throw new TypeError('Expected a language code, e.g. en or nl-BE');
        const bytes = encoder.encode(text + '\0');
        if (bytes.length > 513) throw new RangeError('Text exceeds 512 UTF-8 bytes');
        const length = upload(pcm, sampleRate, false);
        new Uint8Array(api.memory.buffer, api.textBuffer(), 513).set(bytes);
        new Uint8Array(api.memory.buffer, api.languageBuffer(), 33).set(encoder.encode(language + '\0'));
        const wordCount = api.recording(sampleRate);
        duration = length / sampleRate;
        elapsed = 0;
        const words = Array.from({length: wordCount}, (_, i) => ({text: stringAt(api.wordAt(i)), start: duration, end: 0}));
        const sounds = [];
        const n = api.soundCount();
        for (let i = 0; i < n; ++i) {
            const [word, index, start, stop] = new Float32Array(api.memory.buffer, api.soundAt(i), 4);
            if (start >= duration) break; // alignment includes the padded tail
            const end = Math.min(duration, stop);
            sounds.push({word, lip: faceLips[index], start, end});
            if (word >= 0) {
                words[word].start = Math.min(words[word].start, start);
                words[word].end = end;
            }
        }
        return {duration, aligned: wordCount > 0, words, sounds};
    }

    function step(dt, input = {}) {
        scalar(dt, 'dt', 1e-6, 0.125);
        const {mood = {}, energy = 1, unevenness = 1, attention = 1,
            listener = [0, 0], carried = [0, 0], time} = faceOptions(input, 'Face input');
        const {joy = 0, anger = 0, sadness = 0, fear = 0, surprise = 0, disgust = 0} = faceOptions(mood, 'mood');
        if (time !== undefined && !duration) throw new RangeError('No Face recording loaded');
        let at = time === undefined ? elapsed + dt : scalar(time, 'time', 0, 1e6);
        if (!duration || at > duration + 0.15) at = null;
        const address = api.advance(dt,
            scalar(joy, 'joy', 0, 1), scalar(anger, 'anger', 0, 1), scalar(sadness, 'sadness', 0, 1),
            scalar(fear, 'fear', 0, 1), scalar(surprise, 'surprise', 0, 1), scalar(disgust, 'disgust', 0, 1),
            scalar(energy, 'energy', 0, 2), scalar(unevenness, 'unevenness', 0, 2),
            scalar(attention, 'attention', 0, 1), ...faceAim(listener, 'listener'), ...faceAim(carried, 'carried'), at ?? -1);
        elapsed = at ?? (duration + 1);
        const data = new Float32Array(api.memory.buffer, address, count + 7 + faceLips.length);
        const weights = {};
        for (let i = 0; i < count; ++i) weights[names[i]] = data[i];
        const [headYaw, headPitch, headRoll, eyeYaw, eyePitch, breath, level] = data.subarray(count);
        return {weights, headYaw, headPitch, headRoll, eyeYaw, eyePitch, breath, level,
            probabilities: data.slice(count + 7), time: at};
    }

    return {
        step: guarded(step),
        speak: guarded(speak),
        hear: guarded(hear),
        glance: guarded((aim, seconds = 0.8) => {
            api.glance(...faceAim(aim, 'glance'), scalar(seconds, 'seconds', 0, 60));
        }),
        flinch: guarded((strength = 1) => { api.flinch(scalar(strength, 'strength', 0, 1)); }),
        stop: guarded(() => { api.stop(); duration = elapsed = 0; }),
        reset: guarded(() => { api.start(seed); duration = elapsed = 0; })
    };
}
