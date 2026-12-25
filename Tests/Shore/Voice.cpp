#include <cassert>
#include <cstdio>
#include <vector>
#include "AFFace.h"
using namespace af;
// Two resonances over a buzz: a stand-in for a vowel.
static std::vector<float> vowel(float f1, float f2, float level, float pitch = 125)
{
    std::vector<float> x(640);
    for (int h = 1; h * pitch < 7500; ++h)
    {
        const float hz = h * pitch,
                    a = 1 / (1 + std::pow((hz - f1) / 90, 2.f)) + .6f / (1 + std::pow((hz - f2) / 120, 2.f));
        for (int i = 0; i < 640; ++i)
            x[i] += level * a * std::sin(6.2831853f * hz * i / 16000);
    }
    return x;
}
static FaceShape say(const std::vector<float>& x)
{
    Voice v;
    Face f;
    for (int i = 0; i < 60; ++i)
        f.advance(v.read(x.data(), int(x.size())), 1.f / 120);
    return f.shape;
}
int main()
{
    const auto ah = say(vowel(760, 1250, .2f)), ee = say(vowel(290, 2350, .2f)), oo = say(vowel(310, 800, .2f));
    std::vector<float> hiss(640), none(640);
    uint32_t seed = 3;
    float last = 0;
    for (float& x : hiss)
    {
        seed = seed * 1664525u + 1013904223u;
        const float n = float(seed >> 8) / 8388608.f - 1;
        x = .2f * (n - last);
        last = n;
    }
    const auto ss = say(hiss), rest = say(none);
    printf("ah jaw %.2f | ee wide %.2f jaw %.2f | oo round %.2f | s teeth %.2f | silence jaw %.2f\n", ah.jaw,
           ee.wide, ee.jaw, oo.round, ss.teeth, rest.jaw);
    assert(ah.jaw > ee.jaw + .2f && ah.jaw > oo.jaw + .2f);
    assert(ee.wide > .4f && ee.round < .1f && oo.round > .4f && oo.wide < .1f);
    assert(ss.teeth > .5f && ah.teeth < .1f && rest.jaw < .01f && rest.teeth < .01f);
    for (float pitch : {90.f, 110.f, 140.f, 180.f, 220.f})
    {
        const auto a = say(vowel(760, 1250, .2f, pitch)), e = say(vowel(290, 2350, .2f, pitch)),
                   o = say(vowel(310, 800, .2f, pitch));
        printf("pitch %.0f: ah jaw %.2f, ee jaw %.2f wide %.2f, oo jaw %.2f round %.2f\n", pitch, a.jaw, e.jaw,
               e.wide, o.jaw, o.round);
        assert(a.jaw > e.jaw + .15f && a.jaw > o.jaw + .15f && e.wide > .4f && o.round > .35f);
    }
    // Nobody smiles unless asked to, and a smile gives way to speech.
    const auto voice = vowel(500, 1500, .2f);
    Voice ear;
    Face plain, happy;
    happy.smile = 1;
    for (int i = 0; i < 240; ++i)
    {
        const auto heard = ear.read(voice.data(), int(voice.size()));
        plain.advance(heard, 1.f / 120);
        happy.advance(heard, 1.f / 120);
    }
    const float during = happy.shape.smile;
    for (int i = 0; i < 240; ++i)
        happy.advance({}, 1.f / 120);
    printf("smile: unasked %.2f, while talking %.2f, in a pause %.2f\n", plain.shape.smile, during,
           happy.shape.smile);
    assert(plain.shape.smile == 0 && during < .6f && happy.shape.smile > .9f);
    // Blinks: every few seconds, complete, never stuck.
    Face f;
    int blinks = 0, shut = 0, longest = 0;
    bool was = false;
    for (int i = 0; i < 120 * 60; ++i)
    {
        f.advance({}, 1.f / 120);
        const bool now = f.shape.blink > .9f;
        blinks += now && !was;
        shut = now ? shut + 1 : 0;
        longest = std::max(longest, shut);
        was = now;
    }
    printf("PASS voice: vowels, hiss and silence shape the mouth; %d blinks a minute\n", blinks);
    assert(blinks >= 10 && blinks <= 30 && longest < 15);
}
