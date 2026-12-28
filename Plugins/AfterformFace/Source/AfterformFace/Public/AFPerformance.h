#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include "AFLine.h"
namespace af
{
// The 52 expression names most face rigs, phones and scans already share. L and R are the character's own.
enum class Shape : uint8_t
{
    BrowDownL,
    BrowDownR,
    BrowInnerUp,
    BrowOuterUpL,
    BrowOuterUpR,
    CheekPuff,
    CheekSquintL,
    CheekSquintR,
    EyeBlinkL,
    EyeBlinkR,
    EyeLookDownL,
    EyeLookDownR,
    EyeLookInL,
    EyeLookInR,
    EyeLookOutL,
    EyeLookOutR,
    EyeLookUpL,
    EyeLookUpR,
    EyeSquintL,
    EyeSquintR,
    EyeWideL,
    EyeWideR,
    JawForward,
    JawLeft,
    JawOpen,
    JawRight,
    MouthClose,
    MouthDimpleL,
    MouthDimpleR,
    MouthFrownL,
    MouthFrownR,
    MouthFunnel,
    MouthLeft,
    MouthLowerDownL,
    MouthLowerDownR,
    MouthPressL,
    MouthPressR,
    MouthPucker,
    MouthRight,
    MouthRollLower,
    MouthRollUpper,
    MouthShrugLower,
    MouthShrugUpper,
    MouthSmileL,
    MouthSmileR,
    MouthStretchL,
    MouthStretchR,
    MouthUpperUpL,
    MouthUpperUpR,
    NoseSneerL,
    NoseSneerR,
    TongueOut,
    Count
};
inline constexpr int Shapes = int(Shape::Count);
inline const char* shapeName(int i)
{
    static const char* const names[Shapes] = {
        "browDownLeft",      "browDownRight",      "browInnerUp",         "browOuterUpLeft",
        "browOuterUpRight",  "cheekPuff",          "cheekSquintLeft",     "cheekSquintRight",
        "eyeBlinkLeft",      "eyeBlinkRight",      "eyeLookDownLeft",     "eyeLookDownRight",
        "eyeLookInLeft",     "eyeLookInRight",     "eyeLookOutLeft",      "eyeLookOutRight",
        "eyeLookUpLeft",     "eyeLookUpRight",     "eyeSquintLeft",       "eyeSquintRight",
        "eyeWideLeft",       "eyeWideRight",       "jawForward",          "jawLeft",
        "jawOpen",           "jawRight",           "mouthClose",          "mouthDimpleLeft",
        "mouthDimpleRight",  "mouthFrownLeft",     "mouthFrownRight",     "mouthFunnel",
        "mouthLeft",         "mouthLowerDownLeft", "mouthLowerDownRight", "mouthPressLeft",
        "mouthPressRight",   "mouthPucker",        "mouthRight",          "mouthRollLower",
        "mouthRollUpper",    "mouthShrugLower",    "mouthShrugUpper",     "mouthSmileLeft",
        "mouthSmileRight",   "mouthStretchLeft",   "mouthStretchRight",   "mouthUpperUpLeft",
        "mouthUpperUpRight", "noseSneerLeft",      "noseSneerRight",      "tongueOut"};
    return names[i];
}
// Mix freely; each runs from 0 to 1.
struct Mood
{
    float joy = 0, anger = 0, sadness = 0, fear = 0, surprise = 0, disgust = 0;
};
// Angles in degrees from straight ahead of the body. Yaw is positive to the character's own left, pitch up.
struct Aim
{
    float yaw = 0, pitch = 0;
};
struct Expression
{
    float shape[Shapes]{};
    float headYaw = 0, headPitch = 0, headRoll = 0; // degrees, same signs as Aim; roll leans to the left
    float eyeYaw = 0, eyePitch = 0;                 // degrees relative to the head, for rigs with eye bones
    float breath = 0;                               // 0 empty, 1 full, for the chest and shoulders
    float& operator[](Shape s) { return shape[int(s)]; }
    float operator[](Shape s) const { return shape[int(s)]; }
};
// Everything a face does while somebody is with you: speech, eyes, blinks, brows, mood, breath, small
// head movement. Give it sound and it runs by itself; every input is optional.
struct Performer
{
    Mood mood;
    float energy = 1;     // how much the face moves while speaking
    float unevenness = 1; // real faces are never symmetrical
    float attention = 1;  // 1 keeps the eyes on the listener, 0 lets them wander
    Aim listener;         // where the other person's eyes are
    Aim carried;          // where the game's own animation already points the head; the eyes make up for it
    Expression out;

