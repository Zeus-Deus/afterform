#pragma once
#include "AFContactFrame.h"
namespace af
{
// Axes are +X forward, +Y right, +Z up, in cm, seconds and radians.
struct Rotor
{
    float x = 0, y = 0, z = 0, w = 1;
    Rotor operator*(Rotor b) const
    {
        return {w * b.x + x * b.w + y * b.z - z * b.y, w * b.y - x * b.z + y * b.w + z * b.x,
                w * b.z + x * b.y - y * b.x + z * b.w, w * b.w - x * b.x - y * b.y - z * b.z};
    }
    Point operator*(Point v) const
    {
        const Point u{x, y, z};
        return v + u.cross(u.cross(v) + v * w) * 2.f;
    }
    static Rotor about(Point axis, float angle)
    {
        const Point a = axis * std::sin(angle * .5f);
        return {a.x, a.y, a.z, std::cos(angle * .5f)};
    }
    static Rotor yaw(float a) { return about({0, 0, 1}, a); }
    static Rotor pitch(float a) { return about({0, 1, 0}, a); } // positive leans forward, toe down
    static Rotor roll(float a) { return about({1, 0, 0}, a); }
    static Rotor between(Point a, Point b)
    {
        a = a.unit({0, 0, -1});
        b = b.unit({0, 0, -1});
        const Point c = a.cross(b);
        const Rotor q{c.x, c.y, c.z, 1.f + a.dot(b)};
        const float n = std::sqrt(q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w);
        return n > 1.e-4f ? Rotor{q.x / n, q.y / n, q.z / n, q.w / n} : Rotor{0, 1, 0, 0};
    }
};
inline float wrapAngle(float a)
{
    return std::remainder(a, 6.2831853f);
}

// Side 0 is left (-Y). Rest positions come from the character's own bind pose.
struct Biped
{
    Point pelvis, spine, chest, head;
    Point hip[2], knee[2], ankle[2], shoulder[2], elbow[2], hand[2];
    // Where the sole meets the floor: back of the heel, and the last point to leave it.
    // Use the toe tip on a rigid foot, or the ball when the character has toe bones.
    Point heel[2], toe[2];
    // Optional: which way each palm faces in the bind pose. Zero leaves the hands as they come.
    Point palm[2]{};
    // Optional: the joint at the ball of the foot, for characters with toe bones. The shoe then
    // bends there while the toes stay down, instead of tipping over as one block.
    Point ball[2]{};
    bool toes = false;
    // Optional: how far the body reaches around each hip joint. Arms then swing around the hips and
    // thighs instead of through them. Zero leaves the arms alone.
    float girth = 0;
};
// Replace any of these to change the way someone walks.
struct GaitStyle
{
    float swagger = 1, armSwing = 1, bounce = 1, stepLength = 1, energy = 1;
    float width = .72f; // distance between the feet, relative to the hip joints
    float toeOut = .1f;
    float lift = 1;         // how high the feet come
    float patience = 1.22f; // longest time for two steps, seconds
};
struct Limb
{
    Point at;
    Rotor turn;
};
// How a particular person carries themselves right now. A trained model, a clip or a designer can
// fill this in; the solver still owns the feet, so nobody slides whatever the upper body does.
struct Manner
{
    Point pelvis;            // offset from a plain upright stance, in leg lengths
    Rotor hips, chest, head; // relative to the direction the character faces
    Point upperArm[2]{{0, -.1f, -1}, {0, .1f, -1}}, forearm[2]{{.2f, 0, -1}, {.2f, 0, -1}}; // in the chest
    float weight = 0;
};
// Steps that are not walking: a dance, a kick, a shuffle. Positions are on the floor, relative to
// where the character stands and faces, in leg lengths. A foot that is down never moves.
struct Footwork
{
    Point at[2]; // z is how high the foot is
    float yaw[2]{};
    bool down[2]{true, true};
    bool active = false;
};
// World transforms: vertex = at + turn * (bindVertex - bindJoint).
struct BodyPose
{
    Limb pelvis, spine, chest, head, thigh[2], shin[2], foot[2], upperArm[2], forearm[2], hand[2], toe[2];
};
// Ask a hand to be somewhere: a phone, a torch, a door handle. The arm works out the rest.
struct Reach
{
    Point at;   // wrist, world space
    Rotor turn; // the hand's rotation away from its bind pose
    float weight = 0;
};

// The game keeps deciding where a character goes. Advance with that position and heading.
struct Gait
{
    struct Foot
    {
        Point flat, from; // flat: ankle when the sole rests; from: ankle at toe-off
        float yaw = 0, fromYaw = 0, fromPitch = 0, u = 0, land = 0;
        bool swinging = false;
        Point goal, spot; // where the ankle is heading, and the foothold it settles on
        float goalYaw = 0;
        float tilt = 0, fromTilt = 0, goalTilt = 0; // pitch of the ground under the shoe
        float up = 0;   // the same for stepping up: lift first, then forward
        float down = 0; // 0 to 1: stepping down, so out first, then lower, and land on the ball
        float clear = 0, nudge = 0; // floor height to pass over; shift that keeps the sole off a step's edge
    };
    Biped rig;
    GaitStyle style;
    BodyPose pose;
    Foot foot[2];
    Reach reach[2];
    Manner manner;
    Footwork steps;
    Point nod; // extra head motion in radians: roll, pitch, yaw
    Point body, velocity;
    float facing = 0, spin = 0, phase = 0, amount = 0, clock = 0, reachError = 0;

