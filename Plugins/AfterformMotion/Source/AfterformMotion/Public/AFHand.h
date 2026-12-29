#pragma once
#include "AFGait.h"
namespace af
{
// A box with rounded edges covers most things people hold. Zero two of the half sizes for a
// handle or a torch, one for a phone. Lives in the hand's own bind space.
struct Prop
{
    Point at;
    Point side{1, 0, 0}, up{0, 1, 0}, face{0, 0, 1};
    Point half;
    float radius = 1;
    float distance(Point p) const
    {
        const Point d = p - at;
        const Point q{std::abs(d.dot(side)) - half.x, std::abs(d.dot(up)) - half.y, std::abs(d.dot(face)) - half.z};
        const Point out{std::max(q.x, 0.f), std::max(q.y, 0.f), std::max(q.z, 0.f)};
        return out.norm() + std::min(std::max(q.x, std::max(q.y, q.z)), 0.f) - radius;
    }
};
// Finger 0 is the thumb. Three joints and a tip each, in the character's bind pose.
struct HandRig
{
    Point wrist, joint[5][4];
    float thickness = .75f; // half the thickness of a finger
};
struct HandShape
{
    float curl[5][3]{}; // radians toward the palm
    float swing = 0;    // how far the thumb comes across the palm
    float tuck = 0;     // 1 lays the thumb alongside the index finger
    float gather = 0;   // 0 fingers fanned as in the bind pose, 1 side by side
};
struct RiggedHand
{
    HandRig rig;
    HandShape shape, goal;
    Point palm, across, reach; // out of the palm, little finger to index, wrist to middle knuckle
    Limb pose[5][3];           // vertex = at + turn * (bindVertex - bindJoint), in world space
    float grip = 0;            // 0 relaxed, 1 holding
    float life = 1;            // small, uneven movement that keeps a hand from looking cast
    float clock = 0;

