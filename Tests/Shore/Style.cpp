#include <cassert>
#include <cstdio>
#include <fstream>
#include "AFStyle.h"
using namespace af;
static Biped person()
{
    Biped b;
    b.pelvis = {0, 0, 96};
    b.spine = {0, 0, 106};
    b.chest = {0, 0, 128};
    b.head = {0, 0, 156};
    for (int i = 0; i < 2; ++i)
    {
        const float y = i ? 1.f : -1.f;
        b.hip[i] = {0, 9 * y, 92};
        b.knee[i] = {1.5f, 9 * y, 50};
        b.ankle[i] = {0, 9 * y, 8};
        b.heel[i] = {-6, 9 * y, 0};
        b.toe[i] = {17, 10 * y, 0};
        b.shoulder[i] = {0, 18 * y, 146};
        b.elbow[i] = {0, 22 * y, 118};
        b.hand[i] = {3, 23 * y, 93};
    }
    return b;
}
int main()
{
    std::ifstream in("Content/Motion/Walks.afs", std::ios::binary);
    std::vector<float> d;
    for (float f; in.read(reinterpret_cast<char*>(&f), 4);)
        d.push_back(f);
    StyleNet net;
    assert(net.load(d.data(), d.size()) && net.styles == 12);
    StyleNet bad;
    assert(!bad.load(d.data(), d.size() - 1) && !bad.styles && !bad.load(nullptr, 0));
    auto broken = d;
    broken[900] = NAN;
    assert(!bad.load(broken.data(), broken.size()));

    float slip = 0, shortest = 0, stoop[12]{}, reach[12]{};
    for (int s = 0; s < net.styles; ++s)
        for (float dt : {1.f / 30, 1.f / 60, 1.f / 120})
        {
            Gait g;
            assert(g.bind(person(), {}, 0));
            Persona p;
            p.net = &net;
            p.wear(s);
            p.seed = s + 1;
            const float pace = net.habit[s].speed * g.legLength();
            float x = 0, v = 0;
            int n = 0;
            Point was[2];
            bool down[2]{};
            for (float t = 0; t < 12; t += dt)
            {
                v += ((t < 9 ? pace : 0) - v) * (1 - std::exp(-dt * 4));
                x += v * dt;
                // Change mood halfway through a walk.
                if (dt < .01f)
                {
                    p.to = (s + 1) % net.styles;
                    p.blend = sat((t - 6) / 1.5f);
                }
                p.drive(g, dt);
                g.advance({x, 0, 0}, 0, dt);
                shortest = std::max(shortest, g.reachError);
                for (int i = 0; i < 2; ++i)
                {
                    const bool now = !g.foot[i].swinging;
                    if (now && down[i])
                        slip = std::max(slip, (g.foot[i].flat - was[i]).norm());
                    down[i] = now;
                    was[i] = g.foot[i].flat;
                }
                assert(g.pose.head.at.finite() && g.pose.hand[0].at.finite());
                if (t > 3 && t < 6)
                {
                    ++n;
                    stoop[s] += (g.pose.chest.turn * Point{0, 0, 1}).x;
                    reach[s] += (g.pose.hand[0].at - g.pose.upperArm[0].at).x;
                }
            }
            assert(g.manner.weight < .05f); // stands like itself again once it stops
            if (dt > .01f)
                stoop[s] = reach[s] = 0;
            else
                stoop[s] /= n, reach[s] /= n;
        }
    assert(slip < .001f && shortest < .5f);
    assert(stoop[2] > stoop[0] + .3f);  // Old bends over
    assert(reach[6] > reach[0] + 25);   // Zombie holds the arms out
    assert(stoop[3] > stoop[4] + .15f); // Depressed slumps, Proud does not
    printf("PASS 12 learned walks at 3 frame rates: planted feet moved %.4f cm, legs short by %.2f cm\n", slip,
           shortest);
}