    bool bind(const Biped& b, Point position, float yaw)
    {
        for (int i = 0; i < 2; ++i)
        {
            const float span = (b.knee[i] - b.hip[i]).norm() + (b.ankle[i] - b.knee[i]).norm();
            if (!std::isfinite(span) || span < 5 || (b.elbow[i] - b.shoulder[i]).norm() < 1
                || (b.hand[i] - b.elbow[i]).norm() < 1)
                return false;
        }
        rig = b;
        for (int i = 0; i < 2; ++i)
        {
            const Point d = b.toe[i] - b.heel[i];
            if (!(d.x * d.x + d.y * d.y > 1))
                return false;
            const float side = i ? 1.f : -1.f, angle = std::atan2(d.y, d.x);
            along[i] = Rotor::yaw(angle);
            trim[i] = side * style.toeOut - angle;
        }
        body = aim = position;
        facing = look = yaw;
        velocity = {};
        walking = stepping = false;
        steps = {};
        gaze = gazeSpeed = 0;
        spin = phase = amount = clock = drop = dropSpeed = lean = leanSpeed = steep = 0;
        for (int i = 0; i < 2; ++i)
        {
            foot[i] = {};
            foot[i].flat = stand(i);
            foot[i].yaw = yaw;
            arm[i] = armSpeed[i] = bend[i] = bendSpeed[i] = 0;
            aside[i] = asideSpeed[i] = {};
        }
        solve();
        return true;
    }

