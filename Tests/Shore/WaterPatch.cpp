#include <cassert>
#include <cstdio>
#include <cmath>
#if __has_include("AFWakePatch.h")
#include "AFWakePatch.h"
using af::Point;
using namespace af::hydro;
constexpr float dt = 1.f / 60;
int main()
{
    WakePatch p;
    assert(!p.active() && !p.impact({}, 1.f) && !p.advance(dt));
    assert(p.configure({}, {}, {81, 480, 32}));
    const auto* memory = p.data();
    assert(p.side() == 81 && p.spacingCm() == 6 && p.workSteps() == 0);
    for (int i = 0; i < 500; i++)
        assert(p.advance(dt));
    assert(!p.active() && p.workSteps() == 0 && p.capacityBytes() > 0);
    assert(p.impact({}, 1));
    assert(p.read({}).foam == 1 && p.peakFoam() == 1);
    assert(p.impact({120, 0, 0}, .25f) && p.peakFoam() == 1);
    p.reset();
    assert(p.disturb({{2, 1, 0}, {120, 0, 0}, 10, 12, 1}, dt));
    float stamped = 0;
    for (unsigned i = 0; i < p.side() * p.side(); ++i)
        stamped = std::max(stamped, p.data()[i].foam);
    assert(stamped > 0 && p.peakFoam() == stamped && p.workSteps() == 0);
    p.reset();
    assert(!p.impact({2500, 0, 0}, .8f));
    assert(p.impact({18, 6, 0}, .85f));
    assert(p.advance(dt));
    auto h = p.read({18, 6, 0}).heightCm;
    assert(h > .2f && p.active());
    auto crest = p.read({18, 6, 0});
    assert(p.follow({60, -54, 0}));
    assert(p.centre().x == 60 && p.centre().y == -54);
    assert(std::abs(p.read({18, 6, 0}).heightCm - h) < 1.e-6f);
    assert(p.read({18, 6, 0}).foam == crest.foam);
    assert(!p.configure({}, {}, {2, 480, 32}));
    assert(!p.advance(0) && !p.advance(NAN) && !p.advance(.2f));
    assert(!p.follow({NAN, 0, 0}) && !p.impact({}, NAN));
    assert(std::abs(p.read({18, 6, 0}).heightCm - h) < 1.e-6f);
    for (int i = 0; i < 160; i++)
    {
        Point q{float(i) * 2, 0, 0};
        p.follow(q);
        assert(p.disturb({q, {120, 0, 0}, 10, 12, 1}, dt));
        assert(p.advance(dt));
        for (unsigned j = 0; j < p.side(); ++j)
        {
            for (unsigned k : {j, j * p.side(), (j + 1) * p.side() - 1, (p.side() - 1) * p.side() + j})
            {
                auto c = p.data()[k];
                assert(!c.heightCm && !c.rateCmS && !c.foam);
            }
        }
    }
    assert(p.peakCm() > .05f && p.peakFoam() > .3f && p.active());
    const auto before = p.peakCm();
    const auto timing = p.workSteps();
    for (int i = 0; i < 60; i++)
        assert(p.advance(dt));
    assert(p.peakCm() > 0 && p.peakCm() < before && p.peakFoam() < .05f);
    float previous = p.peakCm();
    for (int i = 0; i < 900 && p.active(); i++)
    {
        previous = p.peakCm();
        assert(p.advance(dt));
    }
    assert(!p.active() && previous < .005f && p.peakCm() == 0 && p.workSteps() > timing);
    assert(p.data() == memory || p.capacityBytes() == 2 * 81 * 81 * sizeof(WakeCell));
    p.impact({300, 0, 0}, .7f);
    p.advance(dt);
    p.follow({-1000, 0, 0});
    assert(!p.active() && p.peakCm() == 0 && p.peakFoam() == 0);
    assert(!p.disturb({}, dt));
    p.reset();
    assert(p.workSteps() == 0);
    // Dropping detail should release the high-resolution storage, not merely shrink size().
    assert(p.configure({}, {}, {257, 480, 32}));
    assert(p.configure({}, {}, {41, 480, 32}));
    assert(p.capacityBytes() == 2 * 41 * 41 * sizeof(WakeCell));
    std::printf("PASS moving grid wet edge, overlap, sleep, reset; driven peak %.4f cm, last %.6f cm\n", before,
                previous);
}
#else
int main()
{
    std::puts("FAIL no world-locked propagating patch");
    return 1;
}
#endif
