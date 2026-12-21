#pragma once
#include "Shoal.h"

namespace station
{
// Only the scenic UE example opts into this bathymetry. The browser intentionally keeps open sand.
// A centimetre grid belongs to the project, not the general solver or the plugin installer.
inline BedCell survey(double x, double y, double beachM)
{
    static constexpr unsigned char heights[72 * 144] = {
#include "ShoalLevels.inl"
    };
    if (!(x >= -4.8 && x < 14.4 && y >= -4.8 && y < 4.8))
        return {beachM, false};
    const double u = std::clamp((x + 4.8) * 7.5 - .5, 0., 143.);
    const double v = std::clamp((y + 4.8) * 7.5 - .5, 0., 71.);
    const int i = std::min(int(u), 142), j = std::min(int(v), 70);
    auto line = [&](int row)
    {
        int k = row * 144 + i;
        return heights[k] + (heights[k + 1] - heights[k]) * (u - i);
    };
    const double elevation = .01 * (line(j) + (line(j + 1) - line(j)) * (v - j)) - 1.;
    if (elevation > .14)
        return {elevation, true}; // keep the top of the rock for view-ray occlusion
    // Leave the water surface below the actual visible stone. Negative one is the empty-survey code.
    return {elevation <= -.99 ? beachM : std::max(beachM, std::min(.0, elevation - .035)), false};
}
} // namespace station
