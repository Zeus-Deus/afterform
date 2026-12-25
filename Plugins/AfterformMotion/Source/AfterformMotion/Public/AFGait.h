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
};
// Replace any of these to change the way someone walks.
struct GaitStyle
{
    float swagger = 1, armSwing = 1, bounce = 1, stepLength = 1, energy = 1;
    float width = .72f; // distance between the feet, relative to the hip joints
    float toeOut = .1f;
};
struct Limb
{
    Point at;
    Rotor turn;
};
// World transforms: vertex = at + turn * (bindVertex - bindJoint).
struct BodyPose
{
    Limb pelvis, spine, chest, head, thigh[2], shin[2], foot[2], upperArm[2], forearm[2], hand[2];
};

// The game keeps deciding where a character goes. Advance with that position and heading.
struct Gait
{
    struct Foot
    {
        Point flat, from; // flat: ankle when the sole rests; from: ankle at toe-off
        float yaw = 0, fromYaw = 0, fromPitch = 0, u = 0, land = 0;
        bool swinging = false;
        Point goal;
        float goalYaw = 0;
    };
    Biped rig;
    GaitStyle style;
    BodyPose pose;
    Foot foot[2];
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
        walking = false;
        gaze = gazeSpeed = 0;
        spin = phase = amount = clock = drop = dropSpeed = lean = leanSpeed = 0;
        for (int i = 0; i < 2; ++i)
        {
            foot[i] = {};
            foot[i].flat = stand(i);
            foot[i].yaw = yaw;
            arm[i] = armSpeed[i] = bend[i] = bendSpeed[i] = 0;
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
        const float step = leg * (.34f + .33f * speed / leg) * style.stepLength;
        const float period = std::clamp(2 * step / std::max(effort, 1.f), .82f, 1.22f);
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
                phase = wrap01((a >= b ? 0.f : .5f) + duty);
        }
        walking = travelling;
        const float rate = 1.f / period;
        const bool closing = !travelling && (airborne || strain(0) > leg * .055f || strain(1) > leg * .055f);
        if (travelling || closing)
            phase = wrap01(phase + dt * rate);