    // ground(x, y) returns floor height. Hold dt at or below 1/30 s.
    template <typename Ground> void advance(Point target, float targetYaw, float dt, Ground ground)
    {
        if (!(dt > 0 && dt <= .05f) || !target.finite() || !std::isfinite(targetYaw))
            return;
        clock += dt;
        // Fast travel and respawns are not steps.
        const float jump = legLength() * 1.5f;
        if ((target - body).sq() > jump * jump)
        {
            bind(rig, target, targetYaw);
            return;
        }
        const Point before = velocity;
        // A body has mass: it cannot start, stop or turn in a single frame. Following the
        // target's speed as well keeps it from trailing behind the game's own position.
        const Point pace = ((target - aim) / dt).limit(legLength() * 9);
        aim = target;
        spring(body.x, velocity.x, target.x, 7.5f, 1, dt, pace.x);
        spring(body.y, velocity.y, target.y, 7.5f, 1, dt, pace.y);
        spring(body.z, velocity.z, target.z, 9.f, 1, dt, pace.z);
        float turned = facing + wrapAngle(targetYaw - facing);
        spring(facing, spin, turned, 6.f, 1, dt);
        look = targetYaw;

        const float leg = legLength();
        const float speed = std::sqrt(velocity.x * velocity.x + velocity.y * velocity.y);
        const float effort = speed + std::abs(spin) * leg * .3f;
        amount += (sat(speed / (leg * .9f)) - amount) * (1 - std::exp(-dt * 7));
        // Stairs and steep slopes take shorter, quicker steps.
        float rise = 0;
        if (speed > leg * .1f)
        {
            const Point far = Point{velocity.x, velocity.y, 0} * (leg * .7f / speed);
            rise = std::abs(ground(body.x + far.x, body.y + far.y) - ground(body.x - far.x, body.y - far.y)) / (leg * 1.4f);
        }
        steep += (sat(rise / .5f) - steep) * (1 - std::exp(-dt * 9));
        const float step = leg * (.34f + .33f * speed / leg) * style.stepLength * (1 - .42f * steep);
        const float period = std::clamp(2 * step / std::max(effort, 1.f), .72f - .12f * steep, style.patience);
        duty = .64f - .03f * amount;

        const bool airborne = foot[0].swinging || foot[1].swinging;
        const bool travelling = effort > 7.f;
        if (!airborne)
        {
            // Lift whichever foot is further from where it belongs, then keep alternating.
            const float a = strain(0), b = strain(1);
            if (!travelling)
            {
                if (std::max(a, b) > leg * .055f)
                    phase = wrap01((a > b ? 0.f : .5f) + duty);
            }
            else if (!walking)
            {
                // The foot on the inside opens a turn. The other one would have to cross over.
                const float to = wrapAngle(targetYaw - facing);
                const bool left = std::abs(to) > .5f ? to < 0 : a >= b;
                phase = wrap01((left ? 0.f : .5f) + duty);
            }
        }
        walking = travelling;
        // A foot that is being left behind, on stairs or in a sharp turn, makes the next step come sooner.
        float late = 0;
        for (int i = 0; i < 2; ++i)
            if (!foot[i].swinging && speed > 1)
            {
                const Point d = body + Rotor::yaw(facing) * Point{rig.pelvis.x, lane(i), 0} - foot[i].flat;
                late = std::max(late, std::sqrt(d.x * d.x + d.y * d.y));
            }
        const float usual = step * (steep > .3f ? .45f : .5f), rushed = sat((late - usual) / (leg * .25f));
        const float rate = (1 + std::max(1.2f * steep, 2.5f * sat(1 - 3 * steep)) * rushed) / period;
        const bool closing = !travelling && (airborne || strain(0) > leg * .055f || strain(1) > leg * .055f);
        if (travelling || closing)
            phase = wrap01(phase + dt * rate);

        if (steps.active || stepping)
            dance(dt, ground);
        else
            for (int i = 0; i < 2; ++i)
            {
                Foot& f = foot[i];
                const float p = local(i);
                if (p >= duty && (travelling || closing) && !f.swinging && !foot[1 - i].swinging)
                {
                    f.from = ankleOf(f, p, i);
                    f.fromPitch = pitchOf(p, f.down);
                    f.fromYaw = f.yaw;
                    f.fromTilt = f.tilt;
                    f.clear = f.flat.z - rig.ankle[i].z;
                    f.nudge = f.down = f.up = 0;
                    f.swinging = true;
                }
                if (!f.swinging)
                {
                    // Nobody's hip turns further than this. The shoe pivots on its ball instead.
                    const float twist = wrapAngle(facing - f.yaw), extra = twist - std::clamp(twist, -.5f, .5f);
                    if (extra != 0)
                    {
                        const Point ball = (rig.toes ? rig.ball[i] : mix(rig.heel[i], rig.toe[i], .7f)) - rig.ankle[i];
                        const Point was = Rotor::yaw(f.yaw + trim[i]) * Point{ball.x, ball.y, 0};
                        f.yaw += extra;
                        f.flat += was - Rotor::yaw(f.yaw + trim[i]) * Point{ball.x, ball.y, 0};
                    }
                    continue;
                }
                const float u = p >= duty ? (p - duty) / (1 - duty) : 1.f;
                const float left = (1 - std::min(u, 1.f)) * (1 - duty) * period;
                if (u < .82f)
                {
                    const float ahead = facing + spin * (left + .12f);
                    const Rotor r = Rotor::yaw(ahead);
                    Point offset{rig.pelvis.x, lane(i), 0};
                    Point g = body + velocity * left + r * offset;
                    if (speed > 1)
                        g += Point{velocity.x, velocity.y, 0} * (.47f * step / speed * sat(speed / (leg * .3f)));
                    // Setting off or catching up takes several ordinary steps, never one long lunge.
                    const float going = std::min(speed, std::sqrt(pace.x * pace.x + pace.y * pace.y));
                    const float most = std::max(leg * (.34f + .33f * going / leg) * style.stepLength * (1 - .42f * steep), going * period * .5f) * 1.04f;
                    Point stride = g - foot[1 - i].flat - r * Point{0, lane(i) - lane(1 - i), 0};
                    stride.z = 0;
                    const float length = stride.norm();
                    if (length > most)
                        g += stride * (most / length - 1);
                    // In a turn the new step goes beside the standing shoe, not onto it.
                    const float side = i ? 1.f : -1.f;
                    const float apart = (conjugate(r) * (g - foot[1 - i].flat)).y * side;
                    const float least = std::min(std::abs(lane(1) - lane(0)), std::abs(rig.hip[1].y - rig.hip[0].y))
                                        * (.6f + .55f * sat(std::abs(spin) / 1.5f));
                    if (apart < least)
                        g += r * Point{0, side * std::min(least - apart, leg * .4f) * sat(std::abs(spin) / .6f), 0};
                    // Never further from the hip than a leg can comfortably go.
                    Point hip = g - (body + velocity * left + r * offset);
                    hip.z = 0;
                    const float far = std::max(leg * .42f, .55f * step);
                    if (hip.norm() > far)
                        g += hip * (far / hip.norm() - 1);
                    f.goalYaw = ahead;
                    foothold(f, i, g, foot[1 - i].flat, steep > .3f ? most * 1.1f : 1.e9f, dt, ground);
                    const float fall = f.from.z - f.goal.z - leg * .06f - (std::abs(f.goalTilt) > .02f ? leg : 0.f);
                    const float climb = f.goal.z - f.from.z - leg * .06f - (std::abs(f.goalTilt) > .02f ? leg : 0.f);
                    f.up += (sat(climb / (leg * .08f)) * amount - f.up) * (f.u > 0 ? 1 - std::exp(-dt * 28) : 1.f);
                    f.down += (sat(fall / (leg * .08f)) * amount - f.down) * (1 - std::exp(-dt * 28));
                }
                else
                    f.goal = mix(f.goal, f.spot, std::min(1.f, (u - f.u) / std::max(1 - f.u, 1.e-3f)));
                // Follow the shoe along its own path, so it rises before a step and not inside it.
                float over = -1.e9f, here = -1.e9f;
                for (int n = 0; n < 5; ++n)
                {
                    const Swing at = swing(f, i, std::min(1.f, u + n * .035f));
                    const Rotor turn = Rotor::yaw(at.yaw + trim[i]) * peel(i, at.pitch + at.tilt);
                    for (int end = 0; end < 2; ++end)
                    {
                        const Point tip = at.ankle + turn * (end ? toeOf(at, i, u) : rig.heel[i] - rig.ankle[i]);
                        const float z = ground(tip.x, tip.y);
                        over = std::max(over, z);
                        if (!n)
                            here = std::max(here, z);
                    }
                }
                f.clear = std::max(here, f.clear + (over - f.clear) * (1 - std::exp(-dt * 32)));
                f.u = u;
                if (u >= 1.f)
                {
                    f.swinging = false;
                    f.flat = f.goal;
                    f.yaw = f.goalYaw;
                    f.tilt = f.goalTilt;
                    f.land = amount;
                }
            }

        // Arms and trunk follow through instead of copying the leg clock exactly.
        const float w = 6.2831853f * phase;
        for (int i = 0; i < 2; ++i)
        {
            const float side = i ? 1.f : -1.f;
            const float drive = side * std::cos(w + .22f) * .34f * amount * style.armSwing;
            spring(arm[i], armSpeed[i], drive + .03f, 20.f, .7f, dt);
            spring(bend[i], bendSpeed[i], .16f + .16f * amount + .5f * std::max(0.f, arm[i]), 16.f, .8f, dt);
        }
        const Rotor away = Rotor::yaw(-facing);
        const Point push = away * ((velocity - before) / dt);
        spring(lean, leanSpeed, std::clamp(push.x * .00035f, -.09f, .09f) + .035f * amount, 8.f, .8f, dt);
        solve(dt);
    }
    void advance(Point target, float targetYaw, float dt)
    {
        advance(target, targetYaw, dt, [&](float, float) { return target.z; });
    }

