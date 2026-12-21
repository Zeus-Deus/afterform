#include <cassert>
#include <cstdio>
#include <cmath>
#if __has_include("../../Source/Afterform/Shoal.h")
#include "../../Source/Afterform/Shoal.h"
#elif __has_include("../../Examples/Water/Shoal.h")
#include "../../Examples/Water/Shoal.h"
#else
int main()
{
    std::puts("FAIL no shared game-side station");
    return 1;
}
#endif
#ifdef AF_STATION_EXAMPLE
using namespace station;
int main()
{
    Shoal s;
    assert(!s.tick() && s.water(0, 0).domain == af::hydro::Domain::Unknown);
    // A bad survey after a valid setup must not expose the half-written grid or stale wake.
    assert(s.reset(Profile::Medium, Scenario::Calm));
    assert(s.splash(0, 0) && s.tick());
    assert(!s.reset(Profile::Medium, Scenario::Calm, false,
                    [](double x, double, double) -> BedCell { return {x > 12 ? NAN : -.5, false}; }));
    assert(!s.tick() && !s.water(0, 0).known() && !s.cell(0, 0).valid && s.wake(0, 0).heightCm == 0);
    // A project-owned terrain sampler may capture local state. No global current world.
    double floor = -.375;
    int calls = 0;
    auto sample = [&](double x, double y, double) -> BedCell
    {
        ++calls;
        return {floor, x > 0 && y > 0};
    };
    assert(s.resetOn(Profile::Medium, Scenario::Calm, false, sample));
    floor = -1.;
    assert(s.tick() && s.water(.5f, .5f).domain == af::hydro::Domain::Dry);
    assert(std::abs(s.water(.5f, -.5f).depthCm - 37.5f) < .001f && calls == s.nx() * s.ny());
    for (auto profile : {Profile::Low, Profile::Medium, Profile::High})
    {
        // A sloping bed distinguishes the cells on the two sides of every face.
        assert(s.reset(profile, Scenario::Calm, false,
                       [](double x, double y, double) -> BedCell { return {-1 - (x + y) / 32, false}; }));
        for (bool vertical : {false, true})
        {
            const int count = vertical ? s.ny() : s.nx();
            for (int i = 0; i <= count; ++i)
            {
                const float face = float((i - s.nx() / 4) * 96. / (5 * s.nx()));
                for (float p : {std::nextafter(face, -INFINITY), face, std::nextafter(face, INFINITY)})
                {
                    const int j = p < face ? i - 1 : i;
                    const auto cell = vertical ? s.cell(s.nx() / 4, j) : s.cell(j, s.ny() / 2);
                    const float x = vertical ? 0 : p, y = vertical ? p : 0;
                    const auto q = s.water(x, y);
                    assert(q.known() == cell.valid && s.blocked({x, y, 0}) == !cell.valid);
                    if (cell.valid)
                    {
                        assert(q.hasSurface() && q.depthCm == float(100 * cell.depthM));
                        assert(std::abs(q.surface.x - 100 * x) < .0002f
                               && std::abs(q.surface.y - 100 * y) < .0002f);
                    }
                }
            }
        }
        assert(s.water(Shoal::X0, Shoal::Y0).surface.x == -480.f);
        assert(s.elapsed() == 0);
        assert(s.reset(profile, Scenario::Coast));
        assert(s.elapsed() == 0 && s.water(0, 0).hasSurface() && !s.water(-5, 0).known());
        assert(s.water(-4.65f, 0).domain == af::hydro::Domain::Dry);
        assert(s.water(Shoal::X0, 0).known() && s.water(.4f, Shoal::Y0).hasSurface());
        assert(!s.water(std::nextafter(Shoal::X0, -INFINITY), 0).known());
        assert(!s.water(.4f, std::nextafter(Shoal::Y0, -INFINITY)).known());
        assert(!s.water(14.4f, 0).known() && !s.water(.4f, 4.8f).known());
        assert(s.water(s.frontM(), 0).hasSurface());
        assert(s.water(std::nextafter(s.frontM(), -INFINITY), 0).domain == af::hydro::Domain::Dry);
        assert(!s.splash(-4.65f, 0) && !s.splash(NAN, 0));
        const double mass = s.volume();
        float lowest = 100, highest = -100;
        float maxSplash = 0, maxDry = 0, aveHeave = 0, minHeave = 100, maxHeave = -100;
        for (int tick = 0; tick < 720; ++tick)
        {
            if (tick == 240)
                assert(s.splash(1, 0));
            assert(s.tick());
            if (tick > 90)
            {
                float contact = s.frontM();
                lowest = std::min(lowest, contact);
                highest = std::max(highest, contact);
                for (int i = 0; i < s.nx(); ++i)
                {
                    auto c = s.cell(i, s.ny() / 2);
                    if (!c.wet)
                        maxDry = std::max(maxDry, float(c.recentWet01));
                }
            }
            if (tick > 239 && tick < 265)
                maxSplash = std::max(maxSplash, float(s.wake(1, 0).heightCm));
            if (tick >= 180)
            {
                float z = s.markerZ();
                minHeave = std::min(minHeave, z);
                maxHeave = std::max(maxHeave, z);
                aveHeave += z;
            }
            assert(s.elapsed() == (tick + 1) / 60.);
        }
        assert(std::abs(s.volume() - mass - s.boundary()) < .000001);
        std::printf(
            "coast %d x %d front [%.3f %.3f] m, wet history %.3f, impact %.3f cm, buoy [%.3f %.3f] m, mean %.3f\n",
            s.nx(), s.ny(), lowest, highest, maxDry, maxSplash, minHeave, maxHeave, aveHeave / 540);
        assert(highest - lowest > .45f && maxDry > .9f && maxSplash > .3f && maxHeave - minHeave > .08f);
        assert(std::abs(aveHeave / 540) < .35f && minHeave > -.6f && maxHeave < .65f);
        assert(s.reset(profile, Scenario::Calm));
        assert(s.tick());
        const float initialHeave = s.markerZ();
        for (int tick = 1; tick < 240; ++tick)
            assert(s.tick());
        assert(std::abs(s.water(1, 0).surface.z) < .001f && std::abs(s.markerZ()) < .0001f);
        assert(s.splash(1, 0));
        assert(s.tick());
        assert(s.wake(1, 0).heightCm > 0);
        assert(s.reset(profile, Scenario::Calm) && s.wake(1, 0).heightCm == 0);
        // An external ripple may load the float. Its own wake must not keep it bobbing forever.
        assert(s.splash(Shoal::MarkerX - .36f, Shoal::MarkerY, 1.8f));
        float externalLift = 0;
        for (int tick = 0; tick < 360; ++tick)
        {
            assert(s.tick());
            externalLift = std::max(externalLift, std::abs(s.markerZ()));
        }
        std::printf("external heave %.4f cm; tail %.5f cm\n", 100 * externalLift, 100 * s.markerZ());
        assert(externalLift > .0005f && externalLift < .13f && std::abs(s.markerZ()) < .00025f);
        assert(s.reset(profile, Scenario::Calm) && s.tick() && s.markerZ() == initialHeave && !s.patch().active());
    }
    std::puts("PASS one renderer-free coast: clock, budgets, wet front, mass, marker load and calm control");
}
#endif
