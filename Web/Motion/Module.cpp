#include "../Bridge.h"
#include "AFDance.h"
#include "AFHand.h"
#include <cstring>
using uint32 = uint32_t;
#include "AfterformWalks.inl"

extern "C" float terrain(float x, float y)
#if defined(__wasm__)
    __attribute__((import_module("game"), import_name("terrain")))
#endif
    ;

namespace
{
using namespace af;

// Fixed-size mailboxes; the JS side only sees copies of individual frames. All
// positions crossing this boundary are metres, the portable solver uses cm.
float input[128], output[256];
struct Reader
{
    const float* p = input;
    float get() { return *p++; }
    Point vector() { return {get(), get(), get()}; }
    Point position() { return vector() * 100.f; }
    Rotor rotation() { return {get(), get(), get(), get()}; }
};
struct Writer
{
    float* p = output;
    void put(float v) { *p++ = v; }
    void vector(Point a)
    {
        put(a.x);
        put(a.y);
        put(a.z);
    }
    void position(Point a) { vector(a * .01f); }
    void rotation(Rotor q)
    {
        put(q.x);
        put(q.y);
        put(q.z);
        put(q.w);
    }
    void limb(Limb b)
    {
        position(b.at);
        rotation(b.turn);
    }
};

StyleNet walks, dances;
uint32_t initialSeed;
Biped rig;
GaitStyle style;

template <size_t N> bool load(StyleNet& net, const uint32_t (&words)[N], int outputs)
{
    static_assert(sizeof(float) == sizeof(uint32_t));
    std::vector<float> data(N);
    std::memcpy(data.data(), words, sizeof(words));
    return net.load(data.data(), N, outputs);
}

struct Motion
{
    Gait gait;
    Persona walk;
    Dancer dance;

    void drive(int mode, float strength, float dt)
    {
        gait.style = style;
        if (mode == 2)
        {
            dance.drive(gait, dt, strength);
            return;
        }
        gait.steps.active = false; // gait settles the dancer's feet
        if (mode == 1)
        {
            walk.strength = strength;
            walk.drive(gait, dt);
            // Apply the character's own style on top of measured habits.
            auto& s = gait.style;
            auto mix = [strength](float a, float b) { return a + (b - a) * strength; };
            s.stepLength = mix(style.stepLength, s.stepLength * style.stepLength);
            s.patience = mix(style.patience, s.patience);
            s.width = mix(style.width, s.width * style.width / .72f);
            s.lift = mix(style.lift, s.lift * style.lift);
        }
        else
            gait.manner.weight *= std::exp(-dt * 5);
    }
};
Motion actor;

Rotor shoeYaw(int i, float yaw)
{
    const Point way = rig.toe[i] - rig.heel[i];
    const float trim = (i ? 1.f : -1.f) * style.toeOut - std::atan2(way.y, way.x);
    return Rotor::yaw(yaw + trim);
}

// bind() has no floor callback. Fit the initial stance to the surface
// longitudinally, then leave all subsequent footholds to Gait::advance.
template <typename Ground> void place(Gait& gait, int i, Ground ground)
{
    auto& foot = gait.foot[i];
    const auto turn = shoeYaw(i, foot.yaw);
    const Point a = foot.flat + turn * (rig.heel[i] - rig.ankle[i]);
    const Point b = foot.flat + turn * (rig.toe[i] - rig.ankle[i]);
    const Point mid = mix(a, b, .5f);
    const float low = ground(a.x, a.y), high = ground(b.x, b.y), center = ground(mid.x, mid.y);
    const float span = std::hypot(b.x - a.x, b.y - a.y);
    const float height = rig.ankle[i].z - (rig.heel[i].z + rig.toe[i].z) * .5f;
    if (std::abs(center - (low + high) * .5f) < .06f * span && std::abs(high - low) < .7f * span)
    {
        foot.tilt = -std::atan2(high - low, span);
        foot.flat.z = ground(foot.flat.x, foot.flat.y) + height / std::cos(foot.tilt);
    }
    else
        foot.flat.z = std::max({low, high, center}) + height;
}

template <class Ground> void report(const Gait& g, float dancePhase, Ground& ground)
{
    Writer out;
    const auto& p = g.pose;
    for (auto joint : {p.pelvis, p.spine, p.chest, p.head})
        out.limb(joint);
    for (int i = 0; i < 2; ++i)
    {
        for (auto joint : {p.thigh[i], p.shin[i], p.foot[i], p.upperArm[i], p.forearm[i], p.hand[i]})
            out.limb(joint);
        if (rig.toes)
            out.limb(p.toe[i]);
    }
    for (int i = 0; i < 2; ++i)
    {
        const auto& f = g.foot[i];
        const auto& ankle = p.foot[i];
        const auto& toe = rig.toes ? p.toe[i] : ankle;
        const auto& pivot = rig.toes ? rig.ball[i] : rig.ankle[i];
        const bool planted = g.grounded(i);
        const Point heelAt = ankle.at + ankle.turn * (rig.heel[i] - rig.ankle[i]);
        const Point toeAt = toe.at + toe.turn * (rig.toe[i] - pivot);
        out.put(planted);
        out.position(heelAt);
        out.position(toeAt);
        // Sample both ends on the provisional gait. Missing terrain must reject
        // this tick before the walk, dance and plant history are published.
        const auto gap = [&](Point v) { return std::abs(v.z - ground(v.x, v.y)); };
        const float toeGap = planted ? gap(toeAt) : 0;
        out.put(planted && toeGap < gap(heelAt));
        // Unlike the ankle, the point a planted shoe pivots on does not
        // travel even while turning. See the portable gait's contact test.
        const Point b = (rig.toes ? pivot : mix(rig.heel[i], rig.toe[i], .7f)) - rig.ankle[i];
        Point way = rig.toe[i] - rig.heel[i];
        way.z = 0;
        const float height = rig.ankle[i].z - (rig.heel[i].z + rig.toe[i].z) * .5f;
        const float z = -height / std::cos(f.tilt) - std::tan(f.tilt) * way.unit({}).dot(b);
        out.position(f.flat + shoeYaw(i, f.yaw) * Point{b.x, b.y, z});
        out.put(f.tilt);
    }
    out.position(g.body);
    out.position(g.velocity);
    out.put(g.facing);
    out.put(g.spin);
    out.put(g.phase);
    out.put(g.amount);
    out.put(g.reachError * .01f);
    for (int i = 0; i < 2; ++i)
        out.put(g.reach[i].weight > 0 ? g.handError[i] * .01f : 0);
    out.put(g.manner.weight);
    out.put(dancePhase);
}
} // namespace