        for (int i = 0; i < 2; ++i)
        {
            Foot& f = foot[i];
            const float p = local(i);
            if (p >= duty && (travelling || closing) && !f.swinging && !foot[1 - i].swinging)
            {
                f.from = ankleOf(f, p, i);
                f.fromPitch = pitchOf(p);
                f.fromYaw = f.yaw;
                f.swinging = true;
            }
            if (!f.swinging)
                continue;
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
                g.z = ground(g.x, g.y) + rig.ankle[i].z;
                f.goal = g;
                f.goalYaw = ahead;
            }
            f.u = u;
            if (u >= 1.f)
            {
                f.swinging = false;
                f.flat = f.goal;
                f.yaw = f.goalYaw;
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

private:
    float arm[2]{}, armSpeed[2]{}, bend[2]{}, bendSpeed[2]{};
    float drop = 0, dropSpeed = 0, lean = 0, leanSpeed = 0, look = 0, duty = .62f, gaze = 0, gazeSpeed = 0;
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
    float legLength() const { return (rig.knee[0] - rig.hip[0]).norm() + (rig.ankle[0] - rig.knee[0]).norm(); }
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
    float pitchOf(float p) const
    {
        const float strike = -.27f * amount;
        if (p < .1f)
            return strike * (1 - ease(p / .1f));
        return .86f * amount * std::pow(sat((p - .34f) / (duty - .34f)), 1.7f);
    }
    Point pivoted(Point flat, float yaw, float pitch, int i) const
    {
        const Point pivot = (pitch > 0 ? rig.toe[i] : rig.heel[i]) - rig.ankle[i];
        return flat + Rotor::yaw(yaw + trim[i]) * (pivot - peel(i, pitch) * pivot);
    }
    // Pitch about the shoe's own width, whichever way it points in the bind pose.
    Rotor peel(int i, float pitch) const { return Rotor::about(along[i] * Point{0, 1, 0}, pitch); }
    Point ankleOf(const Foot& f, float p, int i) const { return pivoted(f.flat, f.yaw, pitchOf(p), i); }

    void bone(Limb& upper, Limb& lower, Point a, Point c, Point b0, Point m0, Point e0, Point pole, Rotor frame)
    {
        const Point r0 = m0 - b0, r1 = e0 - m0;
        const float A = r0.norm(), B = r1.norm();
        Point d = c - a;
        const float reach = d.norm(), l = std::clamp(reach, std::abs(A - B) + .1f, (A + B) * .9995f);
        reachError = std::max(reachError, reach - l);
        const Point axis = d.unit({0, 0, -1});
        const float along = (l * l + A * A - B * B) / (2 * l);
        const Point side = (pole - axis * pole.dot(axis)).unit({1, 0, 0});
        const Point mid = a + axis * along + side * std::sqrt(std::max(0.f, A * A - along * along));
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
            float pitch, yaw;
            if (!f.swinging)
            {
                const float p = local(i);
                pitch = walking ? pitchOf(p) : 0;
                yaw = f.yaw;
                ankles[i] = pivoted(f.flat, yaw, pitch, i);
            }
            else
            {
                const float u = sat(f.u), s = ease(u);
                const float strike = pitchOf(0);
                pitch = f.fromPitch * (1 - ease(u * 1.55f)) + strike * ease((u - .45f) / .55f);
                yaw = f.fromYaw + wrapAngle(f.goalYaw - f.fromYaw) * s;
                const Point end = pivoted(f.goal, f.goalYaw, strike, i);
                Point way = end - f.from;
                way.z = 0;
                ankles[i] = mix(f.from, end, s * .72f + u * .28f);
                ankles[i].z += std::sin(3.1415927f * std::pow(u, .85f)) * (1.2f + .035f * way.norm());
                // Keep both ends of the sole off the floor it is passing over.
                const float floor = f.goal.z - rig.ankle[i].z;
                for (Point tip : {rig.toe[i], rig.heel[i]})
                {
                    const float z = ankles[i].z + (peel(i, pitch) * (tip - rig.ankle[i])).z;
                    const float gap = floor + .9f * std::sin(3.1415927f * u) - z;
                    if (gap > 0)
                        ankles[i].z += gap;
                }
            }
            pose.foot[i] = {ankles[i], Rotor::yaw(yaw + trim[i]) * peel(i, pitch)};
            toward[i] = yaw;
        }

        const float sway = std::cos(mid) * -1.f; // toward the standing leg
        const Rotor hips = root * Rotor::yaw(.095f * k * style.swagger * std::cos(w))
                           * Rotor::roll(-.055f * k * style.swagger * std::cos(mid) + .012f * idle * shift)
                           * Rotor::pitch(lean * .35f);
        Point p = body + root * Point{rig.pelvis.x, rig.pelvis.y, rig.pelvis.z};
        p += root * Point{0, 2.1f * k * style.swagger * sway + 1.3f * idle * shift, 0};
        p.z += style.bounce * k * 1.5f * std::cos(2 * mid) - .6f * k - .35f;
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

        const Rotor chest = root * Rotor::yaw(-.085f * k * style.swagger * std::cos(w - .15f))
                            * Rotor::roll(.022f * k * std::cos(mid) - .01f * idle * shift)
                            * Rotor::pitch(lean + .008f * breath * style.energy);
        const Rotor middle = blend(hips, chest);
        pose.spine = {p + hips * (rig.spine - rig.pelvis), middle};
        pose.chest = {pose.spine.at + middle * (rig.chest - rig.spine), chest};
        // The eyes go first when turning and stay level while the trunk moves.
        const float glance = std::clamp(wrapAngle(look - facing), -.85f, .85f)
                             + idle * (.10f * std::sin(clock * .37f + .6f) + .05f * std::sin(clock * .91f));
        if (dt > 0)
            spring(gaze, gazeSpeed, glance, 9.f, 1, dt);
        const Rotor head = root * Rotor::yaw(gaze) * Rotor::pitch(lean * .15f + .012f * std::sin(clock * .7f));
        pose.head = {pose.chest.at + chest * (rig.head - rig.chest), head};

        for (int i = 0; i < 2; ++i)
        {
            const float side = i ? 1.f : -1.f;
            const Point hipAt = p + hips * (rig.hip[i] - rig.pelvis);
            const Point knee = Rotor::yaw(facing + .5f * wrapAngle(toward[i] - facing)) * Point{1, side * .06f, 0};
            bone(pose.thigh[i], pose.shin[i], hipAt, ankles[i], rig.hip[i], rig.knee[i], rig.ankle[i], knee, hips);

            const Point at = pose.chest.at + chest * (rig.shoulder[i] - rig.chest);
            const Point hang = Rotor::pitch(-arm[i]) * Point{0, side * .115f, -1};
            const Point fore = Rotor::pitch(-arm[i] - bend[i]) * Point{0, side * (.10f - .16f * bend[i]), -1};
            const Point r0 = rig.elbow[i] - rig.shoulder[i], r1 = rig.hand[i] - rig.elbow[i];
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
        }
    }
    static Rotor blend(Rotor a, Rotor b)
    {
        const float s = a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w < 0 ? -1.f : 1.f;
        Rotor q{a.x + s * b.x, a.y + s * b.y, a.z + s * b.z, a.w + s * b.w};
        const float n = std::sqrt(q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w);
        return {q.x / n, q.y / n, q.z / n, q.w / n};
    }
};
} // namespace af
