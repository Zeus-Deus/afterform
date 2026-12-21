#include <cassert>
#include <cstdio>
#include <cmath>
#if __has_include("AFWaterContact.h")
#include "AFWaterContact.h"
#include "AFSea.h"
#include "AFWaterStep.h"
#include "AFWakePatch.h"
using af::Point;
using namespace af::hydro;
int main()
{
    auto river = [](Point p, double)
    { return Sample::column({p.x, p.y, 5}, {0, 0, 1}, {100, 0, 0}, 5 - p.z, 160); };
    const Point leg[] = {{10, -20, -50}, {10, -24, -40}, {10, 8, 20}, {10, -11, 94}};
    auto s = intersectChain(river, leg, 4, 0.1);
    assert(s.valid && s.segment == 1 && std::abs(s.point.y) < .01f && std::abs(s.point.z - 5) < .01f);
    auto hit = contact(river, s.point, s.point, 12, 10, 0., .01f);
    assert(hit.active() && hit.relativeCmS.x == -100 && hit.relativeCmS.z == 0);
    assert(!contact(river, {9, 0, 5}, s.point, 12, 10, 0., .01f).active()); // swept with the flow
    assert(!contact(river, {0, 0, 50}, {0, 0, 50}, 12, 10, 0., .01f).active());
    assert(!contact(river, {0, 0, -80}, {0, 0, -80}, 12, 10, 0., .01f).active());
    assert(!contact(river, {-240, 0, 5}, s.point, 12, 10, 0., .01f).active());
    assert(!contact(river, s.point, s.point, NAN, 10, 0., .01f).active());
    const Point submerged[] = {{10, 0, -150}, {10, 0, -20}};
    assert(!intersectChain(river, submerged, 2, .1).valid);
    auto jump = [](Point p, double)
    { return p.x < 0 ? Sample::dry() : Sample::column({p.x, 0, 0}, {0, 0, 1}, {}, -p.z, 300); };
    const Point across[] = {{-10, 0, -5}, {1, 0, 10}};
    assert(!intersectChain(jump, across, 2, 0).valid);
    auto slope = [](Point p, double t)
    {
        float h = .1f * p.x + float(t);
        return Sample::column({p.x, 0, h}, {-.1f, 0, 1}, {}, h - p.z, 100);
    };
    const Point rod[] = {{0, 0, -10}, {100, 0, 20}};
    auto cut = intersectChain(slope, rod, 2, 2);
    assert(cut.valid && std::abs(cut.point.x - 60) < .01f);
    Sea sea;
    assert(sea.configure({}, {}, 2000, {}));
    assert(sea.addWave({1, 0, 0}, 30, 500));
    const Point diagonal[] = {{0, 0, -300}, {225, 0, 300}};
    const auto curved = intersectChain(sea, diagonal, 2, 0);
    assert(curved.valid && curved.segment == 0);
    assert(std::abs(query(sea, curved.point, 0).immersionCm) < .005f);
    assert(std::abs(curved.point.x - (curved.point.z + 300) * (225.f / 600)) < .001f);
    const Point entryA{0, 0, 30}, entryB{0, 0, 4};
    assert(contact(river, entryA, entryB, 6, 6, .1, .05f).active()); // fast crossing near end of step
    auto vol = [](Point, double) { return Sample::volume({0, 50, 0}, 100); };
    assert(!contact(vol, s.point, s.point, 10, 10, .1, .01f).active());
    // A moving crest crosses the centre of this section, but the linear estimate
    // puts its midpoint entirely underwater. Re-sample both pose and wave time.
    Sea swell;
    assert(swell.configure({}, {}, 200, {}) && swell.addWave({1, 0, 0}, 6, 60));
    const Motion sweep{{14, 0, 3}, {-1, 0, 3}, 2, 2};
    WaterStep step{};
    step.dt = 1.f / 30;
    step.motions = &sweep;
    step.motionCount = 1;
    assert(query(swell, sweep.previous, 0).immersionCm < -2);
    assert(query(swell, sweep.current, step.dt).immersionCm > 2);
    WakePatch patch;
    StepOwner owner;
    assert(patch.configure({}, {}));
    assert(owner.advance(patch, swell, step));
    assert(patch.active() && patch.peakCm() > 0 && patch.peakFoam() > 0);
    unsigned calls = 0;
    auto tracked = [&](Point p, double t)
    {
        ++calls;
        assert(t >= 0 && t <= step.dt && std::abs(p.x - (14 - 15 * t / step.dt)) < .00001);
        return swell(p, t);
    };
    const auto crest = contact(tracked, sweep.previous, sweep.current, 2, 2, step.dt, step.dt);
    assert(crest.active() && calls > 3 && calls <= 27);
    const double when = (14 - crest.point.x) / 15 * step.dt;
    const auto actual = query(swell, {crest.point.x, 0, 3}, when);
    assert(std::abs(actual.immersionCm) < 2 && std::abs(actual.surface.z - crest.point.z) < .0001f);
    assert(std::abs(crest.relativeCmS.z + actual.velocity.z) < .0001f);
    // A gap during refinement is not a crossing. Unknown is retryable, dry is a no-op.
    for (bool missing : {true, false})
    {
        owner.reset(patch);
        auto gap = [&](Point p, double t)
        {
            if (p.x > 7 && p.x < 14)
                return missing ? Sample{} : Sample::dry();
            return swell(p, t);
        };
        assert(owner.advance(patch, gap, step) == !missing);
        assert(!patch.active() && owner.time() == (missing ? 0 : step.dt));
        if (missing)
            assert(owner.advance(patch, swell, step) && patch.active());
    }
    calls = 0;
    auto cliff = [&](Point p, double)
    {
        ++calls;
        float z = p.x < 8 ? 10.f : -10.f;
        return Sample::column({p.x, 0, z}, {0, 0, 1}, {}, z - p.z, 100);
    };
    assert(!contact(cliff, sweep.previous, sweep.current, 2, 2, step.dt, step.dt).active());
    assert(calls <= 27);
    calls = 0;
    auto flat = [&](Point p, double t)
    {
        ++calls;
        return river(p, t);
    };
    assert(contact(flat, entryA, entryB, 6, 6, .1, .05f).active() && calls == 3);
    std::puts("PASS motion relative to water, articulated crossings, sloped surface, no submerged ripples");
}
#else
int main()
{
    std::puts("FAIL no water contact sampler");
    return 1;
}
#endif