    // Move everything by the same amount without taking a step: a lift, a boat, a new world origin.
    void shift(Point by)
    {
        body += by;
        aim += by;
        for (int i = 0; i < 2; ++i)
        {
            foot[i].flat += by;
            foot[i].from += by;
            foot[i].goal += by;
            foot[i].spot += by;
            foot[i].clear += by.z;
            reach[i].at += by;
        }
    }

    // Is this shoe on the ground, walking or dancing?
    bool grounded(int i) const { return stepping ? tread[i] < .5f && air[i] < .3f : !foot[i].swinging; }

    float legLength() const { return (rig.knee[0] - rig.hip[0]).norm() + (rig.ankle[0] - rig.knee[0]).norm(); }

private:
    // Lay the sole on the ground at g: flat, tilted on a slope, or moved clear of an edge.
    template <typename Ground> void foothold(Foot& f, int i, Point g, Point other, float most, float dt, Ground ground)
    {
        const Rotor turn = Rotor::yaw(f.goalYaw + trim[i]);
        const Point back = turn * (rig.heel[i] - rig.ankle[i]), front = turn * (rig.toe[i] - rig.ankle[i]);
        const Point way = Point{front.x - back.x, front.y - back.y, 0}.unit({1, 0, 0});
        const float length = std::max((Point{front.x - back.x, front.y - back.y, 0}).norm(), 1.f);
        float low = 0, high = 0, middle = 0;
        auto even = [&](float shift)
        {
            const Point a = g + back + way * shift, b = g + front + way * shift, m = mix(a, b, .5f);
            low = ground(a.x, a.y);
            high = ground(b.x, b.y);
            middle = ground(m.x, m.y);
            // An edge right behind the heel or in front of the toe is too close.
            const Point spare = way * (length * .07f);
            const float slope = (high - low) * .07f, room = length * .05f;
            return std::abs(middle - (low + high) * .5f) < length * .06f && std::abs(high - low) < length * .7f
                   && std::abs(ground(a.x - spare.x, a.y - spare.y) - low + slope) < room
                   && std::abs(ground(b.x + spare.x, b.y + spare.y) - high - slope) < room;
        };
        // The nearest level place, but not one that needs a lunge if there is another.
        float want = 0, best = 1.e9f;
        for (int k = 0; k <= 16; ++k)
        {
            const float shift = length * .06f * ((k + 1) / 2) * (k & 1 ? 1.f : -1.f);
            if (!even(shift))
                continue;
            Point stride = g + way * shift - other;
            stride.z = 0;
            const float cost = std::abs(shift) + 3 * std::max(0.f, stride.norm() - most) + .3f * std::abs(shift - f.nudge);
            if (cost < best)
            {
                best = cost;
                want = shift;
            }
            if (k == 0 && most > 1.e8f)
                break;
        }
        f.nudge += (want - f.nudge) * (1 - std::exp(-dt * 28));
        auto rest = [&](float shift)
        {
            const bool level = even(shift);
            f.goalTilt = level ? -std::atan2(high - low, length) : 0.f;
            Point at = g + way * shift;
            const Point sole = (rig.heel[i] + rig.toe[i]) * .5f;
            at.z = level && f.goalTilt != 0 ? middle + (peel(i, f.goalTilt) * (rig.ankle[i] - sole)).z
                                            : std::max(middle, std::max(low, high)) + rig.ankle[i].z - sole.z;
            return at;
        };
        f.goal = rest(f.nudge);
        f.spot = rest(want);
    }
    bool stepping = false;
    float air[2]{}, tread[2]{}, hurry[2]{};
    // Follow the asked-for steps with real contacts: lift, travel, plant, stay.
    template <typename Ground> void dance(float dt, Ground ground)
    {
        const Rotor root = Rotor::yaw(facing);
        const float leg = legLength();
        if (!stepping)
            for (int i = 0; i < 2; ++i)
            {
                foot[i].flat = foot[i].swinging ? pose.foot[i].at : foot[i].flat;
                foot[i].swinging = false;
                air[i] = tread[i] = hurry[i] = 0;
            }
        stepping = true;
        bool home = true;
        for (int i = 0; i < 2; ++i)
        {
            Foot& f = foot[i];
            Point goal = steps.active ? body + root * Point{steps.at[i].x * leg, steps.at[i].y * leg, 0} : stand(i);
            const float turn = steps.active ? facing + steps.yaw[i] : facing;
            Point way = goal - f.flat;
            way.z = 0;
            const float off = way.norm();
            const bool other = tread[1 - i] < .5f;
            // Too far from where the dance has this foot: take a small step to get there.
            if (tread[i] < .5f && off > leg * (steps.active ? .10f : .05f) && other)
                hurry[i] = .26f;
            hurry[i] = std::max(0.f, hurry[i] - dt);
            const bool up = hurry[i] > 0 || (steps.active && !steps.down[i]);
            home = home && !up && off < leg * .06f;
            if (up)
            {
                const float k = 1 - std::exp(-dt * 20);
                f.flat += way * k;
                f.yaw += wrapAngle(turn - f.yaw) * k;
            }
            const float floor = ground(f.flat.x, f.flat.y) + rig.ankle[i].z;
            f.flat.z = floor;
            const float want =
                !up ? 0.f : std::max(steps.active ? steps.at[i].z * leg : 0.f, hurry[i] > 0 ? 3.f : 1.2f);
            air[i] += (want - air[i]) * (1 - std::exp(-dt * (up ? 18 : 30)));
            tread[i] = up ? 1.f : 0.f;
        }
        if (!steps.active && home && air[0] < .1f && air[1] < .1f)
        {
            stepping = false;
            phase = duty * .5f;
        }
    }
    float arm[2]{}, armSpeed[2]{}, bend[2]{}, bendSpeed[2]{};
    float drop = 0, dropSpeed = 0, lean = 0, leanSpeed = 0, look = 0, duty = .62f, steep = 0, gaze = 0, gazeSpeed = 0;
    Point aside[2], asideSpeed[2]; // how far each hand is held away from the hips
    bool walking = false;
    Point aim;

