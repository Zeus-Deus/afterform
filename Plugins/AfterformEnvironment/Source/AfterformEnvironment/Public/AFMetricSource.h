#pragma once
#include "AFHydro.h"
#include <limits>

namespace af::hydro
{
// Map an existing Z-up world in metres into a nearby Afterform frame in centimetres.
// A provider returns a complete observation at (xM,yM,timeS). No retained references or time owner.
struct MetricOrigin
{
    double xM = 0, yM = 0, zM = 0;
};
struct MetricColumn
{
    double surfaceM = std::numeric_limits<double>::quiet_NaN();
    double bedM = std::numeric_limits<double>::quiet_NaN();
    Point velocityMS{};
    float aeration = 0;
};

// A zero stencil means one call and a horizontal local plane. A positive stencil reads four
// neighbours at the same time. Neither dry banks nor missing tiles are used as heights.
template <class Source>
inline Sample fromMetres(Source&& field, MetricOrigin origin, Point p, double seconds, double stencilM = 0)
{
    if (!p.finite() || !std::isfinite(seconds) || !std::isfinite(origin.zM)
        || !(stencilM == 0 || (stencilM >= .0001 && stencilM <= 10000)))
        return {};
    const double x = origin.xM + .01 * double(p.x), y = origin.yM + .01 * double(p.y);
    if (!std::isfinite(x) || !std::isfinite(y))
        return {};
    const MetricColumn c = field(x, y, seconds);
    if (!std::isfinite(c.surfaceM) || !std::isfinite(c.bedM))
        return {};
    if (c.surfaceM <= c.bedM)
        return Sample::dry();
    const double z = 100. * (c.surfaceM - origin.zM), depth = 100. * (c.surfaceM - c.bedM);
    const double immersion = z - p.z;
    if (!(std::abs(z) <= 1.e10 && std::abs(immersion) <= 1.e10 && depth > 0. && depth <= 1.e10
          && c.velocityMS.sq() <= 1.e10f && c.aeration >= 0 && c.aeration <= 1))
        return {};
    Point normal{0, 0, 1};
    if (stencilM > 0)
    {
        auto slope = [&](double dx, double dy)
        {
            const MetricColumn a = field(x - dx, y - dy, seconds), b = field(x + dx, y + dy, seconds);
            auto wet = [](MetricColumn m)
            { return std::isfinite(m.surfaceM) && std::isfinite(m.bedM) && m.surfaceM > m.bedM; };
            const bool before = wet(a), after = wet(b);
            const double lo = before ? a.surfaceM : c.surfaceM, hi = after ? b.surfaceM : c.surfaceM;
            return (hi - lo) / (stencilM * (before && after ? 2. : 1.));
        };
        const double sx = slope(stencilM, 0), sy = slope(0, stencilM);
        if (!(std::abs(sx) <= 1.e6 && std::abs(sy) <= 1.e6))
            return {};
        normal = {float(-sx), float(-sy), 1};
    }
    return Sample::column({p.x, p.y, float(z)}, normal, c.velocityMS * 100.f, float(immersion), float(depth),
                          c.aeration);
}
} // namespace af::hydro
