#include <cassert>
#include <cstdio>
#include "AFGait.h"
using namespace af;
// One bind pose, scaled, with the arms down or held out as in an A-pose.
static Biped person(float s, bool spread, bool toes = false)
{
    Biped b;
    b.pelvis = Point{0, 0, 90} * s;
    b.spine = Point{0, 0, 100} * s;
    b.chest = Point{0, 0, 118} * s;
    b.head = Point{2, 0, 150} * s;
    for (int i = 0; i < 2; ++i)
    {
        const float y = i ? 1.f : -1.f, w = spread ? 17.f : 9.f;
        b.hip[i] = Point{0, 9 * y, 87} * s;
        b.knee[i] = Point{2, (spread ? 13.f : 9.f) * y, 48} * s;
        b.ankle[i] = Point{0, w * y, 9} * s;
        b.heel[i] = Point{-6, w * y, 0} * s;
        b.toe[i] = Point{17, (w + 2) * y, 0} * s;
        b.ball[i] = Point{9, (w + 1) * y, 1.5f} * s;
        b.toes = toes;
        b.shoulder[i] = Point{0, 18 * y, 140} * s;
        b.elbow[i] = Point{0, (spread ? 36.f : 20.f) * y, spread ? 121.f : 112.f} * s;
        b.hand[i] = Point{8, (spread ? 52.f : 21.f) * y, spread ? 106.f : 87.f} * s;
    }
    return b;
}
static float length(Point a, Point b)
{
    return (a - b).norm();
}
// Distance from a point to a tapered limb.
static float outside(Point p, Point a, Point b, float ra, float rb)
{
    const Point d = b - a;
    const float t = sat((p - a).dot(d) / d.sq());
    return (p - a - d * t).norm() - (ra + (rb - ra) * t);
}
// Arms swing around wide hips, keep their length, and narrow or unset hips change nothing.
static void wideHips()
{
    for (float size : {.62f, 1.f, 1.55f})
        for (bool spread : {false, true})
            for (float girth : {12.f, 15.f})
                for (float dt : {1.f / 30, 1.f / 60, 1.f / 144})
                {
                    Biped rig = person(size, spread, true);
                    Gait plain;
                    assert(plain.bind(rig, {}, 0));
                    rig.girth = girth * size;
                    Gait g;
                    assert(g.bind(rig, {}, 0));
                    Point at;
                    float yaw = 0, least = 1.e9f, before = 1.e9f;
                    for (float t = 0; t < 10; t += dt)
                    {
                        if (t > 4 && t < 5)
                            yaw += 1.5f * dt;
                        at += Point{std::cos(yaw), std::sin(yaw), 0} * ((t < 1 ? 0 : 110 * size) * dt);
                        auto flat = [](float, float) { return 0.f; };
                        g.advance(at, yaw, dt, flat);
                        plain.advance(at, yaw, dt, flat);
                        auto room = [&](const Gait& w)
                        {
                            float m = 1.e9f;
                            const BodyPose& q = w.pose;
                            for (int i = 0; i < 2; ++i)
                                for (float k : {.5f, .75f, 1.f})
                                {
                                    const Point h = mix(q.forearm[i].at, q.hand[i].at, k);
                                    m = std::min(m, outside(h, q.thigh[0].at, q.thigh[1].at, rig.girth, rig.girth));
                                    for (int j = 0; j < 2; ++j)
                                        m = std::min(m, outside(h, q.thigh[j].at, q.shin[j].at, rig.girth, rig.girth * .55f));
                                }
                            return m;
                        };
                        if (t > .5f)
                        {
                            least = std::min(least, room(g));
                            before = std::min(before, room(plain));
                        }
                        for (int i = 0; i < 2; ++i)
                        {
                            assert(std::abs(length(g.pose.hand[i].at, g.pose.forearm[i].at) - length(rig.hand[i], rig.elbow[i])) < .02f * size);
                            assert((g.pose.foot[i].at - plain.pose.foot[i].at).norm() < 1.e-4f);
                        }
                    }
                    assert(least > 0);
                    if (girth == 15.f)
                        assert(before < 0);
                }
}
int main()
{
    wideHips();
    float worst = 0, behind = 0;
    int steps = 0;
    for (float size : {.62f, 1.f, 1.12f, 1.55f})
        for (int kind = 0; kind < 4; ++kind)
            for (float dt : {1.f / 30, 1.f / 60, 1.f / 144})
            {
                const Biped rig = person(size, kind & 1, kind & 2);
                Gait g;
                assert(g.bind(rig, {}, 0));
                Point at;
                float yaw = 0;
                bool swinging[2]{};
                // A planted shoe may pivot, but only on its ball.
                auto ball = [&](int i)
                {
                    const Point b = (rig.toes ? rig.ball[i] : mix(rig.heel[i], rig.toe[i], .7f)) - rig.ankle[i];
                    const Point way = rig.toe[i] - rig.heel[i];
                    const float trim = (i ? 1.f : -1.f) * g.style.toeOut - std::atan2(way.y, way.x);
                    return g.foot[i].flat + Rotor::yaw(g.foot[i].yaw + trim) * Point{b.x, b.y, 0};
                };
                Point planted[2]{ball(0), ball(1)};
                for (float t = 0; t < 12; t += dt)
                {
                    // Stand, walk, turn a corner, walk, stop.
                    const float speed = t > 1 && t < 8 ? 95 * size : 0;
                    if (t > 4 && t < 5)
                        yaw += 1.6f * dt;
                    at += Point{std::cos(yaw), std::sin(yaw), 0} * (speed * dt);
                    g.advance(at, yaw, dt);
                    if (t > 2 && t < 3.9f)
                        behind = std::max(behind, length(g.body, at) / size);
                    assert(g.pose.pelvis.at.finite() && g.pose.hand[0].at.finite() && g.pose.hand[1].at.finite());
                    assert(g.reachError < .05f * size);
                    assert(!(g.foot[0].swinging && g.foot[1].swinging)); // a walk always has a foot down
                    for (int i = 0; i < 2; ++i)
                    {
                        const auto& f = g.foot[i];
                        const auto& p = g.pose;
                        if (!f.swinging && !swinging[i])
                        {
                            // Whichever end of the sole carries the weight must not travel.
                            const Point heel = p.foot[i].at + p.foot[i].turn * (rig.heel[i] - rig.ankle[i]);
                            Point toe = p.foot[i].at + p.foot[i].turn * (rig.toe[i] - rig.ankle[i]);
                            if (rig.toes)
                                toe = p.toe[i].at + p.toe[i].turn * (rig.toe[i] - rig.ball[i]);
                            assert(std::min(heel.z, toe.z) > -.02f * size && std::min(heel.z, toe.z) < .02f * size);
                            worst = std::max(worst, length(ball(i), planted[i]) / size);
                        }
                        steps += f.swinging && !swinging[i];
                        swinging[i] = f.swinging;
                        planted[i] = ball(i);
                        // Bones keep their length.
                        assert(std::abs(length(p.shin[i].at, p.thigh[i].at) - length(rig.knee[i], rig.hip[i]))
                               < .02f * size);
                        assert(std::abs(length(p.foot[i].at, p.shin[i].at) - length(rig.ankle[i], rig.knee[i]))
                               < .1f * size);
                        assert(std::abs(length(p.hand[i].at, p.forearm[i].at) - length(rig.hand[i], rig.elbow[i]))
                               < .02f * size);
                    }
                }
                assert(length(g.body, at) < .2f * size && !g.foot[0].swinging && !g.foot[1].swinging);
                // A respawn starts from a clean stance instead of a sprint across the map.
                g.advance({5000, 0, 0}, 1, dt);
                assert(length(g.body, {5000, 0, 0}) < .001f && g.velocity.norm() < .001f);
            }
    assert(worst < .001f && behind < 1.5f && steps > 24 * 8);
    // Up a slope, down again, and up and down stairs. Shoes lie on the ground and clear the edges.
    float inside = 0, floating = 0, through = 0;
    for (float size : {.8f, 1.f, 1.2f})
        for (int kind = 0; kind < 2; ++kind)
            for (float speed : {70.f, 105.f})
            {
                auto ground = [&](float x, float) -> float
                {
                    const float far = std::clamp(x < 700 ? x - 200 : 1200 - x, 0.f, 320.f);
                    return kind ? 16 * std::ceil(far / 32) : far * .2f;
                };
                const Biped rig = person(size, false, true);
                Gait g;
                assert(g.bind(rig, {}, 0));
                Point at;
                int flat = 0, resting = 0;
                for (float t = 0; t < 1500 / speed; t += 1.f / 60)
                {
                    at.x += speed / 60;
                    at.z = ground(at.x, 0);
                    g.advance(at, 0, 1.f / 60, ground);
                    assert(g.reachError < .6f * size);
                    for (int i = 0; i < 2; ++i)
                    {
                        const Point heel = g.pose.foot[i].at + g.pose.foot[i].turn * (rig.heel[i] - rig.ankle[i]);
                        const Point toe = g.pose.toe[i].at + g.pose.toe[i].turn * (rig.toe[i] - rig.ball[i]);
                        const float a = heel.z - ground(heel.x, 0), b = toe.z - ground(toe.x, 0);
                        if (g.foot[i].swinging)
                        {
                            through = std::max(through, -std::min(a, b) / size);
                            continue;
                        }
                        inside = std::max(inside, -std::min(a, b) / size);
                        ++resting;
                        flat += std::min(std::abs(a), std::abs(b)) < 1.2f * size;
                    }
                }
                floating = std::max(floating, 1 - float(flat) / resting);
            }
    assert(inside < 1.5f && through < .1f && floating < .06f);
    printf("ground: resting %.2f cm into it, swinging %.2f cm, off it %.1f%% of the time\n", inside, through, floating * 100);
    // Turning round on the spot or on the move: shoes stay beside each other and near the hips.
    float closest = 1e9f, twisted = 0;
    for (float speed : {0.f, 60.f, 110.f})
        for (float rate : {1.5f, 3.f, 4.2f})
            for (float way : {-1.f, 1.f})
            {
                const Biped rig = person(1, false, true);
                Gait g;
                assert(g.bind(rig, {}, 0));
                Point at;
                float yaw = 0;
                for (float t = 0; t < 7; t += 1.f / 60)
                {
                    if (t > 2 && std::abs(yaw) < 3.14f)
                        yaw += way * rate / 60;
                    at += Point{std::cos(yaw), std::sin(yaw), 0} * (speed / 60);
                    g.advance(at, yaw, 1.f / 60);
                    assert(g.reachError < .05f);
                    // Nearest approach of the two soles, seen as lines from heel to toe.
                    for (int a = 0; a <= 8; ++a)
                        for (int b = 0; b <= 8; ++b)
                        {
                            auto on = [&](int i, float k)
                            { return g.pose.foot[i].at + g.pose.foot[i].turn * (mix(rig.heel[i], rig.toe[i], k) - rig.ankle[i]); };
                            closest = std::min(closest, length(on(0, a / 8.f), on(1, b / 8.f)));
                        }
                    for (int i = 0; i < 2; ++i)
                        twisted = std::max(twisted, std::abs(wrapAngle(g.foot[i].yaw - g.facing)));
                }
            }
    // Stop, then set off the other way while the body is still turning.
    float dip = 0;
    for (float speed : {70.f, 105.f, 125.f})
        for (float wait : {0.f, .4f, 1.2f})
            for (float way : {-1.f, 1.f})
            {
                const Biped rig = person(1, false, true);
                Gait g;
                assert(g.bind(rig, {}, 0));
                Point at;
                float yaw = 0, v = 0;
                for (float t = 0; t < 9; t += 1.f / 60)
                {
                    const float want = t < 3 ? speed : t < 3 + speed / 380 + wait ? 0 : -speed;
                    v += std::clamp(want - v, -380 / 60.f, 380 / 60.f);
                    at.x += v / 60;
                    if (want < 0)
                        yaw += std::clamp(way * 3.14159f - yaw, -4.2f / 60, 4.2f / 60);
                    g.advance(at, yaw, 1.f / 60);
                    assert(g.reachError < .05f);
                    dip = std::max(dip, rig.pelvis.z - g.pose.pelvis.at.z);
                }
            }
    assert(closest > 1 && dip < 22);
    printf("about face: hips dip at most %.1f cm\n", dip);
    printf("turns: soles at least %.1f cm apart, foot turned at most %.0f degrees from the hips\n", closest, twisted * 57.3f);
    Gait g;
    Biped broken = person(1, false);
    broken.toe[0] = broken.heel[0];
    assert(!g.bind(broken, {}, 0));
    printf("PASS %d steps, planted drift %.4f cm, body within %.2f cm of the game's position\n", steps, worst,
           behind);
}
