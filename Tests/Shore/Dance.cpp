#include <cassert>
#include <cstdio>
#include <fstream>
#include "AFDance.h"
using namespace af;
static Biped person(float s)
{
    Biped b;
    b.pelvis = Point{0, 0, 96} * s;
    b.spine = Point{0, 0, 106} * s;
    b.chest = Point{0, 0, 128} * s;
    b.head = Point{0, 0, 156} * s;
    for (int i = 0; i < 2; ++i)
    {
        const float y = i ? 1.f : -1.f;
        b.hip[i] = Point{0, 9 * y, 92} * s;
        b.knee[i] = Point{1.5f, 9 * y, 50} * s;
        b.ankle[i] = Point{0, 9 * y, 8} * s;
        b.heel[i] = Point{-6, 9 * y, 0} * s;
        b.toe[i] = Point{17, 10 * y, 0} * s;
        b.shoulder[i] = Point{0, 18 * y, 146} * s;
        b.elbow[i] = Point{0, 22 * y, 118} * s;
        b.hand[i] = Point{3, 23 * y, 93} * s;
    }
    return b;
}
int main()
{
    std::ifstream in("Content/Motion/Dances.afs", std::ios::binary);
    std::vector<float> d;
    for (float f; in.read(reinterpret_cast<char*>(&f), 4);)
        d.push_back(f);
    StyleNet net;
    assert(!net.load(d.data(), d.size())); // a dance file is not a walk file
    assert(net.load(d.data(), d.size(), Dancer::Out) && net.styles >= 2);
    float slip = 0, shortest = 0, jump = 0, fewest = 99, same = 99;
    for (float size : {.8f, 1.f, 1.25f})
        for (float dt : {1.f / 30, 1.f / 60, 1.f / 120})
            for (int kind = 0; kind < 2 * net.styles; ++kind)
            {
                Gait g;
                assert(g.bind(person(size), {}, 0));
                Dancer who;
                who.net = &net;
                who.play(kind / 2);
                who.mirror = kind & 1;
                who.seed = kind + 3;
                Point was[2], hand = g.pose.hand[1].at;
                bool down[2]{};
                int steps = 0;
                std::vector<Point> bar[2];
                for (float t = 0; t < 14; t += dt)
                {
                    if (kind / 2 == 0 && t > 5)
                        who.to = 1, who.blend = sat((t - 5) / 2); // melt one dance into the next
                    who.drive(g, dt, t < 11 ? 1.f : 0.f);
                    g.advance({}, 0, dt);
                    shortest = std::max(shortest, g.reachError / size);
                    for (int i = 0; i < 2; ++i)
                    {
                        // Judge contact by the pose itself: a sole on the floor may not travel.
                        const bool now = g.pose.foot[i].at.z < 8.01f * size;
                        if (now && down[i])
                            slip = std::max(slip, (g.pose.foot[i].at - was[i]).norm());
                        steps += now && !down[i] && t > .5f;
                        down[i] = now;
                        was[i] = g.pose.foot[i].at;
                    }
                    jump = std::max(jump, (g.pose.hand[1].at - hand).norm() / dt / size);
                    hand = g.pose.hand[1].at;
                    assert(hand.finite() && g.pose.head.at.finite());
                    const int n = int(t / who.period());
                    if (kind == 2 && (n == 2 || n == 4))
                        bar[n / 2 - 1].push_back(hand);
                }
                fewest = std::min(fewest, float(steps));
                if (kind == 2)
                {
                    float apart = 0;
                    const size_t n = std::min(bar[0].size(), bar[1].size());
                    for (size_t i = 0; i < n; ++i)
                        apart = std::max(apart, (bar[0][i] - bar[1][i]).norm());
                    same = std::min(same, apart);
                }
                assert(!g.steps.active && g.manner.weight < .05f);
            }
    printf("dances: slip %.4f cm, legs short %.2f cm, fastest hand %.0f cm/s, at least %.0f steps, bars differ by "
           "%.1f cm\n",
           slip, shortest, jump, fewest, same);
    assert(slip < .02f && shortest < .5f && jump < 900 && fewest >= 5 && same > 1);
    puts("PASS dances keep their feet, blend, mirror, vary and stop");
}
