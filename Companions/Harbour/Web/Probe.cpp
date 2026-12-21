// Game-side single-rack example. One instance per experiment, one owner of the 60 Hz clock.
#include "DockExposure.h"
#include "MillChannel.h"
#include "AFHydroForces.h"

#define EXPOSE(Name) extern "C" __attribute__((export_name(#Name)))

namespace
{
constexpr mill::WorldPoint Upstream{1.e9, -2.e9, 5.e8};
constexpr mill::WorldPoint Downstream{Upstream.x, Upstream.y + 1000., Upstream.z - 10.};
constexpr float Dt = 1.f / 60.f;
dock::Exposure rack;
mill::Channel river;
} // namespace

EXPOSE(survey) int survey(double dischargeM3S)
{
    return std::abs(dischargeM3S) <= 2.4
           && river.configure(Upstream, Downstream, 200, 100, 60, 40, float(dischargeM3S));
}

EXPOSE(restart) void restart()
{
    rack = {};
    survey(1.2);
}

EXPOSE(ticks) int ticks()
{
    return int(rack.lastId() + 1);
}

// Probe a stationary 10 cm radius sphere at the midway section; height is relative to free surface.
// Output lives until the next call. The game copies it before ticking.
EXPOSE(testPoint) const float* testPoint(double acrossCm, double heightCm)
{
    if (!(std::abs(acrossCm) <= 200 && std::abs(heightCm) <= 100))
        return nullptr;
    const mill::WorldPoint p{Upstream.x + acrossCm, Upstream.y + 500., Upstream.z - 5. + heightCm};
    const auto sample = river.read(p, double(ticks()) / 60.);
    if (!sample.known())
        return nullptr;
    const auto f = af::hydro::sphereLoad(sample, {}, 10.f, {}, {});
    static float out[10];
    out[0] = sample.hasSurface() ? 2 : 1;
    out[1] = sample.velocity.y;
    out[2] = sample.depthCm;
    out[3] = f.immersed;
    out[4] = f.forceN.y;
    out[5] = f.forceN.z;
    out[6] = rack.cotton();
    out[7] = rack.shell();
    out[8] = rack.cottonLoad();
    out[9] = rack.shellLoad();
    return out;
}

EXPOSE(advanceProbe) int advanceProbe(double acrossCm, double heightCm, double airCmS)
{
    if (!(airCmS >= 0 && airCmS <= 1000) || ticks() >= 2147483647)
        return 0;
    const float* input = testPoint(acrossCm, heightCm);
    if (!input || !rack.queue(ticks(), input[3], float(airCmS)))
        return 0;
    rack.commit(Dt);
    return 1;
}
