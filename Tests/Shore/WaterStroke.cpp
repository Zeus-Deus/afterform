// A stroke is a moving, water-relative contact, not a string of new vertical impacts.
#include <cassert>
#include <cmath>
#include <cstdio>
#if __has_include("../../Source/Afterform/Shoal.h")
#include "../../Source/Afterform/Shoal.h"
#else
#include "../../Examples/Water/Shoal.h"
#endif
#ifndef AF_STATION_STROKE
int main()
{
    std::puts("FAIL no continuous water stroke");
    return 1;
}
#else
using namespace station;
int main()
{
    Shoal s;
    assert(!s.drag(0, 0));
    // Same 60 Hz trajectory, fewer samples per second. A batch supplies its endpoint,
    // not a jump on the first step followed by several steps at rest.
    auto stroke = [&](unsigned stride)
    {
        assert(s.reset(Profile::Medium, Scenario::Calm, false));
        assert(s.splash(-1.5f, 0, 1.7f) && s.drag(-1.5f, 0));
        for (unsigned tick = stride; tick <= 24; tick += stride)
        {
            assert(s.drag(-1.5f + .041f * tick, 0));
            for (unsigned left = stride; left > 0; --left)
                assert(s.tick(left));
        }
        s.endDrag();
        assert(s.elapsed() == .4);
        return s.patch().peakCm();
    };
    const float ref = stroke(1);
    assert(ref > 2.f);
    for (unsigned stride : {2, 3, 4, 6, 8, 24})
    {
        const float peak = stroke(stride);
        std::printf("paddle %u ticks per input: %.5f cm\n", stride, peak);
        assert(std::abs(peak - ref) < .002f);
    }
    const auto t = s.elapsed();
    assert(!s.tick(0) && !s.tick(121) && s.elapsed() == t);
    for (auto quality : {Profile::Low, Profile::Medium, Profile::High})
    {
        assert(s.reset(quality, Scenario::Calm, false));
        assert(!s.drag(NAN, 0) && !s.drag(-4.3f, 0));
        assert(s.drag(0, 0) && s.tick() && s.drag(0, 0) && s.tick());
        assert(!s.patch().active());
        assert(s.drag(.8f, 0) && s.drag(0, 0) && s.tick());
        assert(!s.patch().active()); // latest input, not a render-rate dependent pile of stamps
        assert(s.drag(2, 0) && s.tick() && !s.patch().active()); // teleport
        s.endDrag();
        assert(s.drag(0, 0) && s.tick() && !s.patch().active());
        const double before = s.volume();
        for (int i = 1; i <= 38; ++i)
        {
            assert(s.drag(i * .041f, 0) && s.tick());
        }
        const auto leading = s.wake(1.76f, 0), trailing = s.wake(1.08f, 0);
        // Vertical velocity reverses immediately behind the tool, while the actual trough
        // trails by two radii or more, depending on grid spacing and propagation speed.
        assert(leading.heightCm > .2f && trailing.heightCm < -.5f && s.patch().peakFoam() > .65f);
        assert(leading.rateCmS > 5 && s.wake(1.29f, 0).rateCmS < -15.f);
        assert(std::abs(s.volume() - before) < 1.e-6 && s.markerZ() == 0);
        const float peak = s.patch().peakCm();
        assert(peak > .25f && peak < 6.99f);
        assert(!s.drag(0, INFINITY));
        assert(s.drag(-.4f, 0) && s.tick() && s.wake(-.4f, 0).foam == 0.f);
        // The short wake should survive a human gesture, but disappear once the surface rests.
        for (int i = 0; i < 180; ++i)
        {
            assert(s.tick());
            if (i == 32)
                assert(s.patch().peakFoam() > .14f && s.patch().peakFoam() < .35f);
        }
        assert(s.patch().peakFoam() < .002f);
        assert(s.reset(quality, Scenario::Calm, true));
        assert(s.drag(-.32f, 0) && s.tick() && s.patch().peakFoam() < .001f);
        assert(s.drag(-.08f, 0));
        s.endDrag();
        assert(s.tick() && s.patch().peakFoam() < .001f);
        std::printf("PASS: fixed-clock drag, signed bow/stern, no marks on teleport, height %.3f cm\n", peak);
    }
}
#endif
