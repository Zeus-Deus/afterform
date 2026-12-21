// A game module can replace the wake response without replacing the clock or water queries.
#include <cassert>
#include <cstdio>
#include <cmath>
#if __has_include("../../Examples/Water/FoamTrail.h")
#include "../../Examples/Water/FoamTrail.h"
using af::Point;
using namespace af::hydro;
int main()
{
    static_assert(sizeof(example::FoamTrail) < 1024);
    example::FoamTrail trail;
    StepOwner clock;
    auto river = [](Point p, double)
    {
        if (p.y > 60)
            return Sample{};
        if (p.y < -60)
            return Sample::dry();
        return Sample::column({p.x, p.y, 5}, {0, 0, 1}, {60, 0, 0}, 5 - p.z, 160);
    };
    const Point at{0, 0, 5};
    Motion free{{-1, 0, 5}, at, 10, 10}, held{at, at, 10, 10};
    const Impact hits[] = {{{0, -65, 0}, 1, 12}, {{0, 64, 0}, 1, 12}};
    WaterStep batch{1, 1.f / 60, {}, {60, 0, 0}, &free, 1, hits, 1};
    assert(clock.advance(trail, river, batch) && !trail.active());
    batch.id = 2;
    batch.motions = &held;
    batch.impactCount = 2;
    const auto t = clock.time();
    assert(!clock.advance(trail, river, batch) && !trail.active() && t == clock.time());
    batch.impactCount = 0;
    assert(clock.advance(trail, river, batch) && trail.active());
    Point advected{1, 0, 5};
    const auto base = query(river, advected, clock.time());
    auto ink = overlay(base, trail, {});
    assert(ink.aeration > .05f && ink.surface.z == 5 && ink.velocity.x == 60 && ink.velocity.z == 0);
    assert(ink.depthCm == base.depthCm && ink.normal.z == 1 && ink.immersionCm == base.immersionCm);
    assert(!clock.advance(trail, river, batch));
    batch.motionCount = 0;
    for (int i = 0; i < 30; ++i)
    {
        ++batch.id;
        assert(clock.advance(trail, river, batch));
    }
    auto mark = trail.read({31, 0, 5});
    assert(mark.foam > 0 && mark.foam < ink.aeration && trail.read(advected).foam == 0);
    for (int i = 0; i < 360; ++i)
    {
        ++batch.id;
        assert(clock.advance(trail, river, batch));
    }
    assert(!trail.active());
    Impact drop{at, 1, 16};
    batch.impacts = &drop;
    batch.impactCount = 1;
    for (int i = 0; i < 64; ++i)
    {
        ++batch.id;
        assert(clock.advance(trail, river, batch));
    }
    assert(trail.active() && trail.read(advected).foam > .6f && trail.read(advected).foam <= 1.f);
    clock.reset(trail);
    assert(!trail.active() && clock.time() == 0);
    std::puts("PASS: game-owned foam only, no displacement, advected marks and bounded storage");
}
#else
int main()
{
    std::puts("FAIL no project-owned trail response");
    return 1;
}
#endif
