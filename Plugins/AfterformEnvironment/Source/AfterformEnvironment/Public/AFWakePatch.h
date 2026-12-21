#pragma once
#include "AFWakeTypes.h"
#include <memory>
#include <new>

namespace af::hydro
{
// A world-locked perturbation about a caller's base surface. All input is in local cm, cm/s.
// This optional CPU backend never ticks itself. Allocate at configuration, never within a step.
class WakePatch
{
public:
    bool configure(Point originCm, const Fluid& fluid, PatchSettings config = {})
    {
        if (!fluid.valid()
            || !(originCm.sq() <= 1.e16f && fluid.gravityCmS2.sq() >= 1.e-6f && config.side >= 17
                 && config.side <= 257 && (config.side & 1) && config.widthCm >= 16 && config.widthCm <= 1.e6f
                 && config.columnCm >= .1f && config.columnCm <= 1.e5f && config.dampingPerS >= .01f
                 && config.dampingPerS <= 100 && config.foamDecayPerS >= .01f && config.foamDecayPerS <= 100
                 && config.limitCm >= .01f && config.limitCm <= 1.e4f))
            return false;
        const float spacing = config.widthCm / (config.side - 1);
        const float c = std::sqrt(fluid.gravityCmS2.norm() * config.columnCm);
        const float nu = fluid.kinematicViscosityM2S * 1.e4f;
        // The worst 2D Laplacian mode requires (c*dt/dx)^2 + 2*nu*dt/dx^2 < 1/2.
        // Independent limits of .55 and .0875 leave room even when both terms peak.
        const float hz = std::max(c / (.55f * spacing), nu / (.0875f * spacing * spacing));
        if (!(hz <= 1920.f))
            return false;
        const unsigned count = config.side * config.side;
        std::unique_ptr<WakeCell[]> a(new (std::nothrow) WakeCell[count]{});
        std::unique_ptr<WakeCell[]> b(new (std::nothrow) WakeCell[count]{});
        if (!a || !b)
            return false;
        cells.swap(a);
        scratch.swap(b);
        options = config;
        stepHz = hz;
        dx = spacing;
        invDx = 1.f / dx;
        speed2 = c * c * invDx * invDx;
        diffusion = nu * invDx * invDx;
        z = fluid.up();
        const Point horizontal = std::abs(z.x) < .9f ? Point{1, 0, 0} : Point{0, 1, 0};
        y = z.cross(horizontal).unit({});
        x = y.cross(z);
        origin = originCm;
        live = false;
        reset();
        return true;
    }
    void reset()
    {
        clear();
        steps = 0;
        originX = originY = 0;
    }
    bool active() const { return cells && live; }
    unsigned side() const { return !cells ? 0 : options.side; }
    float spacingCm() const { return dx; }
    Point centre() const { return origin + x * (dx * originX) + y * (dx * originY); }
    Point axisX() const { return x; }
    Point axisY() const { return y; }
    float peakCm() const { return peakHeight; }
    float peakFoam() const { return peakAir; }
    std::uint64_t workSteps() const { return steps; }
    std::size_t capacityBytes() const { return 2 * side() * side() * sizeof(WakeCell); }
    // Row-major in axisX/axisY. Borrowed until the next mutation; copy before asynchronous rendering.
    const WakeCell* data() const { return cells.get(); }

    bool follow(Point p)
    {
        if (!cells || !p.finite())
            return false;
        const float u = (p - origin).dot(x) * invDx, v = (p - origin).dot(y) * invDx;
        if (!(std::abs(u) <= 1.e7f && std::abs(v) <= 1.e7f))
            return false;
        const int nextX = int(std::round(u)), nextY = int(std::round(v));
        const int di = nextX - originX, dj = nextY - originY, n = int(side());
        if (!di && !dj)
            return true;
        originX = nextX;
        originY = nextY;
        if (!live)
            return true;
        if (std::abs(di) >= n - 2 || std::abs(dj) >= n - 2)
        {
            clear();
            return true;
        }
        // Copy only the overlap of the two INTERIORS. Never freeze a moved inner cell on the rim.
        const int lo = 1 + std::max(0, -di), count = n - 2 - std::abs(di);
        std::fill_n(scratch.get(), side() * side(), WakeCell{});
        for (int j = 1 + std::max(0, -dj); j < n - 1 - std::max(0, dj); ++j)
            std::copy_n(&cells[(j + dj) * n + lo + di], count, &scratch[j * n + lo]);
        cells.swap(scratch);
        measure();
        return true;
    }

