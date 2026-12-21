#include <cassert>
#include <cstdio>
#include <cmath>
#include <vector>
#if __has_include("../../Source/Afterform/Shoal.h")
#include "../../Source/Afterform/Shoal.h"
#else
#include "../../Examples/Water/Shoal.h"
#endif
#if defined(AF_STATION_FIELDS)
using namespace station;
int main()
{
    Shoal s;
    assert(s.reset(Profile::Medium, Scenario::Coast));
    const int count = s.nx() * s.ny();
    std::vector<Pixel> output(count);
    assert(!s.frame(nullptr, count) && !s.frame(output.data(), count - 1));
    float white = 0, foamFar = 0, wakeAtBuoy = 0;
    for (int tick = 0; tick < 600; ++tick)
    {
        assert(s.tick());
        wakeAtBuoy = std::max(wakeAtBuoy, std::abs(s.wake(Shoal::MarkerX + .1f, Shoal::MarkerY).heightCm));
        if (tick % 4)
            continue;
        assert(s.frame(output.data(), count));
        for (int i = 0; i < count; ++i)
        {
            auto c = s.cell(i % s.nx(), i / s.nx());
            auto pixel = output[i];
            assert(std::abs(pixel.surfaceM - c.heightM) < .00001f && std::abs(pixel.depthM - c.depthM) < .00001f);
            assert(std::abs(pixel.recentWet - c.recentWet01) < .00001f && pixel.air >= 0 && pixel.air <= 1);
            if (!c.wet)
                assert(pixel.air == 0);
            if (i % s.nx() < 18)
                white = std::max(white, pixel.air);
            if (i % s.nx() > 50 && i % s.nx() < 84)
                foamFar = std::max(foamFar, pixel.air);
        }
        // Presentation must neither integrate nor duplicate contacts.
        const auto v = s.volume(), t = s.elapsed();
        auto second = output;
        assert(s.frame(second.data(), count));
        for (int i = 0; i < count; ++i)
            assert(output[i].air == second[i].air && output[i].surfaceM == second[i].surfaceM);
        assert(s.volume() == v && t == s.elapsed());
    }
    std::printf("coastal field: peak foam %.4f, offshore %.4f, buoy disturbance %.3f cm\n", white, foamFar,
                wakeAtBuoy);
    assert(white > .05f && white > foamFar && wakeAtBuoy > .001f);
    assert(s.reset(Profile::Medium, Scenario::Calm));
    for (int i = 0; i < 60; ++i)
        assert(s.tick());
    assert(s.frame(output.data(), count));
    for (auto c : output)
        assert(c.air == 0);
    assert(!s.patch().active());
    assert(s.reset(Profile::Low, Scenario::Coast, false));
    for (int tick = 0; tick < 280; ++tick)
        assert(s.tick());
    assert(!s.patch().active() && s.markerZ() == 0 && s.volume() > 0);
    assert(s.splash(1, 0) && s.tick() && s.patch().active());
    std::puts("PASS read-only field snapshot, foam confined to convergence and no driven marker in still water");
}
#else
int main()
{
    std::puts("FAIL no station frame");
    return 1;
}
#endif