    static float wrap01(float x) { return x - std::floor(x); }
    static void spring(float& x, float& v, float goal, float omega, float damping, float dt, float pace = 0)
    {
        const float f = 1 + 2 * dt * damping * omega, k = omega * omega * dt;
        v = (v + k * (goal - x) + (f - 1) * pace) / (f + k * dt);
        x += v * dt;
    }
    Rotor along[2];
    float trim[2]{};
    // A relaxed stance is a little wider than a walk.
    float lane(int i) const
    {
        return rig.pelvis.y + (rig.hip[i].y - rig.pelvis.y) * (1 + (style.width - 1) * amount);
    }
    float local(int i) const { return wrap01(phase + (i ? .5f : 0.f)); }
    Point stand(int i) const
    {
        Point p = body + Rotor::yaw(facing) * Point{rig.pelvis.x, lane(i), 0};
        p.z = body.z + rig.ankle[i].z;
        return p;
    }
    float strain(int i) const
    {
        Point d = foot[i].flat - stand(i);
        d.z = 0;
        return d.norm() + std::abs(wrapAngle(foot[i].yaw - facing)) * legLength() * .22f;
    }
    // Heel strike, flat, then the heel peels away while the ball stays put.
    float pitchOf(float p, float down = 0) const
    {
        const float strike = (-.27f + .57f * down) * amount;
        if (p < .1f)
            return strike * (1 - ease(p / .1f));
        return .86f * amount * std::pow(sat((p - .38f) / (duty - .38f)), 1.7f);
    }
    // How much of the pitch is taken by the bend across the toes.
    float flex(float pitch) const { return rig.toes ? std::clamp(pitch, 0.f, .62f) : 0.f; }
    Point pivoted(Point flat, float yaw, float pitch, int i, float tilt = 0) const
    {
        const Rotor turn = Rotor::yaw(yaw + trim[i]);
        const float hinge = flex(pitch), rest = pitch - hinge;
        Point at = {0, 0, 0};
        if (hinge > 0)
        {
            const Point pivot = rig.ball[i] - rig.ankle[i];
            at = pivot - peel(i, hinge) * pivot;
        }
        const Point pivot = (rest > 0 ? rig.toe[i] : rig.heel[i]) - rig.ankle[i];
        at = pivot + peel(i, rest) * (at - pivot);
        return flat + turn * (tilt != 0 ? peel(i, tilt) * at : at);
    }
    struct Swing
    {
        Point ankle;
        float pitch, yaw, tilt;
    };
    // The shoe u of the way through its step, before it is lifted over anything.
    Swing swing(const Foot& f, int i, float u) const
    {
        const float s = ease(u), strike = pitchOf(0, f.down);
        Swing at;
        at.pitch = f.fromPitch * (1 - ease(u * 1.55f)) + strike * ease((u - .45f) / .55f);
        at.yaw = f.fromYaw + wrapAngle(f.goalYaw - f.fromYaw) * s;
        at.tilt = f.fromTilt + (f.goalTilt - f.fromTilt) * s;
        const Point end = pivoted(f.goal, f.goalYaw, strike, i, f.goalTilt);
        Point way = end - f.from;
        way.z = 0;
        const float even = s * .72f + u * .28f;
        const float out = even + (ease(u / .72f) - even) * f.down + (ease((u - .2f) / .8f) - even) * f.up;
        const float rise = even + (ease((u - .4f) / .6f) - even) * f.down + (ease(u / .55f) - even) * f.up;
        at.ankle = mix(f.from, end, out);
        at.ankle.z = f.from.z + (end.z - f.from.z) * rise
                     + std::sin(3.1415927f * std::pow(u, .85f)) * (1.2f + .035f * way.norm()) * style.lift;
        return at;
    }
    // A bent toe is higher than a stiff one would be.
    Point toeOf(const Swing& at, int i, float u) const
    {
        if (!rig.toes)
            return rig.toe[i] - rig.ankle[i];
        const float relax = flex(at.pitch) * (1 - .8f * ease(u * 3));
        return rig.ball[i] - rig.ankle[i] + peel(i, -relax) * (rig.toe[i] - rig.ball[i]);
    }
    // Pitch about the shoe's own width, whichever way it points in the bind pose.
    Rotor peel(int i, float pitch) const { return Rotor::about(along[i] * Point{0, 1, 0}, pitch); }
    Point ankleOf(const Foot& f, float p, int i) const { return pivoted(f.flat, f.yaw, pitchOf(p, f.down), i, f.tilt); }