AF_EXPORT(inbox) float* inbox()
{
    return input;
}
AF_EXPORT(outbox) float* outbox()
{
    return output;
}

AF_EXPORT(bindBody) float bindBody(int toes, uint32_t seed)
{
    if (!load(walks, GAfterformWalks, StyleNet::Body) || walks.styles != 25
        || !load(dances, GAfterformDances, Dancer::Out) || dances.styles != 2)
        return -1;
    initialSeed = seed;
    Reader in;
    rig.pelvis = in.position();
    rig.spine = in.position();
    rig.chest = in.position();
    rig.head = in.position();
    rig.toes = toes;
    for (int i = 0; i < 2; ++i)
    {
        rig.hip[i] = in.position();
        rig.knee[i] = in.position();
        rig.ankle[i] = in.position();
        rig.shoulder[i] = in.position();
        rig.elbow[i] = in.position();
        rig.hand[i] = in.position();
        rig.ball[i] = in.position();
        rig.heel[i] = in.position();
        rig.toe[i] = in.position();
        rig.palm[i] = in.vector();
    }
    style = {in.get(), in.get(), in.get(), in.get(), in.get(), in.get(), in.get(), in.get(), in.get()};
    rig.girth = in.get() * 100;
    actor.gait.style = style;
    return actor.gait.bind(rig, {}, 0) ? actor.gait.legLength() * .01f : 0;
}

AF_EXPORT(naturalSpeed) float naturalSpeed(int index)
{
    if (index < -1 || index >= walks.styles)
        return 0;
    return (index < 0 ? 1.2f : walks.habit[index].speed) * actor.gait.legLength() * .01f;
}

AF_EXPORT(stepBody)
int stepBody(float dt, int count, float yaw, float turn, int reset, int sample, int mode, int from, int to)
{
    Reader in;
    const Point start = in.position(), target = in.position(), shift = in.position();
    // Never unwind through wasm. If any terrain sample failed, discard
    // this frame, including gait springs and any network drift.
    bool ok = true;
    float level = start.z;
    auto ground = [&](float x, float y)
    {
        if (!sample || !ok)
            return level;
        const float z = terrain(x * .01f, y * .01f);
        if (std::isfinite(z))
            return z * 100.f;
        ok = false;
        return level;
    };
    Motion next = reset ? Motion{} : actor;
    auto& g = next.gait;
    g.style = style;
    if (reset)
    {
        next.walk.net = &walks;
        next.dance.net = &dances;
        next.walk.seed = next.dance.seed = initialSeed;
        if (!g.bind(rig, start, yaw))
            return 0;
        if (sample)
            for (int i = 0; i < 2; ++i)
                place(g, i, ground);
    }
    else
        g.shift(shift);
    g.nod = in.vector();
    for (auto& arm : g.reach)
        arm = {in.position(), in.rotation(), in.get()};
    const float blend = in.get(), strength = in.get();
    if (mode == 1)
    {
        if (from < 0 || from >= walks.styles || to < 0 || to >= walks.styles)
            return 0;
        auto& p = next.walk;
        p.from = from;
        p.to = to;
        p.blend = blend;
        p.restless = in.get();
    }
    if (mode == 2)
    {
        if (from < 0 || from >= dances.styles || to < 0 || to >= dances.styles)
            return 0;
        auto& d = next.dance;
        d.from = from;
        d.to = to;
        d.blend = blend;
        d.tempo = in.get();
        d.beats = in.get();
        d.freedom = in.get();
        d.energy = in.get();
        d.mirror = in.get() != 0;
    }
    const float h = dt / count;
    for (int i = 1; i <= count; ++i)
    {
        const float alpha = float(i) / count;
        const auto here = mix(start, target, alpha);
        next.drive(mode, strength, h);
        level = here.z;
        g.advance(here, yaw + turn * alpha, h, ground);
        if (!ok)
            return 0;
    }
    report(g, next.dance.phase, ground);
    if (!ok)
        return 0;
    actor = std::move(next);
    return 1;
}