    explicit Performer(uint32_t s = 77) : seed(s ? s : 1), lean(rnd() < .5f ? -1.f : 1.f) {}

    // Look at something else for a moment, for example what is being talked about.
    void glance(Aim at, float seconds)
    {
        cue = at;
        cueFor = seconds;
        held = 0;
    }
    // Startle: 0 to 1.
    void flinch(float strength)
    {
        shock = std::max(shock, std::clamp(strength, 0.f, 1.f));
        shockAt = 0;
    }
    // `line` and `time` are optional. Without them the mouth follows the sound alone.
    void advance(const Heard& heard, float dt, const Line* line = nullptr, float time = 0)
    {
        // Same result at any frame rate.
        const int steps = std::clamp(int(std::ceil(dt / .0085f)), 1, 12);
        for (int i = 0; i < steps; ++i)
            step(heard, dt / steps, line, time - dt + dt * (i + 1) / steps);
        write();
    }

private:
    static float smooth(float x)
    {
        x = std::clamp(x, 0.f, 1.f);
        return x * x * (3 - 2 * x);
    }
    static float toward(float x, float want, float rate, float dt)
    {
        return x + (want - x) * (1 - std::exp(-dt * rate));
    }
    float rnd()
    {
        seed = seed * 1664525u + 1013904223u;
        return float(seed >> 8) / 16777216.f;
    }
    // Slow drift without a visible period.
    float drift(float hz, float phase) const
    {
        const float t = clock * hz * 6.2831853f;
        return .5f * std::sin(t + phase) + .3f * std::sin(t * 1.618f + phase * 2.3f)
               + .2f * std::sin(t * 2.71f + phase * 4.1f);
    }
    void blink()
    {
        if (lid > .32f)
            lid = 0;
    }
    void step(const Heard& s, float dt, const Line* line, float time)
    {
        clock += dt;
        const bool sounding = s.level > .25f && s.chance[0] < .6f;
        quiet = sounding ? 0 : quiet + dt;
        const float wasTalking = talk;
        talk = toward(talk, sounding ? 1.f : 0.f, sounding ? 18.f : 4.f, dt);

        // Mouth. Louder speech opens it further.
        Mouth m = line ? line->at(time) : mouth(s);
        const float force = .55f + .55f * s.level;
        m.jaw *= force;
        m.stretch *= force;
        m.lower *= force;
        auto follow = [&](float& x, float want, float up, float down)
        { x = toward(x, want * energy, want * energy > x ? up : down, dt); };
        const float quick = line ? 55.f : 34.f; // a known line is already smooth
        follow(lips.jaw, m.jaw, quick, quick * .8f);
        follow(lips.close, m.close, 60, 50);
        follow(lips.funnel, m.funnel, quick, quick * .7f);
        follow(lips.pucker, m.pucker, quick, quick * .7f);
        follow(lips.stretch, m.stretch, quick * .8f, quick * .6f);
        follow(lips.lower, m.lower, quick, quick * .7f);
        follow(lips.upper, m.upper, quick, quick * .7f);
        follow(lips.tuck, m.tuck, 60, 45);
        follow(lips.press, m.press, 60, 45);

        // Stress: louder than the last second or so.
        slow = toward(slow, s.level, 2.5f, dt);
        const float peak = std::clamp((s.level - slow) * 2.4f, 0.f, 1.f) * talk * energy;
        stress = toward(stress, peak, peak > stress ? 11.f : 3.2f, dt);
        // Not every stressed word gets the brows.
        if (peak > .3f && beat > .55f)
        {
            beat = 0;
            browBeat = rnd() < .6f ? .5f + .5f * rnd() : .1f;
            nodBeat = rnd() < .75f ? .6f + .6f * rnd() : -.35f;
        }
        beat += dt;

        // Breath: a quick one in before a phrase, a slow one otherwise.
        const float ahead = line ? line->untilSpeech(time) : 1.e6f;
        if (ahead < .42f)
        {
            // Taking a breath to speak is when people blink and look up at each other.
            if (inhale < 1 && rest > 1.5f && rnd() < .7f)
            {
                blink();
                rest = 0;
                nextBlink = 2.4f + 3.6f * rnd();
            }
            inhale = 1;
        }
        if (sounding)
            inhale = 0;
        air = toward(air,
                     inhale > 0   ? 1.f
                     : talk > .5f ? .15f
                                  : .45f + .4f * std::sin(clock * 1.55f),
                     inhale > 0 ? 7.f : 1.4f, dt);
        gasp = toward(gasp, inhale, inhale > gasp ? 9.f : 12.f, dt);

        // Moods arrive and leave slowly.
        auto ease = [&](float& x, float want) { x = toward(x, std::clamp(want, 0.f, 1.f), 3.4f, dt); };
        ease(feel.joy, mood.joy);
        ease(feel.anger, mood.anger);
        ease(feel.sadness, mood.sadness);
        ease(feel.fear, mood.fear);
        ease(feel.surprise, mood.surprise);
        ease(feel.disgust, mood.disgust);

        shockAt += dt;
        startle = shock * smooth(shockAt / .07f) * (1 - smooth((shockAt - .16f) / .55f));
        if (shock > 0 && shockAt > .8f)
            shock = 0;
        if (shock > 0 && shockAt < .05f)
            blink();

        eyes(dt, sounding, wasTalking);

        // Blinks: by the clock, at the end of a phrase, and with large eye movements.
        lid += dt;
        rest += dt;
        if (cueFor > 0)
            rest = std::min(rest, nextBlink - .1f);
        if (rest > nextBlink || (cueFor <= 0 && quiet > .12f && quiet - dt <= .12f && rest > 1.6f && rnd() < .5f))
        {
            blink();
            rest = 0;
            nextBlink = rnd() < .08f ? .32f : (2.2f + 4.2f * rnd()) * (1 - .35f * feel.fear);
        }
    }
    void eyes(float dt, bool sounding, float wasTalking)
    {
        held += dt;
        cueFor -= dt;
        Aim want;
        if (cueFor > 0)
        {
            want = cue;
            spot = {};
            away = false;
        }
        else
        {
            // People look away to think, mostly in pauses and as they begin, and back again to land the point.
            const bool begins = sounding && wasTalking < .1f, ends = quiet > .1f && quiet - dt <= .1f;
            if (held > hold || (begins && held > .35f) || (ends && held > .5f))
            {
                const float leave = std::clamp((1.2f - .8f * attention)
                                                       * (away       ? .12f
                                                          : ends     ? .62f
                                                          : begins   ? .3f
                                                          : sounding ? .22f
                                                                     : .34f)
                                                   + .5f * (1 - attention) + .18f * feel.sadness + .1f * feel.fear
                                                   - .2f * feel.anger,
                                               .02f, .95f);
                away = rnd() < leave;
                if (away)
                {
                    const float side = rnd() < .7f ? lean : -lean;
                    spot = {side * (9 + 11 * rnd()),
                            feel.sadness > .3f || rnd() < .55f ? -(5 + 9 * rnd()) : 3 + 6 * rnd()};
                    hold = .45f + .8f * rnd();
                }
                else
                {
                    // From one eye of the listener to the other, sometimes the mouth.
                    spot = {(rnd() < .5f ? -1.f : 1.f) * (.9f + .7f * rnd()), rnd() < .25f ? -3.f : .4f * rnd()};
                    hold = .5f + 1.5f * rnd();
                }
                held = 0;
            }
            want = {listener.yaw + spot.yaw, listener.pitch + spot.pitch};
        }
        // The eyes jump, then the head follows part of the way.
        const float wantYaw = std::clamp(want.yaw, -75.f, 75.f), wantPitch = std::clamp(want.pitch, -40.f, 40.f);
        if (std::hypot(wantYaw - goal.yaw, wantPitch - goal.pitch) > .4f && jump >= 1)
        {
            start = look;
            goal = {wantYaw, wantPitch};
            const float far = std::hypot(goal.yaw - start.yaw, goal.pitch - start.pitch);
            jumpTime = .021f + .0024f * far;
            jump = 0;
            if (far > 11 && cueFor <= 0 && rest > 1.4f && rnd() < .5f)
            {
                blink();
                rest = 0;
            }
        }
        jump = std::min(1.f, jump + dt / jumpTime);
        const float j = jump * jump * jump * (jump * (6 * jump - 15) + 10);
        look = {start.yaw + (goal.yaw - start.yaw) * j, start.pitch + (goal.pitch - start.pitch) * j};
        // Small shifts stay in the eyes. A long look brings the head along.
        const float far = std::hypot(goal.yaw - listener.yaw, goal.pitch - listener.pitch);
        const float share = cueFor > 0 ? .68f : .28f * smooth(far / 14);
        // Animation that already turns the head is only answered halfway, so that it stays what it was.
        const Aim still{std::clamp(listener.yaw - .5f * carried.yaw, -60.f, 60.f),
                        std::clamp(listener.pitch - .5f * carried.pitch, -30.f, 30.f)};
        turn(head.yaw, headSpeed.yaw, still.yaw * .8f + (goal.yaw - listener.yaw) * share, dt);
        turn(head.pitch, headSpeed.pitch, still.pitch * .7f + (goal.pitch - listener.pitch) * share * .8f, dt);
        nod = toward(nod, stress * nodBeat, 9, dt);
    }
    static void turn(float& x, float& v, float want, float dt)
    {
        constexpr float w = 8.5f;
        const float a = w * w * (want - x) - 2 * w * v;
        v += a * dt;
        x += v * dt;
    }
    void write()
    {
        using S = Shape;
        Expression e;
        auto both = [&](S left, S right, float x, float bias = 0)
        {
            e[left] += x * (1 + bias * lean * unevenness);
            e[right] += x * (1 - bias * lean * unevenness);
        };
        const Mood& f = feel;
        const float free = 1 - .55f * talk; // words need the mouth, so feelings give way there

        // Speech.
        e[S::JawOpen] += lips.jaw + .05f * gasp + (.05f * f.surprise + .12f * f.fear) * free
                         + .30f * f.surprise * f.surprise * free;
        e[S::MouthClose] += std::min(lips.close, e[S::JawOpen]);
        e[S::MouthFunnel] += lips.funnel;
        e[S::MouthPucker] += lips.pucker;
        both(S::MouthStretchL, S::MouthStretchR, lips.stretch, .10f);
        both(S::MouthLowerDownL, S::MouthLowerDownR, lips.lower, .14f);
        // An open mouth lifts the upper lip off the teeth a little.
        both(S::MouthUpperUpL, S::MouthUpperUpR, lips.upper + .6f * std::max(0.f, e[S::JawOpen] - e[S::MouthClose]),
             .18f);
        e[S::MouthRollLower] += lips.tuck + .12f * lips.press;
        e[S::MouthRollUpper] += .16f * lips.press;
        both(S::MouthPressL, S::MouthPressR, lips.press, .06f);

        // Feelings.
        both(S::MouthSmileL, S::MouthSmileR, .95f * f.joy * free, .13f);
        both(S::CheekSquintL, S::CheekSquintR, .75f * f.joy + .15f * f.disgust, .08f);
        both(S::EyeSquintL, S::EyeSquintR, .24f * f.joy + .62f * f.anger + .14f * f.sadness + .25f * f.disgust,
             .06f);
        both(S::MouthFrownL, S::MouthFrownR,
             (.46f * f.sadness + .04f * f.anger + .12f * f.fear) * (.35f + .65f * free), .10f);
        e[S::MouthShrugLower] += (.30f * f.sadness + .16f * f.anger) * free;
        both(S::MouthPressL, S::MouthPressR, .60f * f.anger * free, .08f);
        both(S::MouthStretchL, S::MouthStretchR, .70f * f.fear * free, .10f);
        both(S::NoseSneerL, S::NoseSneerR, .38f * f.anger + .62f * f.disgust + .06f * gasp, .22f);
        both(S::MouthUpperUpL, S::MouthUpperUpR, .34f * f.disgust * free, .25f);
        both(S::EyeWideL, S::EyeWideR, 1.0f * f.fear + .85f * f.surprise + .30f * f.anger, .05f);
        e[S::JawForward] += .16f * f.anger;

        // Brows: mood underneath, stressed words on top, never quite level.
        const float lift = stress * browBeat * (1 - .6f * f.anger);
        e[S::BrowInnerUp] += .80f * f.sadness + .95f * f.fear + .70f * f.surprise + .26f * f.joy
                             + (1 - f.anger) * (.34f * lift + .02f * (1 + drift(.13f, 1)));
        both(S::BrowOuterUpL, S::BrowOuterUpR,
             .25f * f.fear + .90f * f.surprise + .46f * lift + .04f * (1 + drift(.11f, 3)), .20f);
        both(S::BrowDownL, S::BrowDownR,
             1.15f * f.anger + .20f * f.sadness + .32f * f.disgust + .45f * f.fear
                 + (.10f * stress * (1 - browBeat) + .05f * (1 + drift(.09f, 5))) * (1 - f.joy),
             .16f);

        // Startle: lids, brows and lips tighten together, then let go.
        both(S::BrowDownL, S::BrowDownR, .85f * startle);
        both(S::EyeSquintL, S::EyeSquintR, 1.6f * startle);
        both(S::MouthStretchL, S::MouthStretchR, .45f * startle);
        both(S::CheekSquintL, S::CheekSquintR, .9f * startle);

        // A resting face is not a frozen one.
        const float alive = .035f * (1 - talk);
        both(S::MouthPressL, S::MouthPressR, alive * (1 + drift(.17f, 2)), .3f);
        e[drift(.05f, 7) > 0 ? S::MouthLeft : S::MouthRight] += .05f * std::fabs(drift(.05f, 7)) * unevenness;
        both(S::MouthDimpleL, S::MouthDimpleR, .05f * std::max(0.f, drift(.07f, 9)), .5f);

        // Head.
        e.headYaw = head.yaw + .9f * drift(.16f, 11) + 1.1f * talk * drift(.43f, 13);
        e.headPitch =
            head.pitch - 4.2f * nod + 1.1f * gasp + .6f * drift(.19f, 15) - 3.5f * f.sadness + 2.f * startle;
        e.headRoll =
            1.2f * drift(.12f, 17) + 1.4f * talk * drift(.31f, 19) + lean * (1.8f * f.sadness - .7f * f.anger);
        e.breath = std::clamp(air, 0.f, 1.f);

        // Eyes stay on their target while the head moves underneath.
        e.eyeYaw = std::clamp(look.yaw - e.headYaw - carried.yaw + .12f * drift(1.3f, 21), -32.f, 32.f);
        e.eyePitch = std::clamp(look.pitch - e.headPitch - carried.pitch + .10f * drift(1.1f, 23), -28.f, 24.f);
        const float y = e.eyeYaw / 32;
        e[S::EyeLookOutL] = e[S::EyeLookInR] = std::max(0.f, y);
        e[S::EyeLookInL] = e[S::EyeLookOutR] = std::max(0.f, -y);
        e[S::EyeLookUpL] = e[S::EyeLookUpR] = std::max(0.f, e.eyePitch / 24);
        e[S::EyeLookDownL] = e[S::EyeLookDownR] = std::max(0.f, -e.eyePitch / 28);

        // Lids shut fast and open slowly. Wide eyes and squints give way while they do.
        auto shut = [&](float t)
        {
            return t < .075f ? smooth(t / .075f) : t < .105f ? 1.f : 1 - smooth((t - .105f) / .19f);
        };
        const float bl = lid < .4f ? shut(lid) : 0,
                    br = lid < .4f ? shut(std::max(0.f, lid - .006f * unevenness)) : 0;
        const float droop = .05f + .10f * f.sadness; // a smile narrows the eyes from below, not from above
        // A lid that already follows a downward look has less far to go.
        auto close = [&](S blinkS, S wide, S squint, S down, float b)
        {
            e[blinkS] = std::clamp(droop * (1 - b) + b * (1 - .35f * e[down]) + .35f * startle, 0.f, 1.f);
            e[wide] *= 1 - b;
            e[squint] = e[squint] * (1 - .6f * b) + .12f * b;
        };
        close(S::EyeBlinkL, S::EyeWideL, S::EyeSquintL, S::EyeLookDownL, bl);
        close(S::EyeBlinkR, S::EyeWideR, S::EyeSquintR, S::EyeLookDownR, br);
        both(S::BrowDownL, S::BrowDownR, .05f * bl);

        for (float& x : e.shape)
            x = std::clamp(x, 0.f, 1.f);
        out = e;
    }

    uint32_t seed;
    float lean; // the side this person favours
    float clock = 0, talk = 0, slow = 0, quiet = 9, stress = 0, beat = 9, browBeat = 0, nodBeat = 0, nod = 0;
    float inhale = 0, gasp = 0, air = .4f;
    float lid = 9, rest = 0, nextBlink = 1.6f;
    float shock = 0, shockAt = 9, startle = 0;
    float held = 0, hold = .8f, cueFor = 0, jump = 1, jumpTime = .03f;
    bool away = false;
    Aim cue, spot, goal, start, look, head, headSpeed;
    Mouth lips;
    Mood feel;
};
} // namespace af