    // side: -1 left, 1 right
    bool bind(const HandRig& r, float side)
    {
        rig = r;
        for (auto& f : r.joint)
            for (int k = 0; k < 3; ++k)
                if (!((f[k + 1] - f[k]).sq() > .01f))
                    return false;
        reach = (r.joint[2][0] - r.wrist).unit({0, 0, -1});
        across = r.joint[1][0] - r.joint[4][0];
        across = (across - reach * across.dot(reach)).unit({1, 0, 0});
        palm = reach.cross(across) * side;
        for (int f = 0; f < 5; ++f)
        {
            for (int k = 0; k < 3; ++k)
            {
                const Point d = (r.joint[f][k + 1] - r.joint[f][k]).unit(reach);
                const Point into = f ? palm : (palm * .55f - across * .8f);
                axis[f][k] = d.cross(into).unit(across);
                // Bind poses are rarely flat. Remember the bend so an open hand can be truly open.
                const Point last = k ? (r.joint[f][k] - r.joint[f][k - 1]).unit(reach) : reach;
                natural[f][k] =
                    f ? std::clamp(std::atan2(axis[f][k].dot(last.cross(d)), last.dot(d)), -.6f, 1.f) : 0;
            }
        }
        for (int f = 0; f < 5; ++f)
        {
            const Point d = r.joint[f][f ? 1 : 3] - r.joint[f][0];
            const Point flat = (d - palm * d.dot(palm)).unit(reach);
            fan[f] = std::clamp(std::atan2(palm.dot(flat.cross(reach)), flat.dot(reach)), f ? -.4f : -1.f,
                                f ? .4f : 1.f);
        }
        shape = goal = relaxed();
        return true;
    }
    // Fingers rest in a cascade: the little finger closes the most.
    HandShape relaxed() const
    {
        HandShape s;
        for (int f = 1; f < 5; ++f)
        {
            // Total bend, whatever the bind pose already had.
            const float more = .075f * (f - 1);
            s.curl[f][0] = .36f + more - .6f * natural[f][0];
            s.curl[f][1] = .52f + more * 1.2f - natural[f][1];
            s.curl[f][2] = .30f + more * .6f - natural[f][2];
        }
        s.curl[0][1] = .16f;
        s.curl[0][2] = .24f;
        s.swing = .35f;
        s.gather = .75f;
        s.tuck = .85f;
        return s;
    }
    HandShape open() const
    {
        HandShape s;
        for (int f = 1; f < 5; ++f)
            for (int k = 0; k < 3; ++k)
                s.curl[f][k] = -.92f * natural[f][k];
        return s;
    }
    // Slide a prop out of the palm until an open hand just touches it.
    Prop seat(Prop prop) const
    {
        const HandShape flat = open();
        for (int step = 0; step < 200; ++step)
        {
            float gap = 1.e6f;
            for (int f = 1; f < 5; ++f)
            {
                gap = std::min(gap, clearance(flat, f, 0, prop));
                for (int n = 2; n <= 4; ++n) // the palm itself, a little thicker than a finger
                    gap = std::min(gap,
                                   prop.distance(mix(rig.wrist, rig.joint[f][0], n * .25f)) - rig.thickness * 1.5f);
            }
            if (std::abs(gap - .03f) < .02f)
                break;
            prop.at += palm * std::clamp(.03f - gap, -.2f, .2f);
        }
        return prop;
    }
    // Close every finger until it meets the surface. Knuckles stop first, tips wrap further.
    HandShape close(const Prop& prop) const
    {
        static constexpr float Limit[3] = {1.45f, 1.75f, 1.15f};
        HandShape s = open();
        s.gather = .6f;
        for (int f = 1; f < 5; ++f)
        {
            // Knuckle first, then the middle joint, then the tip, each with the rest still open.
            for (int k = 0; k < 3; ++k)
                for (int step = 0; step < 140; ++step)
                {
                    const float before = s.curl[f][k];
                    if (before >= Limit[k] - natural[f][k])
                        break;
                    s.curl[f][k] = before + .02f;
                    float gap = 1.e6f;
                    for (int n = k; n < 3; ++n)
                        gap = std::min(gap, clearance(s, f, n, prop));
                    if (gap < 0)
                    {
                        s.curl[f][k] = before;
                        break;
                    }
                }
        }
        // The thumb has a saddle joint, so search its swing and bend together.
        Point index[4];
        chain(s, 1, index);
        const Point meet = mix(index[1], index[2], .7f);
        float best = 1.e6f;
        for (int a = 0; a <= 14; ++a)
            for (int b = 0; b <= 16; ++b)
            {
                HandShape t = s;
                t.swing = -.25f + .1f * a;
                t.curl[0][0] = -.15f + .035f * b;
                t.curl[0][1] = .05f * b;
                t.curl[0][2] = .055f * b;
                Point p[4];
                chain(t, 0, p);
                // The pad below the thumb is soft; the two joints beyond it are not.
                const float body = std::min(clearance(t, 0, 1, prop), clearance(t, 0, 2, prop));

                const float tip = prop.distance(mix(p[2], p[3], .75f)) - rig.thickness;
                // Rest on the surface and close the ring toward the index finger.
                const float cost = std::abs(tip) + 30 * std::max(0.f, -body) + 6 * std::max(0.f, -tip)
                                   + .16f * (p[3] - meet).norm();
                if (cost < best)
                {
                    best = cost;
                    s.swing = t.swing;
                    std::copy(t.curl[0], t.curl[0] + 3, s.curl[0]);
                }
            }
        return s;
    }
    // The wrist rotation that points the fingers and the knuckle line where you want them.
    Rotor facing(Point fingers, Point knuckles) const
    {
        fingers = fingers.unit(reach);
        const Rotor first = Rotor::between(reach, fingers);
        Point b = knuckles - fingers * knuckles.dot(fingers);
        const Point a = first * across;
        b = b.unit(a);
        return Rotor::about(fingers, std::atan2(fingers.dot(a.cross(b)), a.dot(b))) * first;
    }
    // A hand on a bar is free to roll around it. Pick the roll that keeps the wrist straightest.
    // Pass the bar's direction in the world, the forearm's direction, and how the bar lies in the
    // hand: from little finger to index by default, or tilted towards the fingers like a torch.
    Rotor along(Point bar, Point forearm, Point held = {}) const
    {
        held = held.unit(across);
        bar = bar.unit(across);
        const Rotor first = Rotor::between(held, bar);
        const Point a = first * (reach - held * reach.dot(held)).unit(palm);
        const Point b = (forearm - bar * forearm.dot(bar)).unit(a);
        return Rotor::about(bar, std::atan2(bar.dot(a.cross(b)), a.dot(b))) * first;
    }
    // Where the wrist has to be for something in the hand to end up at a point in the world.
    Point wristFor(Point world, Point inHand, Rotor turn) const { return world - turn * (inHand - rig.wrist); }
    void hold(const Prop& prop) { goal = close(prop); }
    void release() { goal = relaxed(); }

