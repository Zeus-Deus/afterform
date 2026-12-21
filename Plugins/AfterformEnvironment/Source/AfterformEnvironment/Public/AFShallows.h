#pragma once
#include <algorithm>
#include <bit>
#include <cmath>
#include <cstdint>
#include <memory>
#include <new>
#include <utility>

namespace af::hydro
{
struct ShallowsConfig
{
    int nx = 0, ny = 0;
    double cellM = .25;
    double gravityMS2 = 9.81;
    int maxSubsteps = 16;
    double bedDrag = 0; // Dimensionless quadratic bottom drag coefficient.
};

// Prescribed external states, held constant over one advance. Velocities are
// signed in the grid axes (positive x enters at xMin, leaves at xMax).
struct ShallowsDrive
{
    struct Edge
    {
        bool open = false;
        double heightM = 0, vxMS = 0, vyMS = 0;
    };
    Edge xMin{}, xMax{};
};

struct ShallowsStep
{
    bool valid = false, complete = false;
    int substeps = 0;
    double advancedS = 0, boundaryM3 = 0;
};

struct ShallowsSample
{
    bool valid = false, wet = false, solid = false;
    double heightM = 0, depthM = 0, vxMS = 0, vyMS = 0, bedM = 0;
    double recentWet01 = 0; // Eulerian exposure marker, not water volume.
};

// Square finite volumes in local metres. The origin is the low corner of cell (0,0).
class Shallows
{
public:
    // A residual film is still counted in volume. It carries no momentum.
    static constexpr double wetThresholdM = .001;
    ShallowsConfig config() const noexcept { return cfg; }
    // Bytes in the two owned arenas; no allocator overhead, neighbouring tracers or GPU storage.
    std::size_t capacityBytes() const noexcept
    {
        return grid ? std::size_t(cfg.nx) * cfg.ny * (sizeof(Cell) + sizeof(Conserved)) : 0;
    }

    bool reset(ShallowsConfig settings) noexcept
    {
        if (settings.nx < 1 || settings.nx > 512 || settings.ny < 1 || settings.ny > 512
            || !inRange(settings.cellM, .01, 1000) || !inRange(settings.gravityMS2, .01, 100)
            || settings.maxSubsteps < 1 || settings.maxSubsteps > 64 || !inRange(settings.bedDrag, 0, 1))
            return false;
        std::unique_ptr<Cell[]> cells(new (std::nothrow) Cell[settings.nx * settings.ny]);
        std::unique_ptr<Conserved[]> work(new (std::nothrow) Conserved[settings.nx * settings.ny]);
        if (!cells || !work)
            return false;
        next.swap(work);
        grid.swap(cells);
        cfg = settings;
        return true;
    }

    // Set *surface elevation*, not depth. Bed above the surface yields a dry cell.
    bool setCell(int i, int j, double bedM, double heightM, double vxMS = 0, double vyMS = 0,
                 bool solid = false) noexcept
    {
        if (!inside(i, j) || !inRange(bedM, -10000, 10000) || !inRange(heightM, -10000, 10000)
            || !inRange(vxMS, -100, 100) || !inRange(vyMS, -100, 100))
            return false;
        const double h = !solid && heightM > bedM ? heightM - bedM : 0;
        const bool wet = h >= wetThresholdM;
        grid[j * cfg.nx + i] = {bedM, h, wet ? vxMS : 0, wet ? vyMS : 0, solid, wet ? 1. : 0.};
        return true;
    }

    ShallowsSample cell(int i, int j) const noexcept
    {
        if (!inside(i, j))
            return {};
        const Cell& c = grid[j * cfg.nx + i];
        return {true, c.h >= wetThresholdM, c.solid, c.bed + c.h, c.h, c.u, c.v, c.bed, c.recentWet};
    }

    // Resolve once for cell-centred stencils. Outside the grid, both indices are invalid.
    std::pair<int, int> cellIndex(double xMetres, double yMetres) const noexcept
    {
        if (!grid || !inRange(xMetres, 0, cfg.nx * cfg.cellM) || !inRange(yMetres, 0, cfg.ny * cfg.cellM)
            || xMetres == cfg.nx * cfg.cellM || yMetres == cfg.ny * cfg.cellM)
            return {-1, -1};
        // Compare with the actual face locations; division alone can round to
        // the adjacent cell, even just inside the upper domain bound.
        const auto indexOf = [this](double p)
        {
            const int i = int(p / cfg.cellM);
            if (p < i * cfg.cellM)
                return i - 1;
            return p >= (i + 1) * cfg.cellM ? i + 1 : i;
        };
        return {indexOf(xMetres), indexOf(yMetres)};
    }