    void bone(Limb& upper, Limb& lower, Point a, Point c, Point b0, Point m0, Point e0, Point pole, Rotor frame)
    {
        const Point r0 = m0 - b0, r1 = e0 - m0;
        const float A = r0.norm(), B = r1.norm();
        Point d = c - a;
        const float span = d.norm(), l = std::clamp(span, std::abs(A - B) + .1f, (A + B) * .9995f);
        reachError = std::max(reachError, span - l);
        const Point axis = d.unit({0, 0, -1});
        const float fore = (l * l + A * A - B * B) / (2 * l);
        const Point side = (pole - axis * pole.dot(axis)).unit({1, 0, 0});
        const Point mid = a + axis * fore + side * std::sqrt(std::max(0.f, A * A - fore * fore));
        upper = {a, Rotor::between(frame * r0, mid - a) * frame};
        lower = {mid, Rotor::between(frame * r1, a + axis * l - mid) * frame};
    }

    void solve(float dt = 0)
    {
        const float w = 6.2831853f * phase, mid = w - 6.2831853f * .31f, k = amount;
        const float idle = 1 - amount, breath = std::sin(clock * 1.55f), shift = std::sin(clock * .52f);
        const Rotor root = Rotor::yaw(facing);
        reachError = 0;

        // Feet first. The rest of the body has to work with where they are.
        Point ankles[2];
        float toward[2];
        for (int i = 0; i < 2; ++i)
        {
            const Foot& f = foot[i];
            float pitch, yaw, tilt = f.tilt;
            if (stepping)
            {
                // A lifted foot leaves heel first and hangs a little toe-down.
                pitch = std::clamp(air[i] * .045f, 0.f, .5f);
                yaw = f.yaw;
                tilt = 0;
                ankles[i] = pivoted(f.flat, yaw, pitch, i);
                ankles[i].z += air[i] * .45f;
            }
            else if (!f.swinging)
            {
                const float p = local(i);
                pitch = walking ? pitchOf(p, f.down) : 0;
                yaw = f.yaw;
                ankles[i] = pivoted(f.flat, yaw, pitch, i, tilt);
            }
            else
            {
                const float u = sat(f.u);
                const Swing at = swing(f, i, u);
                pitch = at.pitch;
                yaw = at.yaw;
                tilt = at.tilt;
                ankles[i] = at.ankle;
                // Keep both ends of the sole off the floor it is passing over.
                const float floor = f.clear;
                for (int end = 0; end < 2; ++end)
                {
                    const Point lever = end ? toeOf(at, i, u) : rig.heel[i] - rig.ankle[i];
                    const float z = ankles[i].z + (peel(i, pitch + tilt) * lever).z;
                    const float gap = floor + .9f * std::sin(3.1415927f * u) - z;
                    if (gap > 0)
                        ankles[i].z += gap;
                }
            }
            pose.foot[i] = {ankles[i], Rotor::yaw(yaw + trim[i]) * peel(i, pitch + tilt)};
            const float hinge = f.swinging ? flex(pitch) * (1 - .8f * ease(f.u * 3)) : flex(pitch);
            const Rotor turn = pose.foot[i].turn;
            pose.toe[i] = {ankles[i] + turn * (rig.ball[i] - rig.ankle[i]), turn * peel(i, -hinge)};
            toward[i] = yaw;
        }

        const float sway = std::cos(mid) * -1.f; // toward the standing leg
        const float own = sat(manner.weight);
        Rotor hips = root * Rotor::yaw(.095f * k * style.swagger * std::cos(w))
                     * Rotor::roll(-.055f * k * style.swagger * std::cos(mid) + .012f * idle * shift)
                     * Rotor::pitch(lean * .35f);
        Point p = body + root * Point{rig.pelvis.x, rig.pelvis.y, rig.pelvis.z};
        p += root * Point{0, 2.1f * k * style.swagger * sway + 1.3f * idle * shift, 0};
        p.z += style.bounce * k * 1.5f * std::cos(2 * mid) - .6f * k - .35f;
        if (own > 0)
        {
            hips = blend(hips, root * manner.hips, own);
            const Point there = body + root * (rig.pelvis + manner.pelvis * legLength());
            p = mix(p, there, own);
        }
        float want = 0;
        for (int i = 0; i < 2; ++i)
        {
            const Point h = p + hips * (rig.hip[i] - rig.pelvis);
            const float span = ((rig.knee[i] - rig.hip[i]).norm() + (rig.ankle[i] - rig.knee[i]).norm()) * .9975f;
            const float dx = h.x - ankles[i].x, dy = h.y - ankles[i].y;
            const float top = ankles[i].z + std::sqrt(std::max(1.f, span * span - dx * dx - dy * dy));
            want = std::max(want, h.z - top);
        }
        if (dt > 0)
            spring(drop, dropSpeed, want, 26.f, 1, dt);
        p.z -= std::max(drop, want);
        pose.pelvis = {p, hips};

        Rotor chest = root * Rotor::yaw(-.085f * k * style.swagger * std::cos(w - .15f))
                      * Rotor::roll(.022f * k * std::cos(mid) - .01f * idle * shift)
                      * Rotor::pitch(lean + .008f * breath * style.energy);
        if (own > 0)
            chest = blend(chest, root * Rotor::pitch(lean * .5f) * manner.chest, own);
        const Rotor middle = blend(hips, chest);
        pose.spine = {p + hips * (rig.spine - rig.pelvis), middle};
        pose.chest = {pose.spine.at + middle * (rig.chest - rig.spine), chest};
        // The eyes go first when turning and stay level while the trunk moves.
        const float glance = std::clamp(wrapAngle(look - facing), -.85f, .85f)
                             + idle * (.10f * std::sin(clock * .37f + .6f) + .05f * std::sin(clock * .91f));
        if (dt > 0)
            spring(gaze, gazeSpeed, glance, 9.f, 1, dt);
        Rotor head = root * Rotor::yaw(gaze + nod.z)
                     * Rotor::pitch(lean * .15f + .012f * std::sin(clock * .7f) + nod.y) * Rotor::roll(nod.x);
        if (own > 0)
            head = blend(head, root * Rotor::yaw(gaze * .6f + nod.z) * Rotor::pitch(nod.y) * manner.head, own);
        pose.head = {pose.chest.at + chest * (rig.head - rig.chest), head};

        for (int i = 0; i < 2; ++i)
        {
            const float side = i ? 1.f : -1.f;
            const Point hipAt = p + hips * (rig.hip[i] - rig.pelvis);
            const Point knee = Rotor::yaw(facing + .5f * wrapAngle(toward[i] - facing)) * Point{1, side * .06f, 0};
            bone(pose.thigh[i], pose.shin[i], hipAt, ankles[i], rig.hip[i], rig.knee[i], rig.ankle[i], knee, hips);

            const Point at = pose.chest.at + chest * (rig.shoulder[i] - rig.chest);
            Point hang = Rotor::pitch(-arm[i]) * Point{0, side * .115f, -1};
            Point fore = Rotor::pitch(-arm[i] - bend[i]) * Point{0, side * (.10f - .16f * bend[i]), -1};
            const Point r0 = rig.elbow[i] - rig.shoulder[i], r1 = rig.hand[i] - rig.elbow[i];
            if (own > 0)
            {
                hang = mix(hang.unit({0, 0, -1}), manner.upperArm[i], own);
                fore = mix(fore.unit({0, 0, -1}), manner.forearm[i], own);
            }
            const Rotor upper = chest * Rotor::between(r0, hang);
            Rotor lower = chest * Rotor::between(r1, fore);
            pose.upperArm[i] = {at, upper};
            // Turn the palm toward the thigh; the forearm shares half of the twist.
            float twist = 0;
            if (rig.palm[i].sq() > 0)
            {
                const Point axis = (lower * r1).unit({0, 0, -1});
                Point a = lower * rig.palm[i], b = chest * Point{-.25f, -side, 0};
                a = (a - axis * a.dot(axis)).unit({0, 1, 0});
                b = (b - axis * b.dot(axis)).unit({0, 1, 0});
                twist = std::clamp(std::atan2(axis.dot(a.cross(b)), a.dot(b)), -1.4f, 1.4f);
                lower = Rotor::about(axis, twist * .5f) * lower;
                twist *= .5f;
            }
            pose.forearm[i] = {at + upper * r0, lower};
            // A loose wrist trails the forearm by a few degrees.
            pose.hand[i] = {pose.forearm[i].at + lower * r1,
                            Rotor::about((lower * r1).unit({0, 0, -1}), twist) * lower
                                * Rotor::pitch(std::clamp(armSpeed[i] * .05f, -.12f, .12f))};
            if (rig.girth > 0)
                skirt(i, at, r0, r1, dt);
            if (reach[i].weight > 0)
                hold(i, at, r0, r1, chest);
        }
    }
    // Signed distance to the hips and thighs, blended so there is no corner to jump over.
    float outside(Point p) const
    {
        const float soft = rig.girth * .35f;
        auto cone = [&](Point a, Point b, float ra, float rb)
        {
            const Point d = b - a;
            const float t = sat((p - a).dot(d) / std::max(d.sq(), 1.f));
            return (p - a - d * t).norm() - (ra + (rb - ra) * t);
        };
        float d = cone(pose.thigh[0].at, pose.thigh[1].at, rig.girth, rig.girth);
        for (int i = 0; i < 2; ++i)
        {
            const float e = cone(pose.thigh[i].at, pose.shin[i].at, rig.girth, rig.girth * .55f);
            const float h = std::max(soft - std::abs(d - e), 0.f) / soft;
            d = std::min(d, e) - h * h * soft * .25f;
        }
        return d;
    }
    // Move the arm around the body. It gives way before it touches, so there is no bump.
    void skirt(int i, Point at, Point r0, Point r1, float dt)
    {
        const float a = r0.norm(), b = r1.norm(), palm = b * .7f, skin = b * .10f, ease_ = b * .10f;
        const Point out = Rotor::yaw(facing) * Point{0, i ? 1.f : -1.f, 0};
        const Point elbow = pose.forearm[i].at, wrist = pose.hand[i].at;
        const Point along_ = pose.hand[i].turn * r1.unit({0, 0, -1}) * palm;
        // Start from where the arm was held a moment ago and relax, then make sure that is enough.
        const Rotor root = Rotor::yaw(facing);
        const Point held = aside[i];
        Point move;
        for (int pass = 0; pass < 6; ++pass)
        {
            Point push;
            float worst = 0;
            for (float k : {.5f, 1.f, 1.35f, 1.7f})
            {
                // Forearm points move less than the hand when the wrist is shifted.
                const float share = std::min(k, 1.f);
                const Point p = (k <= 1 ? mix(elbow, wrist, k) : wrist + along_ * ((k - 1) / .7f)) + move * share;
                const float gap = outside(p) - skin;
                if (gap > ease_)
                    continue;
                const float need = (gap < -ease_ ? -gap : (ease_ - gap) * (ease_ - gap) / (4 * ease_)) / share;
                if (need <= worst)
                    continue;
                const float e = b * .01f;
                const Point n{outside(p + Point{e, 0, 0}) - outside(p - Point{e, 0, 0}),
                              outside(p + Point{0, e, 0}) - outside(p - Point{0, e, 0}), 0};
                worst = need;
                push = (n.unit(out) + out * .5f).unit(out) * need;
            }
            if (worst <= 0)
                break;
            move += push;
        }
        Point want = conjugate(root) * move;
        if (dt > 0)
        {
            spring(aside[i].x, asideSpeed[i].x, want.x, 26.f, 1, dt);
            spring(aside[i].y, asideSpeed[i].y, want.y, 26.f, 1, dt);
            // The margin takes up what the spring lags behind, except for the last part of it.
            const Point short_ = want - aside[i];
            const float slack = skin + ease_ * .5f, miss = short_.norm();
            if (want.sq() > held.sq() && miss > slack)
                aside[i] += short_ * (1 - slack / miss);
        }
        else
            aside[i] = want;
        move = root * aside[i];
        if (move.sq() < 1.e-6f)
            return;
        // Same elbow side as before; both bones only turn as far as they have to.
        const Point line = (wrist + move - at).limit((a + b) * .999f);
        const float d = std::max(line.norm(), std::abs(a - b) + .1f);
        const Point way = line.unit({0, 0, -1});
        Point bend_ = elbow - at;
        bend_ = (bend_ - way * bend_.dot(way)).unit(out);
        const float x = (a * a + d * d - b * b) / (2 * d), y = std::sqrt(std::max(a * a - x * x, 0.f));
        const Point to = at + way * x + bend_ * y, end = at + way * d;
        pose.upperArm[i].turn = Rotor::between(elbow - at, to - at) * pose.upperArm[i].turn;
        pose.forearm[i] = {to, Rotor::between(wrist - elbow, end - to) * pose.forearm[i].turn};
        pose.hand[i].at = end;
    }
    // Bring a hand to its target, elbow down and out, and share the wrist's twist with the forearm.
    void hold(int i, Point at, Point r0, Point r1, Rotor chest)
    {
        const float side = i ? 1.f : -1.f, k = ease(reach[i].weight);
        const Point goal = mix(pose.hand[i].at, reach[i].at, k);
        const Rotor turn = blend(pose.hand[i].turn, reach[i].turn, k);
        const Point pole = Rotor::yaw(facing) * Point{-.35f, side * .5f, -1};
        const float before = reachError;
        Limb upper, lower;
        bone(upper, lower, at, goal, Point{}, r0, r0 + r1, pole, chest);
        reachError = before; // an arm that is too short is the caller's to notice, see handError
        const Point axis = (lower.turn * r1).unit({0, 0, -1});
        const Point any = std::abs(axis.z) < .9f ? Point{0, 0, 1} : Point{1, 0, 0};
        const Point a = axis.cross(any).unit({0, 1, 0});
        // Same material direction seen by both bones, measured around the forearm.
        const Point local = conjugate(lower.turn) * a;
        Point b = turn * local;
        b = (b - axis * b.dot(axis)).unit(a);
        const float twist = std::clamp(std::atan2(axis.dot(a.cross(b)), a.dot(b)), -2.2f, 2.2f);
        lower.turn = Rotor::about(axis, twist * .6f) * lower.turn;
        pose.upperArm[i] = {at, blend(pose.upperArm[i].turn, upper.turn, k)};
        pose.forearm[i] = {at + pose.upperArm[i].turn * r0, blend(pose.forearm[i].turn, lower.turn, k)};
        pose.hand[i] = {pose.forearm[i].at + pose.forearm[i].turn * r1, turn};
        handError[i] = (pose.hand[i].at - goal).norm();
    }

public:
    float handError[2]{};
    static Rotor conjugate(Rotor r) { return {-r.x, -r.y, -r.z, r.w}; }
    static Rotor blend(Rotor a, Rotor b, float t = .5f)
    {
        const float s = a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w < 0 ? -1.f : 1.f;
        const float u = 1 - t;
        t *= s;
        Rotor q{a.x * u + t * b.x, a.y * u + t * b.y, a.z * u + t * b.z, a.w * u + t * b.w};
        const float n = std::sqrt(q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w);
        return {q.x / n, q.y / n, q.z / n, q.w / n};
    }
};
} // namespace af