namespace
{
Hand hand;
Prop prop;
bool holding = false;

void writeProp(Writer& out, Limb wrist)
{
    out.position(wrist.at + wrist.turn * (prop.at - hand.rig.wrist));
    out.vector(wrist.turn * prop.side);
    out.vector(wrist.turn * prop.up);
    out.vector(wrist.turn * prop.face);
    out.position(prop.half);
    out.put(prop.radius * .01f);
}
} // namespace

AF_EXPORT(bindHand) int bindHand(int side)
{
    Reader in;
    HandRig rest;
    rest.wrist = in.position();
    for (auto& finger : rest.joint)
        for (auto& joint : finger)
            joint = in.position();
    rest.thickness = in.get() * 100.f;
    const Point reach = rest.joint[2][0] - rest.wrist;
    const Point across = rest.joint[1][0] - rest.joint[4][0];
    if (reach.sq() < .01f || reach.unit({}).cross(across).sq() < .01f)
        return 0;
    hand = {};
    if (!hand.bind(rest, float(side)))
        return 0;
    holding = false;
    Writer out;
    out.vector(hand.palm);
    out.vector(hand.across);
    out.vector(hand.reach);
    return 1;
}

AF_EXPORT(holdProp) void holdProp(int place, int seat)
{
    Reader in;
    prop.at = in.position();
    prop.half = in.position();
    prop.radius = in.get() * 100.f;
    prop.side = in.vector();
    prop.up = in.vector();
    prop.face = prop.side.cross(prop.up);
    if (place)
    {
        const auto& r = hand.rig;
        prop.at = mix(r.joint[1][0], r.joint[4][0], .42f) - hand.reach * (r.thickness * (.2f / .75f))
                  + hand.palm * (prop.radius + r.thickness);
    }
    if (seat)
        prop = hand.seat(prop);
    hand.hold(prop);
    holding = true;
    Writer out;
    writeProp(out, {hand.rig.wrist, {}});
}

AF_EXPORT(handGoal) void handGoal(int which)
{
    holding = false;
    if (which == 0)
        hand.release();
    else if (which == 1)
        hand.goal = hand.open();
    else
    {
        Reader in;
        for (auto& f : hand.goal.curl)
            for (float& k : f)
                k = in.get();
        hand.goal.swing = in.get();
        hand.goal.tuck = in.get();
        hand.goal.gather = in.get();
    }
}

AF_EXPORT(handAim) void handAim(int which)
{
    Reader in;
    Writer out;
    const Point a = in.vector(), b = in.vector();
    if (which == 0)
        out.rotation(hand.facing(a, b));
    else
        out.rotation(hand.along(a, b, in.vector()));
}

AF_EXPORT(wristOffset) void wristOffset()
{
    Reader in;
    Writer out;
    const Point at = in.position();
    out.position(hand.wristFor({}, at, in.rotation()));
}

// Keep the wrist at zero; JS adds its world position after the solve so the
// small finger offsets retain their precision far from the world origin.
AF_EXPORT(stepHand) void stepHand(float dt, int count, float swing, float life, float grip)
{
    Reader in;
    const Limb wrist{{}, in.rotation()};
    hand.life = life;
    hand.grip = grip;
    for (int i = 0; i < count; ++i)
        hand.advance(wrist, swing, dt / count);
    Writer out;
    for (const auto& finger : hand.pose)
        for (const auto& joint : finger)
            out.limb(joint);
    for (int f = 0; f < 5; ++f)
        out.position(wrist.turn * (hand.tip(f) - hand.rig.wrist));
    for (const auto& finger : hand.shape.curl)
        for (float k : finger)
            out.put(k);
    out.put(hand.shape.swing);
    out.put(hand.shape.tuck);
    out.put(hand.shape.gather);
    out.put(holding);
    if (holding)
    {
        writeProp(out, wrist);
        for (int f = 0; f < 5; ++f)
        {
            float gap = 1.e6f;
            // As in Hand::close, exclude the soft pad at the thumb base.
            for (int k = f ? 0 : 1; k < 3; ++k)
                gap = std::min(gap, hand.clearance(hand.shape, f, k, prop));
            out.put(gap * .01f);
        }
    }
}