    // Piecewise constant: do not interpolate through walls or across the shoreline.
    ShallowsSample sample(double xMetres, double yMetres) const noexcept
    {
        const auto [i, j] = cellIndex(xMetres, yMetres);
        return cell(i, j);
    }

    // The caller owns the clock. A short step consumes only advancedS; no hidden backlog.
    [[nodiscard]] ShallowsStep advance(double dtS, const ShallowsDrive& drive = {}) noexcept
    {
        if (!grid || !inRange(dtS, 0, 1) || !validEdge(drive.xMin) || !validEdge(drive.xMax))
            return {};
        ShallowsStep step{true, false, 0, 0};
        while (step.advancedS < dtS && step.substeps < cfg.maxSubsteps)
        {
            const double remainingS = dtS - step.advancedS;
            const double usedS = substep(remainingS, drive, step.boundaryM3);
            step.advancedS = usedS == remainingS ? dtS : step.advancedS + usedS;
            ++step.substeps;
        }
        step.complete = step.advancedS == dtS;
        return step;
    }

    double volumeM3() const noexcept
    {
        double sum = 0;
        if (grid)
            for (int k = 0; k < cfg.nx * cfg.ny; ++k)
                sum += grid[k].h;
        return sum * cfg.cellM * cfg.cellM;
    }

private:
    struct Cell
    {
        double bed = 0, h = 0, u = 0, v = 0;
        bool solid = false;
        double recentWet = 0;
    };
    struct Conserved
    {
        double h, qx, qy;
    };
    std::unique_ptr<Conserved[]> next;
    ShallowsConfig cfg{};
    std::unique_ptr<Cell[]> grid;

    static bool inRange(double value, double lower, double upper) noexcept
    {
        // Inspect the IEEE-754 exponent. A volatile integer prevents optimizers
        // from folding this test away when compiling with finite-math assumptions.
        const volatile auto bits = std::bit_cast<std::uint64_t>(value);
        return ((bits >> 52) & 0x7ffu) != 0x7ffu && value >= lower && value <= upper;
    }

    bool inside(int i, int j) const noexcept { return grid && i >= 0 && i < cfg.nx && j >= 0 && j < cfg.ny; }

    // HLL against a ghost with reversed normal velocity. Zero mass and shear flux.
    void wall(const Cell& c, Conserved& q, bool alongX, double outward, double ratio) const noexcept
    {
        const double un = outward * (alongX ? c.u : c.v);
        if (un == 0)
            return;
        const double speed = std::abs(un) + std::sqrt(cfg.gravityMS2 * c.h);
        (alongX ? q.qx : q.qy) -= outward * ratio * c.h * un * (un + speed);
    }

    // One oriented face, positive normal from a toward b. Both axes use the old state.
    void face(const Cell& a, const Cell& b, Conserved& l, Conserved& r, bool alongX, double ratio) const noexcept
    {
        if (a.solid || b.solid)
        {
            if (!a.solid)
                wall(a, l, alongX, 1, ratio);
            if (!b.solid)
                wall(b, r, alongX, -1, ratio);
            return;
        }
        // Hydrostatic reconstruction over the higher bed: 0 <= h* <= h.
        const double dz = b.bed - a.bed;
        const double ha = (std::max)(0., a.h - (std::max)(0., dz));
        const double hb = (std::max)(0., b.h - (std::max)(0., -dz));
        if (ha == 0 && hb == 0)
        {
            // No overtopping: reflect off the exposed bed step.
            if (a.h > 0)
                wall(a, l, alongX, 1, ratio);
            if (b.h > 0)
                wall(b, r, alongX, -1, ratio);
            return;
        }
        const double ua = ha > 0 ? (alongX ? a.u : a.v) : 0;
        const double ub = hb > 0 ? (alongX ? b.u : b.v) : 0;
        const double ca = std::sqrt(cfg.gravityMS2 * ha), cb = std::sqrt(cfg.gravityMS2 * hb);
        const double plus = (std::max)({0., ua + ca, ub + cb});
        const double minus = (std::max)({0., ca - ua, cb - ub});
        const double span = plus + minus;
        if (span == 0) // Both gravity speeds can underflow on a subnormal residual film.
            return;
        const double wa = plus / span, wb = minus / span;
        const double fa = wa * ha * (ua + minus), fb = wb * hb * (ub - plus);
        const double mass = ratio * (fa + fb), normal = fa * ua + fb * ub;
        const Cell& upstream = mass >= 0 ? a : b;
        const double cross = mass * (alongX ? upstream.v : upstream.u);
        // Subtract each side's reconstructed pressure from the common HLL flux.
        // This folds in the bed source; the omitted cell-centred pressures cancel
        // between opposite faces. Constant surface at rest gives dp = 0.
        const double dp = .5 * cfg.gravityMS2 * (hb - ha) * (hb + ha);
        l.h -= mass;
        r.h += mass;
        (alongX ? l.qx : l.qy) -= ratio * (normal + wb * dp);
        (alongX ? r.qx : r.qy) += ratio * (normal - wa * dp);
        (alongX ? l.qy : l.qx) -= cross;
        (alongX ? r.qy : r.qx) += cross;
    }

