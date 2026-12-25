#include <cassert>
#include <cstdio>
#include "AFHand.h"
using namespace af;
// A right hand hanging in a half-relaxed bind pose; side -1 mirrors it.
static HandRig fingers(float side, float size)
{
    HandRig r;
    r.wrist = {0, 0, 0};
    const float start[5][2] = {{3.2f, -2.5f}, {3.4f, -9}, {1.2f, -9.4f}, {-1, -9}, {-3, -8.2f}};
    const float bone[5][3] = {
        {3.4f, 3.2f, 2.8f}, {4, 2.6f, 2.3f}, {4.4f, 2.9f, 2.4f}, {4, 2.7f, 2.4f}, {3.1f, 2, 2}};
    for (int f = 0; f < 5; ++f)
    {
        Point p{start[f][0], 0, start[f][1]};
        float a = f ? .1f : .2f;
        r.joint[f][0] = Point{p.x, p.y * side, p.z} * size;
        for (int k = 0; k < 3; ++k)
        {
            a += k ? .17f : .08f;
            const Point d =
                f ? Point{0, -std::sin(a), -std::cos(a)} : Point{.62f, -std::sin(a) * .8f, -.7f}.unit({});
            p += d * bone[f][k];
            r.joint[f][k + 1] = Point{p.x, p.y * side, p.z} * size;
        }
    }
    r.thickness = .75f * size;
    return r;
}
int main()
{
    float widest = 0, deepest = 0;
    for (float size : {.8f, 1.f, 1.2f})
        for (float radius : {1.f, 1.6f, 2.4f, 3.2f})
        {
            HandShape both[2];
            for (int i = 0; i < 2; ++i)
            {
                Hand h;
                assert(h.bind(fingers(i ? 1.f : -1.f, size), i ? 1.f : -1.f));
                assert(h.palm.y * (i ? 1 : -1) < -.9f); // palms face the body
                Prop bar;
                bar.radius = radius;
                bar.side = h.across;
                bar.up = h.reach;
                bar.face = h.palm;
                bar.half = {7, 0, 0};
                bar.at = mix(h.rig.joint[1][0], h.rig.joint[4][0], .42f) + h.reach * (-.2f * size)
                         + h.palm * (radius + .75f * size);
                bar = h.seat(bar);
                const HandShape s = h.close(bar);
                for (int f = 0; f < 5; ++f)
                {
                    float touch = 1.e6f;
                    for (int k = f ? 0 : 1; k < 3; ++k)
                    {
                        const float d = h.clearance(s, f, k, bar);
                        deepest = std::max(deepest, -d);
                        touch = std::min(touch, d);
                    }
                    widest = std::max(widest, touch);
                }
                // A thin bar needs a real fist, a thick one an open curve.
                const float bend = s.curl[2][0] + s.curl[2][1] + s.curl[2][2];
                assert(radius > 3 || bend > 1.4f);
                both[i] = s;

                // Opening and closing is smooth and settles where it should.
                h.hold(bar);
                h.grip = 1;
                float jump = 0, last = h.shape.curl[2][1];
                for (int t = 0; t < 180; ++t)
                {
                    h.advance({{}, {}}, 0, 1.f / 120);
                    jump = std::max(jump, std::abs(h.shape.curl[2][1] - last));
                    last = h.shape.curl[2][1];
                }
                assert(jump < .2f && std::abs(last - s.curl[2][1]) < .02f);
                h.release();
                h.grip = 0;
                float low = 9, high = -9;
                for (int t = 0; t < 1200; ++t)
                {
                    h.advance({{}, {}}, 0, 1.f / 120);
                    if (t > 200)
                    {
                        low = std::min(low, h.shape.curl[3][1]);
                        high = std::max(high, h.shape.curl[3][1]);
                    }
                }
                assert(high - low > .03f && high - low < .2f); // resting, not frozen
                // Ask for a direction and get it.
                const Rotor turn = h.facing({1, 0, 0}, {0, 0, 1});
                assert((turn * h.reach - Point{1, 0, 0}).norm() < .002f);
                assert((turn * h.across - Point{0, 0, 1}).norm() < .002f);
                const Point bar1{0, -1, 0}, arm{.7f, 0, -.7f};
                const Rotor roll = h.along(bar1, arm);
                assert((roll * h.across - bar1).norm() < .002f);
                assert((roll * h.reach).dot(arm.unit({})) > .999f);
            }
            for (int f = 0; f < 5; ++f)
                for (int k = 0; k < 3; ++k)
                    assert(std::abs(both[0].curl[f][k] - both[1].curl[f][k]) < .045f);
            assert(std::abs(both[0].swing - both[1].swing) < .11f);
        }
    printf("PASS hands: no finger further than %.2f cm from what it holds, none deeper than %.2f cm\n", widest,
           deepest);
    assert(widest < .25f && deepest < .12f);
}
