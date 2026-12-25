#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>
namespace af
{
// Weights from 0 to 1. Map them to whatever shapes or bones the character has.
struct FaceShape
{
    float jaw = 0, wide = 0, round = 0, press = 0, teeth = 0; // speech
    float smile = 0, blink = 0, squint = 0, browUp = 0, browIn = 0;
    float nod = 0, tilt = 0; // small head movement on stressed words, radians
};
// Listens to a voice and shapes the mouth. No text, language or lookup of phonemes is needed.
struct Voice
{
    int rate = 16000;
    float peak = .02f;
    struct Sound
    {
        float level = 0, open = 0, front = .5f, hiss = 0;
    };
    Sound read(const float* x, int count)
    {
        // Energy in the bands that separate open from closed and spread from rounded vowels.
        static constexpr float Hz[] = {260,  360,  460,  560,  680,  800,  920,  1050, 1250, 1500,
                                       1750, 2050, 2400, 2800, 3300, 4000, 4800, 5600, 6500, 7400};
        constexpr int N = 20;
        float e[N]{}, total = 0;
        for (int i = 0; i < count; ++i)
            total += x[i] * x[i];
        const float rms = std::sqrt(total / std::max(count, 1));
        peak = std::max(rms, peak * .9995f);
        // Short windows on purpose: a long one resolves single harmonics, and then the answer
        // would depend on the pitch of the voice instead of the shape of the mouth.
        const int span = std::min(count, rate / 80), hop = std::max(span / 2, 1);
        for (int from = 0; span > 8 && from + span <= count; from += hop)
            for (int b = 0; b < N; ++b)
            {
                const float w = 6.2831853f * Hz[b] / rate, c = 2 * std::cos(w);
                float s1 = 0, s2 = 0;
                for (int i = 0; i < span; ++i)
                {
                    const float hann = .5f - .5f * std::cos(6.2831853f * i / (span - 1));
                    const float s = x[from + i] * hann + c * s1 - s2;
                    s2 = s1;
                    s1 = s;
                }
                e[b] += std::max(0.f, s1 * s1 + s2 * s2 - c * s1 * s2);
            }
        auto centre = [&](int a, int b)
        {
            float m = 0, n = 1.e-9f;
            for (int i = a; i < b; ++i)
            {
                const float k = std::sqrt(e[i]);
                m += k * Hz[i];
                n += k;
            }
            return m / n;
        };
        float low = 1.e-9f, mid = 0, high = 0;
        for (int b = 0; b < N; ++b)
            (b < 8 ? low : b < 14 ? mid : high) += e[b];
        Sound s;
        s.level = std::clamp(rms / (peak * .62f), 0.f, 1.f);
        s.hiss = std::clamp((high / (low + mid + high) - .22f) / .45f, 0.f, 1.f);
        // The first resonance climbs as the jaw drops. Weigh by energy so the strongest band decides.
        float m = 0, n = 1.e-9f;
        for (int b = 0; b < 8; ++b)
        {
            m += e[b] * Hz[b];
            n += e[b];
        }
        s.open = std::clamp((m / n - 340) / 330, 0.f, 1.f);
        const float f2 = centre(7, 14), strength = std::sqrt(mid / low);
        s.front = std::clamp((f2 - 1350) / 750 + std::clamp(strength - .18f, -.15f, .15f), 0.f, 1.f);
        return s;
    }
};
struct Face
{
    FaceShape shape;
    float smile = 0;  // how happy the character is right now
    float energy = 1; // how animated they are when speaking
    // Feed the sound a few hundredths of a second early: mouths move before the voice does.
    void advance(Voice::Sound s, float dt)
    {
        clock += dt;
        const float loud = std::sqrt(s.level), voiced = loud * (1 - s.hiss);
        const float speaking = s.level > .05f ? 1.f : 0.f;
        talk += (speaking - talk) * (1 - std::exp(-dt * (speaking > talk ? 18 : 5)));
        FaceShape t;
        t.jaw = std::clamp(voiced * (.22f + .75f * s.open) + .10f * s.hiss * loud, 0.f, 1.f) * energy;
        t.wide = voiced * std::clamp((s.front - .5f) * 1.8f, 0.f, 1.f) + .35f * s.hiss * loud;
        t.round = voiced * std::clamp((.42f - s.front) * 2.4f, 0.f, 1.f) * (1 - .8f * s.open);
        t.teeth = s.hiss * loud;
        // A dip in the middle of speech is a closed consonant: the lips meet.
        t.press = talk * std::clamp((.16f - s.level) / .16f, 0.f, 1.f) * .75f;
        // Words pull the mouth out of a smile; it comes back in the pauses.
        t.smile = smile * (1 - .35f * t.round) * (1 - .55f * talk);
        t.squint = .45f * smile + .1f * t.wide;
        slow += (s.level - slow) * (1 - std::exp(-dt * 3));
        const float stress = std::clamp((s.level - slow) * 1.7f, 0.f, 1.f) * talk;
        t.browUp = .12f * smile + .55f * stress * energy;
        t.nod = .055f * stress * energy;
        t.tilt = .035f * std::sin(clock * .8f) * (.4f + talk);

        if (clock > next)
        {
            started = clock;
            seed = seed * 1664525u + 1013904223u;
            const float r = float(seed >> 8) / 16777216.f;
            // Now and then people blink twice.
            next = clock + (r < .15f ? .34f : 1.8f + 3.6f * r);
        }
        const float b = clock - started;
        t.blink = b < .07f ? b / .07f : b < .11f ? 1.f : std::max(0.f, 1 - (b - .11f) / .15f);

        auto go = [&](float& x, float want, float up, float down)
        { x += (want - x) * (1 - std::exp(-dt * (want > x ? up : down))); };
        go(shape.jaw, t.jaw, 30, 21);
        go(shape.wide, t.wide, 17, 12);
        go(shape.round, t.round, 17, 12);
        go(shape.press, t.press, 34, 30);
        go(shape.teeth, t.teeth, 30, 22);
        go(shape.smile, t.smile, 5, 3);
        go(shape.squint, t.squint, 6, 4);
        go(shape.browUp, t.browUp, 9, 4);
        go(shape.nod, t.nod, 8, 4);
        shape.tilt = t.tilt;
        shape.blink = t.blink;
    }

private:
    float clock = 0, talk = 0, slow = 0, next = 1.2f, started = -1;
    uint32_t seed = 77;
};
} // namespace af
