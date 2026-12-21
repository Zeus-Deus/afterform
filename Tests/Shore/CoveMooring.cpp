// Shoal's sample-only response to horizontal flow. The water provider is read-only.
#include "../../Source/Afterform/ShoalBed.h"
#include <cassert>
#include <cstdio>
#if __has_include("../../Source/Afterform/ShoalMooring.h")
#include "../../Source/Afterform/ShoalMooring.h"
using namespace station;
int main()
{
    const auto sample = [](float x, float y, float immersion = 0.f)
    { return af::hydro::Sample::column({}, {0, 0, 1}, {x, y, 0}, immersion, 100); };
    Mooring a, b;
    auto level = [](const Mooring& m) { return m.axis().z > .99999f && m.flow.sq() == 0; };
    assert(level(a));
    const auto push = sample(48, 0);
    a.observe(push);
    assert(a.axis().x > 0 && a.axis().x < .02f && a.axis().y == 0);
    for (int k = 0; k < 300; ++k)
    {
        a.observe(push);
        b.observe(sample(0, -48));
    }
    const auto cap = a.axis();
    assert(cap.x > .065f && cap.x < .24f && std::abs(cap.x + b.axis().y) < .00001f);
    assert(std::abs(a.flow.x - .48f) < .00001f);
    // Tethered body only: force from water, not from wind in a dry cell.
    a.observe(sample(-48, 0));
    assert(a.axis().x > 0 && a.axis().x < cap.x && a.flow.x < 0);
    for (int k = 0; k < 480; ++k)
        a.observe(sample(100, 0, -15));
    assert(level(a));
    for (int k = 0; k < 240; ++k)
    {
        a.observe(sample(5.e5f, -3.e5f));
        assert(std::abs(a.axis().sq() - 1) < 1.e-5f && a.axis().z > .94f && a.flow.sq() <= 1.00001f);
    }
    a.observe({});
    assert(level(a));
    a.observe(push);
    a.observe(af::hydro::Sample::dry());
    assert(level(a));
    for (auto q : {Profile::Low, Profile::Medium, Profile::High})
    {
        Shoal coast;
        assert(coast.reset(q, Scenario::Coast, true, survey));
        float minX = 0, maxX = 0;
        a = {};
        for (int i = 1; i <= 480; ++i)
        {
            assert(coast.tick());
            const double v = coast.volume();
            const float p = coast.patch().peakCm();
            const auto tick = coast.elapsed();
            const auto s = coast.water(Shoal::MarkerX, Shoal::MarkerY, coast.markerZ());
            a.observe(s);
            const auto n = a.axis();
            minX = std::min(n.x, minX);
            maxX = std::max(n.x, maxX);
            assert(n.finite() && n.z > .94f && std::abs(n.sq() - 1) < 1.e-5f);
            assert(v == coast.volume() && p == coast.patch().peakCm() && tick == coast.elapsed());
        }
        std::printf("%d columns: cap.x range %.5f to %.5f\n", coast.nx(), minX, maxX);
        assert(minX < -.026f && maxX > .009f);
        assert(coast.reset(q, Scenario::Calm, true, survey));
        a = {};
        for (int i = 0; i < 80; i++)
        {
            assert(coast.tick());
            a.observe(coast.water(Shoal::MarkerX, Shoal::MarkerY, coast.markerZ()));
            assert(level(a));
        }
    }
    std::puts("PASS: mooring inertia, current reversal, air, calm, bounded axis and read-only input");
}
#else
int main()
{
    std::puts("FAIL: no angular response at the mooring");
    return 1;
}
#endif