    WakeCell read(Point p) const
    {
        if (!live)
            return {};
        const Point d = p - centre();
        const float half = float(side() / 2);
        return lookup(half + d.dot(x) * invDx, half + d.dot(y) * invDx);
    }
    bool impact(Point p, float strength, float radiusCm = 12)
    {
        if (!std::isfinite(strength) || strength == 0 || !(radiusCm > 0 && radiusCm <= 1.e5f))
            return false;
        return stamp(p, radiusCm, radiusCm,
                     [&](WakeCell& cell, float u, float v)
                     {
                         const float a = 2.f * (u * u + v * v);
                         const float w = std::exp(-a);
                         cell.rateCmS = std::clamp(
                             cell.rateCmS + std::clamp(strength, -2.f, 2.f) * 90.f * (1 - a) * w, -320.f, 320.f);
                         cell.foam = std::max(cell.foam, sat(std::abs(strength) * w));
                     });
    }
    bool disturb(const Contact& hit, float dt)
    {
        if (!hit.active() || !(dt > 0 && dt <= .125f))
            return false;
        const float speed = hit.relativeCmS.norm();
        const Point heading = hit.relativeCmS / speed;
        const float power = hit.coupling * sat(speed / 95.f);
        const float a = heading.dot(x), b = heading.dot(y), c = heading.dot(z);
        return stamp(hit.point, hit.radiusXCm, hit.radiusYCm,
                     [&](WakeCell& cell, float u, float v)
                     {
                         const float r2 = u * u + v * v;
                         const float pressure = (u * a + v * b + c * (1 - r2)) * std::exp(-r2);
                         const float rim = std::max(0.f, 1.f - std::abs(r2 - 1.f) * .8f);
                         cell.rateCmS = std::clamp(cell.rateCmS + dt * power * 920.f * pressure, -320.f, 320.f);
                         cell.foam = std::max(cell.foam, power * rim * rim);
                     });
    }

