function check(ok, message) {
    if (!ok) throw new Error(`Face: ${message}`);
}

function rejects(action, label) {
    try { action(); } catch (e) {
        if (e instanceof RangeError || e instanceof TypeError) return;
        throw e;
    }
    throw new Error(`Face: accepted ${label}`);
}

// A periodic excitation passed through formants. No audio assets or playback.
function vowel(rate, f1 = 750, f2 = 1200, pitch = 100) {
    const period = new Float32Array(rate / 100);
    for (let f = pitch; f < 4500; f += pitch) {
        const resonance = center => 1 / (1 + ((f - center) / 95) ** 2);
        const gain = 0.12 * (resonance(f1) + 0.5 * resonance(f2) + 0.18 * resonance(3100) + 0.5 * resonance(pitch));
        for (let i = 0; i < period.length; ++i) period[i] += gain * Math.sin(2 * Math.PI * f * i / rate);
    }
    const samples = new Float32Array(rate);
    for (let i = rate * 0.15; i < 0.75 * rate; ++i) samples[i] = period[i % period.length];
    return samples;
}

export async function test(sdk) {
    check(typeof sdk.createFace === 'function', 'missing createFace');
    let invalidSeed = false;
    try { await sdk.createFace({seed: 2 ** 32}); } catch (e) { invalidSeed = e instanceof RangeError; }
    check(invalidSeed && sdk.faceLips.length === 16 && sdk.faceLips[10] === 'ah', 'seed and lip ABI');
    const [a, b] = await Promise.all([sdk.createFace({seed: 5}), sdk.createFace({seed: 5})]);
    const dt = 1 / 60;
    const neutral = a.step(dt);
    check(Object.keys(neutral.weights).length === 52 && neutral.weights.jawOpen === 0 &&
        neutral.weights.mouthSmileLeft === 0 && neutral.breath > 0, 'neutral pose');
    let happy;
    for (let i = 0; i < 90; ++i) happy = a.step(dt, {mood: {joy: 0.8}});
    const smile = happy.weights.mouthSmileLeft;
    check(smile > 0.5 && happy.weights.mouthSmileRight !== smile, 'asymmetric joy');
    check(neutral.weights.mouthSmileLeft === 0 && JSON.stringify(neutral) === JSON.stringify(b.step(dt)),
        'snapshots and independent instances');
    a.reset();
    rejects(() => a.step(0), 'zero dt');
    rejects(() => a.step(0.126), 'large dt');
    rejects(() => a.step(dt, {mood: {anger: NaN}}), 'NaN mood');
    rejects(() => a.step(dt, {get mood() { a.reset(); }}), 'reentrant write');
    check(JSON.stringify(neutral) === JSON.stringify(a.step(dt)), 'reset and rejected calls');

    check(typeof a.speak === 'function', 'recorded PCM');
    function pose(pcm, rate) {
        a.reset();
        const clip = a.speak(pcm, rate);
        check(clip.duration === 1 && !clip.aligned, 'recorded clip metadata');
        let frame;
        for (let i = 0; i < 24; ++i) frame = a.step(dt);
        check(Math.abs(frame.time - 0.4) < 1e-6, 'recorded clock');
        check(Math.abs(frame.probabilities.reduce((x, y) => x + y) - 1) < 1e-5, 'probability distribution');
        return frame;
    }
    const quiet = pose(new Float32Array(16000), 16000);
    check(quiet.level === 0 && quiet.weights.jawOpen < 0.01, 'silence');
    const ah = pose(vowel(48000), 48000);
    const ee = pose(vowel(44100, 310, 2400), 44100);
    const oh = pose(vowel(16000, 300, 820), 16000);
    check(ah.level > 0.8 && ah.probabilities[10] > 0.5 && ah.weights.jawOpen > 0.25,
        'learned open vowel');
    check(ee.weights.mouthStretchLeft > ah.weights.mouthStretchLeft * 2 &&
        ee.weights.jawOpen < ah.weights.jawOpen - 0.08 && oh.weights.mouthPucker > ee.weights.mouthPucker * 2,
        'distinct equal-level vowel responses');
    b.speak(vowel(48000), 48000);
    let muted;
    for (let i = 0; i < 24; ++i) muted = b.step(dt, {energy: 0});
    check(muted.probabilities[10] === ah.probabilities[10] && muted.weights.jawOpen === 0,
        'energy affects animation, not inference');
    const early = a.step(dt, {time: 0.04});
    check(early.time === 0.04 && early.level < 0.05, 'audio clock override');
    rejects(() => a.speak([0], 16000), 'array instead of PCM');
    rejects(() => a.speak(new Float32Array(0), 16000), 'empty PCM');
    const masked = Object.defineProperty(new Float32Array(0), 'length', {value: 1});
    rejects(() => a.speak(masked, 16000), 'spoofed sample count');
    rejects(() => a.speak(new Float32Array(16000 * 30 + 1), 16000), 'oversized clip');
    rejects(() => a.speak(new Float32Array([0, NaN]), 16000), 'nonfinite PCM');
    rejects(() => a.speak(new Float32Array([1.5]), 16000), 'unscaled PCM');
    rejects(() => a.speak(new Float32Array(1), 44100.1), 'noninteger rate');
    check(a.step(dt, {time: 0.4}).level > 0.8, 'rejected clip preserves speech');
    check(a.step(dt, {time: 1.2}).time === null, 'recording finishes');
    a.stop();
    rejects(() => a.step(dt, {time: 0.3}), 'time without a clip');
    a.reset();
    const linePCM = new Float32Array(32000);
    linePCM.set(vowel(16000));
    linePCM.set(vowel(16000, 310, 2400), 16000);
    const line = a.speak(linePCM, 16000, {text: '{M AA} {IY}'});
    check(line.aligned && line.words.length === 2, 'aligned words');
    const [first, second] = line.words;
    check(first.text === '{M AA}' && first.start >= 0 && first.end < second.start &&
        second.start > 1 && second.start < 1.4 && second.end <= line.duration, 'word times');
    const closed = line.sounds.find(s => s.word === 0 && s.lip === 'closed');
    check(closed && closed.start === first.start && closed.end > closed.start, 'timed closure');
    let press;
    for (let i = 0; i < 12; ++i) press = a.step(dt).weights;
    check(closed.start < 0.2 && closed.end > 0.2 && press.mouthPressLeft > 0.3 &&
        press.jawOpen - press.mouthClose < 0.02, 'alignment drives lip seal');
    let opened;
    for (let i = 0; i < 12; ++i) opened = a.step(dt).weights;
    check(opened.jawOpen > 0.3 && opened.mouthClose < 0.01, 'release after closure');
    // Stop while the actor is inhaling for the second word, before its sound arrives.
    a.step(dt, {time: 1});
    a.stop();
    let relaxed;
    for (let i = 0; i < 60; ++i) relaxed = a.step(dt);
    check(relaxed.breath < 0.9 && relaxed.weights.jawOpen < 0.001, 'interrupted phrase releases breath');

    const cases = [
        ['en-US', 'money', 'closed'], ['nl-BE', 'vrouw', 'tuck'], ['fr', 'été', 'eh'], ['de', 'Straße', 'hush'],
        ['es', 'mañana', 'closed'], ['it', 'perché', 'closed'], ['pt', 'não', 'ridge'], ['pl', 'żółw', 'hush']
    ];
    for (const [language, text, lip] of cases) {
        const clip = a.speak(linePCM, 16000, {text, language});
        check(clip.aligned && clip.words.length === 1 && clip.words[0].text === text &&
            clip.sounds.find(s => s.word === 0)?.lip === lip, `${language} spelling and UTF-8`);
    }
    for (const [language, text] of [['fr', '東京'], ['ja', 'money'], ['en', 'money '.repeat(60)]]) {
        const clip = a.speak(linePCM, 16000, {text, language});
        check(!clip.aligned && !clip.words.length && !clip.sounds.length &&
            a.step(dt, {time: 0.4}).probabilities[10] > 0.5, 'sound-only fallback');
    }
    check(!a.speak(new Float32Array(16000), 16000, {text: 'hello'}).aligned, 'no words on silence');
    rejects(() => a.speak(linePCM, 16000, {text: 'é'.repeat(257)}), 'oversized UTF-8 text');
    rejects(() => a.speak(linePCM, 16000, {text: 'one\0other'}), 'embedded NUL');
    rejects(() => a.speak(linePCM, 16000, {language: {}}), 'invalid language');
    const number = a.speak(linePCM, 16000, {text: '20%'});
    check(number.aligned && number.words[0].text === '20%' && number.sounds.some(s => s.word === 0),
        'numeric token follows the sound');

    check(typeof a.hear === 'function', 'live PCM');
    let live;
    for (const rate of [16000, 44100, 48000]) {
        a.reset();
        b.reset();
        const samples = vowel(rate, 750, 1200, 200);
        // Change the spectrum near the probe: losing even one hop is visible.
        samples.set(vowel(rate, 310, 2400).subarray(0, rate / 2), Math.round(rate * 0.27));
        a.speak(samples, rate);
        const reference = a.step(dt, {time: 0.405});
        const cut = Math.ceil(rate * 0.511);
        for (let i = 0; i < cut; i += 128) b.hear(samples.subarray(i, Math.min(i + 128, cut)), rate);
        live = b.step(dt);
        check(live.time === null && live.level > 0.8 && live.weights.jawOpen > 0.03, 'live response');
        check(reference.probabilities.every((x, i) => Math.abs(x - live.probabilities[i]) < 1e-5),
            `continuous inference across 128-sample chunks at ${rate} Hz`);
        rejects(() => b.hear(new Float32Array([Infinity]), rate), 'bad live chunk');
        check(b.step(dt).level === live.level, 'bad chunk does not clear pending audio');
        for (let i = 0; i < 30; ++i) b.step(dt);
        const silent = b.step(dt);
        check(silent.level === 0 && silent.weights.jawOpen < 0.001, 'missing packets settle');
    }
    rejects(() => b.hear(new Float32Array(48001), 48000), 'oversized live packet');
    rejects(() => b.hear(new Float32Array(1), 44101), 'unsuitable live sample rate');
    a.hear(new Float32Array(128), 44100);
    check(a.step(dt).time === null && a.step(dt).level === 0, 'switch to live without stale recording');

    check(typeof a.glance === 'function' && typeof a.flinch === 'function', 'gesture inputs');
    a.reset();
    rejects(() => a.glance([0, NaN]), 'nonfinite glance');
    rejects(() => a.glance([0, 0], -1), 'negative duration');
    rejects(() => a.flinch(1.1), 'excess flinch');
    rejects(() => a.step(dt, {attention: 2}), 'excess attention');
    rejects(() => a.step(dt, {listener: [0]}), 'one-axis aim');
    rejects(() => a.step(dt, {carried: [0, Math.PI]}), 'inverted carried pitch');
    a.glance([-0.5, 0.1]);
    let look;
    for (let i = 0; i < 36; ++i) look = a.step(dt);
    check(look.headYaw < -0.2 && look.weights.eyeLookOutRight > 0.1 && look.weights.eyeLookOutLeft === 0 &&
        Math.abs(look.headYaw + look.eyeYaw + 0.5) < 0.01 && Math.abs(look.headPitch + look.eyePitch - 0.1) < 0.01,
        'glance signs and angles');
    let gaze;
    for (let i = 0; i < 60; ++i) gaze = a.step(dt, {listener: [0.2, 0], carried: [0.1, 0.1]});
    check(gaze.headYaw > 0.05 && Math.abs(gaze.headYaw + gaze.eyeYaw + 0.1 - 0.2) < 0.05,
        'return to listener with carried pose');
    a.reset();
    a.flinch();
    let startled;
    for (let i = 0; i < 6; ++i) startled = a.step(dt);
    check(startled.weights.eyeBlinkLeft > 0.95 && startled.weights.browDownRight > 0.7, 'flinch');
    for (let i = 0; i < 60; ++i) startled = a.step(dt);
    check(startled.weights.eyeBlinkLeft < 0.1 && startled.weights.browDownRight < 0.15, 'flinch recovery');
    for (const fps of [30, 60, 120]) {
        a.reset();
        let blinks = 0, shut = false;
        for (let i = 0; i < fps * 12; ++i) {
            const f = a.step(1 / fps, {mood: {sadness: 0.5}});
            check(Object.values(f.weights).every(v => v >= 0 && v <= 1), 'expression limits');
            const now = f.weights.eyeBlinkLeft > 0.8;
            if (!shut && now) ++blinks;
            shut = now;
        }
        check(blinks >= 2 && blinks <= 7, `natural blinks at ${fps} fps`);
    }
    return {
        headYaw: look.headYaw, eyePitch: look.eyePitch, liveJaw: live.weights.jawOpen,
        wordStart: second.start, seal: press.mouthClose, smile, jaw: ah.weights.jawOpen,
        ah: ah.probabilities[10], stretch: ee.weights.mouthStretchLeft
    };
}