    // swing: arm speed in rad/s, so loose fingers trail the hand. wrist is the solved hand limb.
    void advance(Limb wrist, float swing, float dt)
    {
        clock += dt;
        const float loose = 1 - sat(grip);
        for (int f = 0; f < 5; ++f)
        {
            // Neighbouring fingers respond at different speeds; that alone reads as alive.
            const float rate = 1 - std::exp(-dt * (13.f - 1.1f * f));
            for (int k = 0; k < 3; ++k)
            {
                const float drift = std::sin(clock * (.7f + .13f * f) + f * 1.7f + k * .4f);
                const float want =
                    goal.curl[f][k] + loose * life * (.045f * drift + std::clamp(swing * .055f, -.13f, .13f));
                shape.curl[f][k] += (want - shape.curl[f][k]) * rate;
            }
        }
        shape.swing += (goal.swing - shape.swing) * (1 - std::exp(-dt * 11));
        shape.tuck += (goal.tuck - shape.tuck) * (1 - std::exp(-dt * 11));
        shape.gather += (goal.gather - shape.gather) * (1 - std::exp(-dt * 9));
        for (int f = 0; f < 5; ++f)
        {
            Rotor turn = base(shape, f);
            Point at = rig.joint[f][0];
            for (int k = 0; k < 3; ++k)
            {
                turn = turn * Rotor::about(axis[f][k], shape.curl[f][k]);
                pose[f][k] = {wrist.at + wrist.turn * (at - rig.wrist), wrist.turn * turn};
                at += turn * (rig.joint[f][k + 1] - rig.joint[f][k]);
            }
        }
    }
    // Fingertip in bind space for the current shape.
    Point tip(int f) const
    {
        Point p[4];
        chain(shape, f, p);
        return p[3];
    }
    float clearance(const HandShape& s, int f, int k, const Prop& prop) const
    {
        Point p[4];
        chain(s, f, p);
        float d = 1.e6f;
        for (int n = 1; n <= 4; ++n)
            d = std::min(d, prop.distance(mix(p[k], p[k + 1], n * .25f)) - rig.thickness);
        return d;
    }

private:
    Point axis[5][3];
    float natural[5][3]{}, fan[5]{};
    Rotor base(const HandShape& s, int f) const
    {
        return f ? Rotor::about(palm, fan[f] * s.gather)
                 : Rotor::about(palm, fan[0] * s.tuck) * Rotor::about(reach, s.swing * handed());
    }
    // Swinging across the palm turns the thumb the opposite way round on each hand.
    float handed() const { return reach.cross(across).dot(palm) > 0 ? -1.f : 1.f; }
    void chain(const HandShape& s, int f, Point (&p)[4]) const
    {
        Rotor turn = base(s, f);
        p[0] = rig.joint[f][0];
        for (int k = 0; k < 3; ++k)
        {
            turn = turn * Rotor::about(axis[f][k], s.curl[f][k]);
            p[k + 1] = p[k] + turn * (rig.joint[f][k + 1] - rig.joint[f][k]);
        }
    }
};
// Legacy spelling for callers that use this module alone. When both are present use
// RiggedHand for joints and PressureHand for collision samples, in either include order.
inline namespace MotionNames
{
using Hand = RiggedHand;
}
} // namespace af
