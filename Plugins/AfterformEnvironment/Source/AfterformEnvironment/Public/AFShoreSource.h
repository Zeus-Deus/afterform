#pragma once
#include "AFHydro.h"
#include "AFShallows.h"

namespace af::hydro
{
// View, not an integrator. Keep the patch alive and stationary for the lifetime of the binding.
// A query always reads the latest completed snapshot; synchronize reads with the owning clock.
class ShoreSource
{
public:
    bool bind(const Shallows& grid, Point cornerCm, Point along = {1, 0, 0}, Point upward = {0, 0, 1})
    {
        if (!grid.cell(0, 0).valid || !cornerCm.finite()
            || !(upward.sq() > 1.e-10f && upward.sq() < 1.e14f && along.sq() < 1.e14f))
            return false;
        const Point n = upward.unit({});
        const Point side = n.cross(along);
        if (!(side.sq() > 1.e-10f * std::max(1.f, along.sq())))
            return false;
        up = n;
        y = side.unit({});
        x = y.cross(up);
        origin = cornerCm;
        patch = &grid;
        return true;
    }
    bool bind(Shallows&&, Point, Point = {1, 0, 0}, Point = {0, 0, 1}) = delete;
    Sample operator()(Point p, double seconds) const
    {
        if (!patch || !p.finite() || !std::isfinite(seconds))
            return {};
        const Point d = p - origin;
        const auto cfg = patch->config();
        const double h = cfg.cellM;
        // Match a face only at its exact float cm representation. Use the grid's own
        // metre product there (e.g. 3 * .1 != 30 * .01), never snap adjacent floats.
        const auto metres = [h](float cm, int count)
        {
            const double m = .01 * cm;
            const double index = std::round(m / h);
            if (index >= 0 && index <= count && cm == float(100 * (index * h)))
                return index * h;
            return m;
        };
        const auto [i, j] = patch->cellIndex(metres(d.dot(x), cfg.nx), metres(d.dot(y), cfg.ny));
        return atCell(i, j, p);
    }
    // For callers that already resolved the cell in their original coordinate system.
    // Keep the actual query position for immersion and surface effects.
    Sample atCell(int i, int j, Point p) const
    {
        if (!patch || !p.finite())
            return {};
        const auto centre = patch->cell(i, j);
        if (!centre.valid)
            return {};
        if (!centre.wet)
            return Sample::dry();
        const double h = patch->config().cellM;
        const auto slope = [&](int di, int dj)
        {
            const auto back = patch->cell(i - di, j - dj), front = patch->cell(i + di, j + dj);
            if (!(back.wet || front.wet))
                return 0.f;
            const double lo = back.wet ? back.heightM : centre.heightM;
            const double hi = front.wet ? front.heightM : centre.heightM;
            return float((hi - lo) / ((back.wet && front.wet) ? 2 * h : h));
        };
        const Point n = up - x * slope(1, 0) - y * slope(0, 1);
        const float immersion = float(100 * centre.heightM) - (p - origin).dot(up);
        const Point flow = x * float(100 * centre.vxMS) + y * float(100 * centre.vyMS);
        return Sample::column(p + up * immersion, n, flow, immersion, float(100 * centre.depthM));
    }

private:
    const Shallows* patch = nullptr;
    Point origin{}, x{}, y{}, up{};
};
} // namespace af::hydro
