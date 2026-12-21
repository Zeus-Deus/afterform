#include <cassert>
#include <cstdio>
#include <cmath>
#if __has_include("AFRingWake.h")
#include "AFRingWake.h"
#include "AFWaterStep.h"
using af::Point;
using namespace af::hydro;
int main()
{
    RingWake ring;
    static_assert(sizeof(RingWake) < 1400);
    assert(!ring.advance(.1f));
    assert(ring.configure({}, {}, {41, 480, 32}));
    float dt = 1.f / 60;
    StepOwner clock;
    auto flow = [](Point p, double) { return Sample::column({p.x, p.y, 0}, {0, 0, 1}, {60, 0, 0}, -p.z, 120); };
    const Motion held{{}, {}, 10, 12}, drift{{}, {1, 0, 0}, 10, 12};
    WaterStep step{};
    step.dt = dt;
    step.transport = {60, 0, 0};
    step.motions = &drift;
    step.motionCount = 1;
    assert(clock.advance(ring, flow, step) && !ring.active());
    step.id = 1;
    step.motions = &held;
    assert(clock.advance(ring, flow, step) && ring.active());
    auto sample = overlay(flow({}, 0), ring, {});
    assert(sample.valid() && sample.aeration > .1f && sample.immersionCm != 0.f);
    float h = ring.read({1, 0, 0}).heightCm;
    assert(ring.follow({60, 0, 0}) && ring.read({1, 0, 0}).heightCm == h);
    assert(ring.follow({900, 0, 0}) && !ring.active());
    assert(!ring.impact({0, 0, 0}, .8f));
    assert(ring.impact({900, 0, 0}, .8f));
    float first = ring.read({978, 0, 0}).heightCm;
    for (int i = 0; i < 30; ++i)
        assert(ring.advance(dt));
    assert(std::abs(ring.read({990, 0, 0}).heightCm) > std::abs(first) + .01f);
    for (int i = 0; i < 400; ++i)
        assert(ring.advance(dt));
    assert(!ring.active() && !ring.read({900, 0, 0}).heightCm);
    clock.reset(ring);
    for (unsigned i = 1; i <= 180; ++i)
    {
        step.id = i;
        assert(clock.advance(ring, flow, step));
    }
    assert(ring.active() && std::abs(ring.read({0, 0, 0}).heightCm) < 8.01f);
    for (float sign : {1.f, -1.f})
    {
        ring.reset();
        for (int i = 0; i < 8; ++i)
            assert(ring.impact({}, sign * 2));
        for (int i = 0; i < 4; ++i)
        {
            assert(ring.advance(.005f));
            const auto centre = ring.read({});
            assert(centre.heightCm == sign * 8 && centre.foam > 0);
            assert(centre.rateCmS == 0 && overlay(flow({}, 0), ring, {}).velocity.z == 0);
        }
        assert(ring.advance(.02f));
        const auto falling = ring.read({});
        assert(std::abs(falling.heightCm) < 8 && sign * falling.rateCmS < 0);
    }
    std::printf("PASS grid-free wake backend: same contact owner, %zu bytes, anchored propagation and sleep\n",
                sizeof(ring));
}
#else
int main()
{
    std::puts("FAIL no grid-free wake backend");
    return 1;
}
#endif
