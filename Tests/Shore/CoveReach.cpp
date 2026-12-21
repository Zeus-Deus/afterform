// Same station, different project-owned bed. Survey geometry must affect flow, not only the picture.
#include <cassert>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include "../../Source/Afterform/Shoal.h"
#if __has_include("../../Source/Afterform/ShoalBed.h")
#include "../../Source/Afterform/ShoalBed.h"
using namespace station;
int main()
{
    for (auto q : {Profile::Low, Profile::Medium, Profile::High})
    {
        Shoal coast, open;
        assert(coast.reset(q, Scenario::Calm, true, survey));
        int walls = 0, border = 0, wet = 0;
        double still = 0;
        for (int tick = 0; tick < 120; ++tick)
            assert(coast.tick());
        for (int j = 0; j < coast.ny(); ++j)
            for (int i = 0; i < coast.nx(); ++i)
            {
                auto s = coast.cell(i, j);
                if (s.solid)
                {
                    ++walls;
                    assert(!s.wet && s.depthM == 0);
                    assert(!coast.splash(-4.8f + (i + .5f) * 19.2f / coast.nx(),
                                         -4.8f + (j + .5f) * 9.6f / coast.ny()));
                    if (i == coast.nx() - 1)
                        ++border;
                }
                if (s.wet)
                {
                    ++wet;
                    still = std::max(still, std::abs(s.heightM));
                }
            }
        assert(coast.cell(0, 0).valid && walls > 20 && wet > walls && border == 0 && still < 1.e-6);
        assert(coast.reset(q, Scenario::Coast, true, survey) && open.reset(q, Scenario::Coast, true));
        double volume = coast.volume(), deflection = 0, trace = 0, change = 0;
        int samples = 0;
        for (int tick = 0; tick < 540; ++tick)
        {
            assert(coast.tick() && open.tick());
            if (tick > 20 && !(tick % 4))
            {
                for (int j = 1; j < coast.ny() - 1; ++j)
                    for (int i = 1; i < coast.nx() - 1; ++i)
                    {
                        const auto c = coast.cell(i, j);
                        if (!c.wet)
                            continue;
                        if (coast.cell(i - 1, j).solid || coast.cell(i + 1, j).solid || coast.cell(i, j + 1).solid
                            || coast.cell(i, j - 1).solid)
                        {
                            ++samples;
                            deflection = std::max(deflection, std::abs(c.vyMS - open.cell(i, j).vyMS));
                            trace = std::max(trace, double(coast.air(i, j)));
                        }
                    }
                change = std::max(change, std::abs(double(coast.markerZ() - open.markerZ())));
            }
            assert(std::abs(coast.volume() - volume - coast.boundary()) < .00001);
        }
        std::printf(
            "%d: %d walls, %d wet neighbours, flow change %.4f m/s, contact trace %.4f, float delta %.4f cm\n",
            coast.nx(), walls, samples, deflection, trace, 100 * change);
        assert(samples > 100 && deflection > .12 && trace > .022 && change > .0001 && change < .45);
        assert(coast.reset(q, Scenario::Coast));
        for (int j = 0; j < coast.ny(); ++j)
            for (int i = 0; i < coast.nx(); ++i)
                assert(!coast.cell(i, j).solid);
    }
    std::puts("PASS: a new game-owned bed changes flow, not mass; clean reset restores open shore");
}
#else
int main()
{
    std::puts("FAIL no surveyed coast source");
    return 1;
}
#endif
