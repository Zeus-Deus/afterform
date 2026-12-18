#include <cassert>
#include <cstdio>
#if __has_include("AFWeave.h")
#include "AFWeave.h"
using namespace af;
int main()
{
    Weave cloth;
    // A pair of independently authored rectangular pieces with a seam open at the top.
    std::vector<unsigned> tri;
    std::vector<Node> island;
    for (int side = 0; side < 2; ++side)
        for (int j = 0; j < 12; ++j)
            for (int i = 0; i < 8; ++i)
            {
                Point rest{0, float((side ? 1 : -1) * i * 2), 100.f - j * 2};
                Node q;
                q.guide = rest;
                q.pin = j == 0 ? 1 : 0;
                q.normal = {1, 0, 0};
                q.leash = 25;
                q.skin = rest - Point{1, 0, 0};
                q.region = 2;
                unsigned k = island.size();
                island.push_back(q);
                if (i && j)
                    tri.insert(tri.end(), {k - 9, k - 1, k, k, k - 8, k - 9});
            }
    assert(!cloth.build(island, {0, 1, 1000}));
    assert(!cloth.build(island, {0, 0, 0}));
    assert(cloth.build(island, tri));
    std::vector<Pair> seam;
    for (unsigned i = 0; i < 12; ++i)
        seam.push_back({i * 8, i * 8 + 96});
    assert(!cloth.sew({{0, 192}}, Closure::Slider));
    assert(cloth.sew(seam, Closure::Slider));
    Step step;
    step.gravity = {0, 0, -981};
    step.dt = 1.f / 120;
    for (int i = 0; i < 150; ++i)
        cloth.advance(step);
    auto hem = cloth.p[88];
    assert((hem - island[88].guide).norm() < 1.5);
    auto hit = cloth.pick({15, 5, 81}, {-1, 0, 0});
    assert(hit.vertex >= 96 && hit.vertex < 192);
    // Insert a sphere from the skin side to lift the free hem; an exterior press
    // is constrained by the skin, tested separately below.
    step.contacts.add({{-1, 1, 80}, {-1, 1, 80}, 5, 17});
    float peak = 0;
    for (int i = 0; i < 34; i++)
    {
        cloth.advance(step);
        peak = std::max(peak, cloth.p[184].x);
    }
    assert(peak > 2.3);
    assert(cloth.p[0].x == 0);
    step.contacts.clear();
    for (int i = 0; i < 270; ++i)
        cloth.advance(step);
    assert(cloth.p[184].x < 1.6f);
    for (int i = 0; i < 20; ++i)
    {
        step.grab = {184, {4, 13, 85}, 1};
        cloth.advance(step);
    }
    float together = (cloth.p[184] - cloth.p[88]).norm();
    assert(together < 1.7f);
    cloth.seam.setSlider(1);
    for (int i = 0; i < 35; ++i)
        cloth.advance(step);
    float gap = (cloth.p[184] - cloth.p[88]).norm();
    assert(gap > 5);
    // Re-sew a reset garment; press through the drape, not a second fake body load.
    cloth.reset();
    step.grab = {184, {-12, 1, 78}, 1};
    for (int i = 0; i < 9; ++i)
        cloth.advance(step);
    assert(cloth.reaction[2].x < -.001f && cloth.p[184].x >= -1.0001f);
    assert(cloth.p[0].z == 100);
    auto count = cloth.work;
    step.quality = profile(Tier::Dormant);
    cloth.advance(step);
    assert(count == cloth.work);
    printf("PASS peak %.2f cm, joined %.2f cm, free %.2f cm, load %.4f, %zu vertices %zu edges\n", peak, together,
           gap, cloth.reaction[2].x, cloth.p.size(), cloth.links.size());
}
#else
int main()
{
    puts("FAIL no independent garment motion");
    return 1;
}
#endif
