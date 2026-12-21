#pragma once
#include "AFShallows.h"

namespace af::hydro
{
// Passive visual signal. Semi-Lagrangian foam memory is NOT a source of fluid, pressure or forces.
// A snapshot must not be modified while reading. No storage is allocated after reset.
class SurfaceTraces
{
public:
    bool reset(const Shallows& patch) noexcept
    {
        if (!patch.cell(0, 0).valid)
            return false;
        auto grid = patch.config();
        std::unique_ptr<float[]> a(new (std::nothrow) float[grid.nx * grid.ny]{});
        std::unique_ptr<float[]> b(new (std::nothrow) float[grid.nx * grid.ny]{});
        if (!a || !b)
            return false;
        field.swap(a);
        work.swap(b);
        cfg = grid;
        maximum = 0;
        return true;
    }
    float at(int i, int j) const noexcept
    {
        return field && i >= 0 && j >= 0 && i < cfg.nx && j < cfg.ny ? field[j * cfg.nx + i] : 0;
    }
    float peak() const noexcept { return maximum; }
    // External splash or waterfall impact. A dry/solid receiving cell is cleared on the next step.
    bool emit(int i, int j, float amount) noexcept
    {
        if (!field || !(i >= 0 && j >= 0 && i < cfg.nx && j < cfg.ny && amount >= 0 && amount <= 1))
            return false;
        auto& f = field[j * cfg.nx + i];
        f = std::max(f, amount);
        maximum = std::max(maximum, f);
        return true;
    }
    bool step(const Shallows& patch, float dt, float decay = 1.6f, float onset = 1.0f) noexcept
    {
        const auto info = patch.config();
        if (!field || !patch.cell(0, 0).valid || info.nx != cfg.nx || info.ny != cfg.ny || info.cellM != cfg.cellM
            || !(dt > 0 && dt <= .125f && decay >= 0 && decay <= 100 && onset >= 0 && onset <= 1000))
            return false;
        const float fade = std::exp(-decay * dt);
        const double inv = 1. / cfg.cellM;
        maximum = 0;
        for (int j = 0; j < cfg.ny; ++j)
            for (int i = 0; i < cfg.nx; ++i)
            {
                float& output = work[j * cfg.nx + i];
                const auto c = patch.cell(i, j);
                if (!c.wet)
                {
                    output = 0;
                    continue;
                }
                const auto a = patch.cell(i - 1, j), b = patch.cell(i + 1, j), d = patch.cell(i, j - 1),
                           e = patch.cell(i, j + 1);
                const double du = (a.wet ? a.vxMS : c.vxMS) - (b.wet ? b.vxMS : c.vxMS);
                const double dv = (d.wet ? d.vyMS : c.vyMS) - (e.wet ? e.vyMS : c.vyMS);
                const float compression = float(.5 * inv * (du + dv));
                // Breaking proxy only where flow actually converges. Gate with depth-averaged speed
                // relative to the shallow-water speed; translating a flat sheet never whitens it.
                const float froude2 = float((c.vxMS * c.vxMS + c.vyMS * c.vyMS) / (info.gravityMS2 * c.depthM));
                const float rate = std::max(0.f, compression - onset) * std::min(1.f, .12f + froude2);
                // Trace at most one neighbour along each axis: no jumping a solid row on a hitch.
                const bool left = c.vxMS >= 0, down = c.vyMS >= 0;
                const float u = float(std::min(1., std::abs(c.vxMS) * dt * inv)),
                            v = float(std::min(1., std::abs(c.vyMS) * dt * inv));
                const int ii = left ? i - 1 : i + 1, jj = down ? j - 1 : j + 1;
                const bool wetX = left ? a.wet : b.wet, wetY = down ? d.wet : e.wet;
                const float x = wetX ? at(ii, j) : 0, y = wetY ? at(i, jj) : 0;
                const float diagonal = wetX && wetY && patch.cell(ii, jj).wet ? at(ii, jj) : 0;
                const float advected = (at(i, j) * (1 - u) + x * u) * (1 - v) + (y * (1 - u) + diagonal * u) * v;
                const float base = advected * fade;
                output = std::clamp(base + (1 - base) * rate * dt / (1 + rate * dt), 0.f, 1.f);
                maximum = std::max(maximum, output);
            }
        field.swap(work);
        return true;
    }

private:
    ShallowsConfig cfg{};
    std::unique_ptr<float[]> field, work;
    float maximum = 0;
};
} // namespace af::hydro
