#include <cassert>
#include <cstdio>
#if __has_include("AFGuides.h")
#include "AFGuides.h"
using namespace af;
int main()
{
    Bundle b;
    std::vector<Point> shafts;
    for (int j = 0; j < 12; ++j)
        for (int k = 0; k < 11; ++k)
            shafts.push_back({float(j - 6) * .52f, -1.8f * k, 165.f - k * 2.8f});
    assert(!b.bind(shafts, 7));
    assert(b.bind(shafts, 11));
    GuideStep step;
    step.dt = 1.f / 120;
    step.contacts.add({{0, 6, 137}, {0, 8, 121}, 13.2f, 2});
    for (int frame = 0; frame < 480; ++frame)
        b.advance(step);
    auto idle = b.p[76];
    float peak = 0;
    for (int frame = 0; frame < 24; ++frame)
    {
        for (auto& pt : b.guide)
            pt.x += .6f;
        b.advance(step);
    }
    float slip = 0;
    for (int frame = 0; frame < 360; ++frame)
    {
        b.advance(step);
        slip = b.p[76].x - idle.x - 14.4f;
        peak = std::max(peak, std::abs(slip));
    }
    assert(peak > 1.3f && std::abs(slip) < 1.5f);
    for (int k = 0; k < 12; ++k)
        assert((b.p[k * 11] - b.guide[k * 11]).norm() < .0001f);
    float dry = (b.p[10] - b.p[131]).norm();
    step.wet = 1;
    for (int i = 0; i < 290; ++i)
        b.advance(step);
    float wet = (b.p[10] - b.p[131]).norm();
    assert(wet < dry * .94f);
    for (unsigned k = 1; k < b.p.size(); ++k)
        if (k % 11)
        {
            assert(std::abs((b.p[k] - b.p[k - 1]).norm() - b.length[k]) < .43f);
            assert(b.p[k].finite());
        }
    auto work = b.work;
    step.quality = profile(Tier::Dormant);
    b.advance(step);
    assert(work == b.work);
    printf("PASS lag %.3f residual %.4f, spread %.2f -> %.2f cm\n", peak, slip, dry, wet);
}
#else
int main()
{
    puts("FAIL no independent hair guides");
    return 1;
}
#endif