    static bool validEdge(ShallowsDrive::Edge edge) noexcept
    {
        return inRange(edge.heightM, -10000, 10000) && inRange(edge.vxMS, -100, 100)
               && inRange(edge.vyMS, -100, 100);
    }

    Cell reservoir(int k, ShallowsDrive::Edge edge) const noexcept
    {
        const double bed = grid[k].bed, h = (std::max)(0., edge.heightM - bed);
        return {bed, h, h >= wetThresholdM ? edge.vxMS : 0, h >= wetThresholdM ? edge.vyMS : 0, false};
    }

    double boundary(int k, bool low, ShallowsDrive::Edge edge, double ratio) noexcept
    {
        if (grid[k].solid)
            return 0;
        if (!edge.open)
        {
            wall(grid[k], next[k], true, low ? -1 : 1, ratio);
            return 0;
        }
        Conserved outside{};
        const Cell ghost = reservoir(k, edge);
        if (low)
            face(ghost, grid[k], outside, next[k], true, ratio);
        else
            face(grid[k], ghost, next[k], outside, true, ratio);
        return -outside.h * cfg.cellM * cfg.cellM;
    }

    double substep(double remainingS, const ShallowsDrive& drive, double& boundaryM3) noexcept
    {
        double sx = 0, sy = 0;
        const auto includeSpeed = [&](const Cell& c)
        {
            const double speed = std::sqrt(cfg.gravityMS2 * c.h);
            sx = (std::max)(sx, std::abs(c.u) + speed);
            sy = (std::max)(sy, std::abs(c.v) + speed);
        };
        for (int k = 0; k < cfg.nx * cfg.ny; ++k)
        {
            const Cell& c = grid[k];
            includeSpeed(c);
            next[k] = {c.h, c.h * c.u, c.h * c.v};
        }
        for (int j = 0; j < cfg.ny; ++j)
        {
            const int lo = j * cfg.nx, hi = lo + cfg.nx - 1;
            if (drive.xMin.open && !grid[lo].solid)
                includeSpeed(reservoir(lo, drive.xMin));
            if (drive.xMax.open && !grid[hi].solid)
                includeSpeed(reservoir(hi, drive.xMax));
        }
        // Each face can remove at most h * directional max speed per unit time
        // and length. With two faces per axis this leaves at least 10% of h.
        const double dtS = (sx + sy) * remainingS > .45 * cfg.cellM ? .45 * cfg.cellM / (sx + sy) : remainingS;
        const double ratio = dtS / cfg.cellM;
        for (int j = 0; j < cfg.ny; ++j)
            for (int i = 0; i < cfg.nx; ++i)
            {
                const int k = j * cfg.nx + i;
                if (i == 0)
                    boundaryM3 += boundary(k, true, drive.xMin, ratio);
                if (j == 0)
                    wall(grid[k], next[k], false, -1, ratio);
                if (i + 1 < cfg.nx)
                    face(grid[k], grid[k + 1], next[k], next[k + 1], true, ratio);
                else
                    boundaryM3 += boundary(k, false, drive.xMax, ratio);
                if (j + 1 < cfg.ny)
                    face(grid[k], grid[k + cfg.nx], next[k], next[k + cfg.nx], false, ratio);
                else
                    wall(grid[k], next[k], false, 1, ratio);
            }
        const double fade = std::exp2(-.5 * dtS); // Two simulation seconds per half-life.
        for (int k = 0; k < cfg.nx * cfg.ny; ++k)
        {
            Cell& c = grid[k];
            const Conserved& q = next[k];
            c.h = q.h;
            if (q.h < wetThresholdM)
            {
                c.u = c.v = 0;
                c.recentWet *= fade;
                continue;
            }
            c.u = q.qx / q.h;
            c.v = q.qy / q.h;
            c.recentWet = 1;
            if (cfg.bedDrag > 0)
            {
                // Exact quadratic drag subflow with depth frozen after transport.
                const double speed = std::sqrt(c.u * c.u + c.v * c.v);
                const double damping = 1 / (1 + dtS * cfg.bedDrag * speed / q.h);
                c.u *= damping;
                c.v *= damping;
            }
        }
        return dtS;
    }
};
} // namespace af::hydro