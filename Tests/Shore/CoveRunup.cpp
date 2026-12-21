// Optional material response: track only the local wettable faces of the game's survey.
#include "../../Source/Afterform/ShoalBed.h"
#include <cassert>
#include <cmath>
#include <cstdio>
#if __has_include("../../Source/Afterform/ShoalRunup.h")
#include "../../Source/Afterform/ShoalRunup.h"
using namespace station;
int main()
{
    // A passing crest must leave darkened rock. Still water must not paint an artificial strip.
    TideLine stain;
    assert(stain.cover == 0.f && stain.exposed == 0.f);
    stain.observe(true, -.14f);
    assert(stain.cover == 1.f && stain.highM == -.14f && stain.exposed == 0.f);
    stain.observe(true, .18f);
    for (int i = 0; i < 30; ++i)
        stain.observe(true, -.02f);
    assert(stain.highM > .10f && stain.highM < .18f && stain.cover == 1.f && stain.exposed == 1.f);
    const float top = stain.highM;
    for (int i = 0; i < 60; ++i)
        stain.observe(false, 1.7f); // A dry bed does not wet the wall at its elevation.
    assert(stain.highM < top && stain.cover > 0 && stain.cover < 1.f);
    for (int i = 0; i < 300; ++i)
        stain.observe(false, 1.7f);
    assert(stain.cover == 0.f && stain.exposed == 0.f);
    stain.observe(true, -.24f);
    assert(stain.highM == -.24f && stain.exposed == 0.f);
    for (auto quality : {Profile::Low, Profile::Medium, Profile::High})
    {
        Shoal coast, reference;
        Runup marks;
        assert(coast.reset(quality, Scenario::Coast, true, survey));
        assert(reference.reset(quality, Scenario::Coast, true, survey));
        assert(marks.reset(coast));
        const int n = marks.count();
        // B/A occupies the spare lanes beside the wake in the same texture. In particular,
        // the low preset has a narrower wake than shore, so the two must not share a stride.
        assert(coast.ny() <= int(coast.patch().side()));
        assert(n > 20 && n * 4 < coast.nx() * coast.ny());
        int falling = 0;
        float gap = 0;
        for (int tick = 0; tick < 360; ++tick)
        {
            assert(coast.tick() && reference.tick());
            marks.step(coast);
            assert(coast.markerZ() == reference.markerZ() && coast.volume() == reference.volume()
                   && coast.patch().peakCm() == reference.patch().peakCm());
            for (int k = 0; k < n; ++k)
            {
                auto& edge = marks[k];
                auto cell = coast.cell(edge.i, edge.j);
                assert(cell.valid && !cell.solid);
                const auto& line = edge.line;
                if (cell.wet)
                {
                    assert(line.cover == 1 && line.highM >= float(cell.heightM));
                    const float delta = line.highM - float(cell.heightM);
                    if (delta > .045f)
                        ++falling;
                    gap = std::max(gap, delta);
                }
            }
        }
        assert(falling > n && gap > .07f && gap < 1.0f);
        assert(coast.reset(quality, Scenario::Calm, false, survey));
        assert(marks.reset(coast));
        for (int k = 0; k < n; ++k)
        {
            auto& e = marks[k];
            auto cell = coast.cell(e.i, e.j);
            assert(e.line.exposed == 0.f && (!cell.wet || std::abs(e.line.highM) < 1.e-6f));
        }
        assert(coast.reset(quality, Scenario::Coast, false));
        assert(marks.reset(coast) && marks.count() == 0);
        std::printf("%d columns: %d edge probes, largest exposed height %.1f cm, %d receding samples\n", coast.nx(),
                    n, gap * 100, falling);
    }
    std::puts("PASS: wet history on exposed faces, drainage and reset, unchanged body, wake and mass");
}
#else
int main()
{
    std::puts("FAIL: exposed rocks have no high-water memory");
    return 1;
}
#endif
