#pragma once
#include "AfterformModel.h"
namespace afterform
{
// External animation loads, supplied in world axes. An exact envelope integral means a
// short pulse does not disappear just because the engine sampled a longer game frame.
struct RegionLoad
{
    Vec kick, constant;
    static constexpr double tau = .032;
    void clear() { *this = RegionLoad{}; }
    void pressure(Vec a) { constant = std::isfinite(a.length()) ? a.clampLength(3600.) : Vec{}; }
    void impulse(Vec dv)
    {
        if (std::isfinite(dv.length()))
            kick = (kick + dv).clampLength(210.);
    }
    Vec consume(double dt)
    {
        if (dt <= 0. || !std::isfinite(dt))
            return {};
        const double a = std::exp(-dt / tau);
        const Vec result = (kick * ((1. - a) / dt) + constant).clampLength(3600.);
        kick = kick * a;
        if (kick.dot(kick) < 1.e-14)
            kick = {};
        return result;
    }
};
} // namespace afterform