    // Uniform current transports existing waves independently of the source. Solver time is bounded:
    // reject rather than partially simulate an unsupported step; query canAdvance before queuing input.
    bool canAdvance(float dt, Point currentCmS = {}) const
    {
        return cells && dt > 0 && dt <= .125f && currentCmS.sq() <= 1.e14f && dt * stepHz <= 32.f;
    }
    bool advance(float dt, Point currentCmS = {})
    {
        if (!canAdvance(dt, currentCmS))
            return false;
        if (!live)
            return true;
        const int count = std::max(1, int(std::ceil(dt * stepHz)));
        const float h = dt / count;
        for (int pass = 0; pass < count; ++pass)
            step(h);
        // Split translation from propagation. A constant current is an exact translation before
        // grid interpolation. One resampling per owner step avoids repeated substep diffusion.
        const float u = currentCmS.dot(x) * dt * invDx, v = currentCmS.dot(y) * dt * invDx;
        if (u != 0 || v != 0)
        {
            const int n = int(side());
            for (int j = 1; j < n - 1; ++j)
                for (int i = 1; i < n - 1; ++i)
                    scratch[j * n + i] = lookup(i - u, j - v);
            cells.swap(scratch);
        }
        measure();
        return true;
    }

private:
    void clear()
    {
        if (live && cells)
            std::fill_n(cells.get(), side() * side(), WakeCell{});
        live = false;
        peakHeight = peakAir = 0;
    }
    void measure()
    {
        float motion = 0;
        peakHeight = peakAir = 0;
        for (unsigned i = 0; i < side() * side(); ++i)
        {
            const auto& c = cells[i];
            peakHeight = std::max(peakHeight, std::abs(c.heightCm));
            peakAir = std::max(peakAir, c.foam);
            motion = std::max(motion, std::abs(c.rateCmS));
        }
        if (peakHeight < .001f && motion < .015f && peakAir < .001f)
            clear();
    }
    static WakeCell blend(WakeCell a, WakeCell b, float t)
    {
        return {a.heightCm + t * (b.heightCm - a.heightCm), a.rateCmS + t * (b.rateCmS - a.rateCmS),
                a.foam + t * (b.foam - a.foam)};
    }
    WakeCell lookup(float u, float v) const
    {
        const int n = int(side());
        if (!(u >= 0 && u < n - 1 && v >= 0 && v < n - 1))
            return {};
        const int left = int(u), top = int(v), k = top * n + left;
        return blend(blend(cells[k], cells[k + 1], u - left), blend(cells[k + n], cells[k + n + 1], u - left),
                     v - top);
    }
    template <class Fn> bool stamp(Point p, float rx, float ry, Fn apply)
    {
        if (!cells || !p.finite())
            return false;
        const Point d = p - centre();
        const int n = int(side());
        const float u = float(n / 2) + d.dot(x) * invDx, v = float(n / 2) + d.dot(y) * invDx;
        if (!(u > 0 && u < n - 1 && v > 0 && v < n - 1))
            return false;
        const float ax = std::max(1.2f, rx * invDx), ay = std::max(1.2f, ry * invDx);
        const int x0 = std::max(1, int(u - 2.8f * ax)), x1 = std::min(n - 2, int(u + 2.8f * ax));
        const int y0 = std::max(1, int(v - 2.8f * ay)), y1 = std::min(n - 2, int(v + 2.8f * ay));
        // Stamps can only add foam, so only the touched cells can raise the peak.
        float peak = peakAir;
        for (int j = y0; j <= y1; ++j)
            for (int i = x0; i <= x1; ++i)
            {
                auto& cell = cells[j * n + i];
                apply(cell, (i - u) / ax, (j - v) / ay);
                peak = std::max(peak, cell.foam);
            }
        peakAir = peak;
        live = true;
        return true;
    }
    void step(float dt)
    {
        const int n = int(side());
        const float fade = std::exp(-dt * options.foamDecayPerS);
        for (int j = 1; j < n - 1; ++j)
        {
            const int rowEdge = std::min(j, n - 1 - j);
            for (int i = 1; i < n - 1; ++i)
            {
                const int k = j * n + i;
                const WakeCell* a = &cells[k];
                const float lap = a[-1].heightCm + a[1].heightCm + a[-n].heightCm + a[n].heightCm - 4 * a->heightCm;
                const float visc = a[-1].rateCmS + a[1].rateCmS + a[-n].rateCmS + a[n].rateCmS - 4 * a->rateCmS;
                const int rim = std::min(rowEdge, std::min(i, n - 1 - i));
                const float sponge = std::max(0.f, 1.f - rim * .125f);
                const float drag = 1.f + dt * (options.dampingPerS + 24.f * sponge * sponge);
                float rate = (a->rateCmS + dt * (speed2 * lap + diffusion * visc)) / drag;
                const float next = a->heightCm + dt * rate;
                const float height = std::clamp(next, -options.limitCm, options.limitCm);
                scratch[k] = {height, next == height ? rate : 0.f, a->foam * fade};
            }
        }
        cells.swap(scratch);
        ++steps;
    }
    PatchSettings options{};
    Point origin{}, x{}, y{}, z{};
    float stepHz = 0, dx = 0, invDx = 0, speed2 = 0, diffusion = 0;
    std::unique_ptr<WakeCell[]> cells, scratch;
    int originX = 0, originY = 0;
    std::uint64_t steps = 0;
    float peakHeight = 0, peakAir = 0;
    bool live = false;
};
} // namespace af::hydro
