#include <cassert>
#include <cmath>
#include <cstdio>
#if __has_include("../../Source/Afterform/ShoalSpray.h")
#include "../../Source/Afterform/ShoalSpray.h"
#include "../../Source/Afterform/ShoalSheet.h"
using namespace station;
int main()
{
    Shoal s;
    assert(s.reset(Profile::Medium, Scenario::Calm));
    Spindrift air;
    assert(!air.emit(s, -4.75f, 0., 1.8, 1) && !air.emit(s, 0., 0., NAN, 1));
    assert(!air.emit(s, .4f, .1f, 0, 1));
    assert(!air.count());
    for (auto budget : {0, 1, 2})
    {
        double volume = s.volume();
        assert(air.emit(s, .4f, .1f, 1.8f, budget));
        int born = air.count(), returns = 0;
        assert(born >= 18 && born <= air.capacity(budget));
        // The airborne beads should tear off the visible moving lip, not all appear
        // to be a separate fountain. Count the beads within 1.8 cm of a wet rim.
        int nearLip = 0, aboveLip = 0;
        float peak = 0;
        for (int tick = 0; tick < 68; tick++)
        {
            assert(s.tick());
            returns += air.advance(s);
            for (int i = 0; i < air.count(); ++i)
            {
                auto d = air[i];
                assert(d.position.finite() && d.position.z > .0f && d.diameterCm > 0);
                peak = std::max(peak, d.position.z);
                if (tick == 7)
                {
                    float best = 1.e6f;
                    for (int j = 0; j < 200; ++j)
                    {
                        auto wall = Crown::section(j, 200, 8.f / 60, .69f);
                        auto tip = wall.at(1.f);
                        if (tip.alpha < .24f)
                            continue;
                        const af::Point pos{40 + wall.dx * tip.r - wall.dy * tip.cross,
                                            10 + wall.dy * tip.r + wall.dx * tip.cross, wall.rise};
                        best = std::min(best, (pos - d.position).sq());
                    }
                    if (best < 1.8f * 1.8f)
                        ++nearLip;
                    if (d.position.z > 19)
                        ++aboveLip;
                }
            }
        }
        std::printf("%d of %d drops near the rim, %d above it\n", nearLip, born, aboveLip);
        std::fflush(stdout);
        assert(nearLip >= born / 7 && nearLip < born / 2 && aboveLip >= born / 10 && "detached fountain");
        assert(born == returns && peak > 15 && peak < 60 && !air.count());
        assert(std::abs(s.volume() - volume) < 1.e-6 && !s.patch().active());
        std::printf("%d drops returned to surface; max %.3f cm; no invented mass or extra impulses\n", returns,
                    peak);
        for (int n = 0; n < 200; ++n)
            air.emit(s, .7f, 0., .51f, budget);
        assert(air.count() == air.capacity(budget));
        air.clear();
        assert(air.count() == 0);
    }
    std::puts("PASS: gravity-driven impact spray, bounded slots, dry rejection, return and reset");
}
#else
int main()
{
    std::puts("FAIL no coastal impact spray");
    return 1;
}
#endif
