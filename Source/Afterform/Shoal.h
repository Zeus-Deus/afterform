#pragma once
#include "AFShoreSource.h"
#include "AFHydroForces.h"
#include "AFWakePatch.h"
#include "AFWaterStep.h"
#include "AFSurfaceTraces.h"
#include <memory>
#include <new>
#include <type_traits>

// A game, not a plugin dependency. UE and the browser exercise this same fixed-step station.
// Local SI coordinates: x runs from the beach out to sea, y across the beach, z up.
#define AF_STATION_EXAMPLE 1
#define AF_STATION_FIELDS 1
#define AF_STATION_STROKE 1
namespace station
{
enum class Profile : unsigned
{
    Low,
    Medium,
    High
};
enum class Scenario : unsigned
{
    Calm,
    Coast
};
struct BedCell
{
    double heightM;
    bool solid;
};
// Called once per cell on reset, never kept. This sample can run on a plain bank or a project's own survey.
using BedSource = BedCell (*)(double x, double y, double beachM);
struct Pixel
{
    float surfaceM, depthM, recentWet, air;
};
class Shoal
{
public:
    static constexpr float Width = 19.2f, Span = 9.6f, X0 = -4.8f, Y0 = -4.8f;
    static constexpr float MarkerX = 1.35f, MarkerY = -.85f, Radius = .125f;
    static constexpr double Step = 1. / 60.;
    static constexpr int columns(Profile quality)
    {
        return quality == Profile::Low ? 64 : quality == Profile::Medium ? 96 : quality == Profile::High ? 144 : 0;
    }
    Shoal() = default;
    Shoal(const Shoal&) = delete;
    Shoal& operator=(const Shoal&) = delete;
    int nx() const { return shore.config().nx; }
    int ny() const { return shore.config().ny; }
    double elapsed() const { return ticks / 60.; }
    double volume() const { return ready ? shore.volumeM3() : 0.; }
    double boundary() const { return exchange; }
    float markerZ() const { return float(z); }
    af::hydro::ShallowsSample cell(int i, int j) const
    {
        return ready ? shore.cell(i, j) : af::hydro::ShallowsSample{};
    }
    bool blocked(af::Point p) const
    {
        // p is in local metres. Closed cells carry the top of the surveyed obstruction.
        if (!ready)
            return true;
        const auto ground = cell(index(p.x, nx()), index(p.y, ny()));
        return !ground.valid || p.z <= ground.bedM;
    }
    af::hydro::WakeCell wake(float x, float y) const
    {
        return ready ? ripples.read({100 * x, 100 * y, 0}) : af::hydro::WakeCell{};
    }
    const af::hydro::WakePatch& patch() const { return ripples; }
    template <class X, class Y> af::hydro::Sample water(X x, Y y, float height = 0) const
    {
        if (!ready)
            return {};
        const int i = index(x, nx()), j = index(y, ny());
        if (i < 0 || j < 0)
            return {};
        return source.atCell(i, j, {positionCm(x, i), positionCm(y, j), 100 * height});
    }
    bool frame(Pixel* dst, int count) const
    {
        if (!ready || !dst || count < nx() * ny())
            return false;
        for (int j = 0; j < ny(); ++j)
            for (int i = 0; i < nx(); ++i)
            {
                auto c = cell(i, j);
                // Land is drawn separately. Do not lift the interpolated surface up a solid wall.
                dst[j * nx() + i] = {c.solid ? 0.f : float(c.heightM), float(c.depthM), float(c.recentWet01),
                                     traces.at(i, j)};
            }
        return true;
    }
    float air(int i, int j) const { return ready ? traces.at(i, j) : 0.f; }
    float frontM() const { return float(frontFaceM()); }
    // Double callers must get the same face that index() compares against.
    double frontFaceM() const
    {
        if (!ready)
            return X0 + Width;
        for (int i = 0; i < nx(); ++i)
            if (cell(i, ny() / 2).wet)
                return faceM(i);
        return faceM(nx());
    }
    bool reset(Profile quality, Scenario waves, bool showMarker = true, BedSource terrain = nullptr)
    {
        return configure(quality, waves, showMarker, terrain ? &terrain : nullptr);
    }
    // Capture a game-owned map or local origin by reference. No copy or callback at tick time.
    template <class Survey> bool resetOn(Profile quality, Scenario waves, bool showMarker, Survey&& terrain)
    {
        if constexpr (std::is_pointer_v<std::remove_reference_t<Survey>>)
            if (!terrain)
                return false;
        return configure(quality, waves, showMarker, std::addressof(terrain));
    }

private:
    // The span is exactly 192 decimetres and zero is face nx()/4 on both axes.
    // Round each face just once, in the caller's precision, before offsetting or
    // converting to float cm can erase the distinction between adjacent points.
    double faceM(int i) const { return (i - nx() / 4) * 192. / (10 * nx()); }
    template <class T> int index(T p, int count, double unitsPerM = 1) const
    {
        using Real = std::common_type_t<T, float>;
        if (!(p >= Real(faceM(0) * unitsPerM) && p < Real(faceM(count) * unitsPerM)))
            return -1;
        const int nearest = nx() / 4 + int(std::round(p / (shore.config().cellM * unitsPerM)));
        return p < Real(faceM(nearest) * unitsPerM) ? nearest - 1 : nearest;
    }
    // A contact may re-query the returned surface in float cm. Round to the
    // nearest position in the selected cell, never to its centre or across a wall.
    template <class T> float positionCm(T p, int i) const
    {
        const double face = faceM(i);
        const float lo = float(100 * face), hi = float(100 * faceM(i + 1));
        if (p == std::common_type_t<T, float>(face))
            return lo;
        const float cm = float(100 * p);
        return cm < hi ? cm : std::nextafter(hi, lo);
    }
    template <class Survey> bool configure(Profile quality, Scenario waves, bool showMarker, Survey* terrain)
    {
        if (quality > Profile::High || waves > Scenario::Coast)
            return false;
        ready = false;
        // Until reset succeeds, no queries may observe the old splash or a partial bed.
        ripples = {};
        external = {};
        ticks = 0;
        endDrag();
        z = vz = exchange = previousHeight = 0;
        const int n = columns(quality);
        const double dx = 19.2 / n;
        if (!shore.reset({n, n / 2, dx, 9.80665, 24, .009}))
            return false;
        for (int j = 0; j < ny(); ++j)
            for (int i = 0; i < nx(); ++i)
            {
                const double x = -4.8 + (i + .5) * dx, y = -4.8 + (j + .5) * dx;
                const double slope = .112 * (x + 2.7 + .23 * std::sin(1.5 * y) + .19 * std::sin(.6 * y + .36 * x));
                const double berm = std::max(0., -x - 2.25);
                const double bed = 0.058 * berm * berm - 1.24 * std::tanh(slope / 1.24)
                                   + .022 * std::cos(x * 2.15 + .4) * std::sin(y * 2.7);
                // Incoming pulse already in flight; no frozen wait for the offshore drive to arrive.
                const double a = (x - 5.8 - .22 * std::sin(.67 * y)) / 1.32;
                const double b = (x - 9.4 - .18 * std::sin(.67 * y)) / 2.;
                const double incoming =
                    waves == Scenario::Coast ? .165 * std::exp(-a * a) - 0.16 * std::exp(-b * b) : 0.;
                const BedCell ground = terrain ? (*terrain)(x, y, bed) : BedCell{bed, false};
                if (!shore.setCell(i, j, ground.heightM, incoming, -3.18 * incoming, 0, ground.solid))
                    return false;
            }
        if (!source.bind(shore, {-480, -480, 0}) || !traces.reset(shore))
            return false;
        edgeCount = 0;
        edges.reset();
        if (terrain)
        {
            // Collect only wettable neighbours of a wall. No allocations or grid scan during play.
            edges.reset(new (std::nothrow) ShoreFace[nx() * ny()]);
            if (!edges)
                return false;
            for (int j = 0; j < ny(); ++j)
                for (int i = 0; i < nx(); ++i)
                    if (!shore.cell(i, j).solid)
                    {
                        int ox = int(shore.cell(i + 1, j).solid) - int(shore.cell(i - 1, j).solid);
                        int oy = int(shore.cell(i, j + 1).solid) - int(shore.cell(i, j - 1).solid);
                        if (ox || oy)
                            edges[edgeCount++] = {i, j, ox, oy};
                    }
        }
        const unsigned side = quality == Profile::Low ? 49u : quality == Profile::Medium ? 97u : 145u;
        const af::hydro::PatchSettings settings{side, 960, 38, 1.3f, 2.45f, 7};
        if (!ripples.configure({}, {}, settings))
            return false;
        // Independent, normally sleeping input to the buoy. A marker must never see its own wake.
        if (showMarker)
        {
            if (!external.configure({}, {}, settings))
                return false;
        }
        active = waves;
        marker = showMarker;
        ready = true;
        return true;
    }

public:
    template <class X, class Y> bool splash(X x, Y y, float strength = 1.5f)
    {
        const auto hit = water(x, y);
        if (!hit.hasSurface())
            return false;
        const af::Point pos{hit.surface.x, hit.surface.y, 0};
        if (!ripples.impact(pos, strength, 13))
            return false;
        if (marker)
            external.impact(pos, strength, 13);
        return true;
    }
    // A held pointer is a shallow paddle, not a series of vertical impacts. Latch
    // only one endpoint per fixed step, independently of the input/render rate.
    template <class X, class Y> bool drag(X x, Y y)
    {
        const auto hit = water(x, y);
        if (!(std::abs(x) < 4.79f && std::abs(y) < 4.79f) || !hit.hasSurface())
        {
            endDrag();
            return false;
        }
        tip = {hit.surface.x, hit.surface.y, 0};
        if (!held)
            heel = tip;
        held = true;
        return true;
    }
    void endDrag() { held = false; }
    // One fixed step. A caller catching up several steps from one input sample
    // passes the remaining count (including this one), descending to 1.
    bool tick(unsigned remaining = 1)
    {
        if (!ready || remaining == 0 || remaining > 120)
            return false;
        // A prescribed offshore reservoir. Nonlinear run-up, return flow and wet sand come from
        // the depth/momentum solve; do not animate the shoreline or change water level per pixel.
        const double t = elapsed();
        const double lift =
            active == Scenario::Calm
                ? 0
                : std::min(t * 1.9, 1.)
                      * (.142 * std::sin(t * 1.82) + .046 * std::sin(t * 3.13) + .026 * std::sin(t * 4.85));
        const auto step = shore.advance(Step, {{}, {true, lift, -2.98 * lift, 0}});
        if (!step.complete || !traces.step(shore, float(Step), 1.25f, .53f))
        {
            ready = false;
            return false;
        }
        exchange += step.boundaryM3;
        // Energy at a reflecting wall creates a passive air trace, not additional mass.
        for (int i = 0; i < edgeCount; ++i)
        {
            auto f = edges[i];
            auto c = cell(f.i, f.j);
            if (!c.wet)
                continue;
            double inward = (c.vxMS * f.x + c.vyMS * f.y) / std::sqrt(double(f.x * f.x + f.y * f.y));
            if (inward > .06)
                traces.emit(f.i, f.j, float(std::min(.82, (inward - .06) * .58)));
        }
        if (held)
        {
            const auto next = remaining == 1 ? tip : heel + (tip - heel) / float(remaining);
            const auto paddle = [&](af::Point p, double)
            { return source.atCell(index(p.x, nx(), 100), index(p.y, ny(), 100), p); };
            const auto a = paddle(heel, t), b = paddle(next, t + Step);
            if (!a.hasSurface() || !b.hasSurface())
                endDrag();
            else if ((next - heel).sq() > .01f)
            {
                // The game supplies the contact shape. The shared solver uses velocity
                // relative to the sampled water, including the direction of the stroke.
                const auto hit = af::hydro::contact(paddle, a.surface, b.surface, 20, 20, t + Step, float(Step));
                if (hit.active())
                {
                    ripples.disturb(hit, float(Step));
                    if (marker)
                        external.disturb(hit, float(Step));
                }
            }
            heel = next;
        }
        if (marker)
        {
            // A mooring constrains horizontal drift. Vertical motion comes from the same probe loads
            // exposed to a game, with a lightly damped tether rather than an animation curve.
            auto s = water(MarkerX, MarkerY, float(z));
            if (!s.hasSurface())
            {
                ready = false;
                return false;
            }
            s.velocity.z = float((s.surface.z - previousHeight) / Step);
            previousHeight = s.surface.z;
            if (external.active())
            {
                if (!external.advance(float(Step)))
                {
                    ready = false;
                    return false;
                }
                s = af::hydro::overlay(s, external, {});
                if (!s.hasSurface())
                {
                    ready = false;
                    return false;
                }
            }
            const auto load = af::hydro::sphereLoad(s, {}, Radius * 100, {0, 0, float(100 * vz)}, {});
            constexpr double mass = 500. * (4. / 3.) * 3.141592653589793 * Radius * Radius * Radius;
            vz += Step * (load.forceN.z / mass - 9.80665 - 3.1 * vz);
            const af::Point old{MarkerX * 100, MarkerY * 100, float(100 * z)};
            z += Step * vz;
            const af::Point now{MarkerX * 100, MarkerY * 100, float(100 * z)};
            // Disturb the visible patch only. The feedback path above sees just external forcing.
            const auto motion =
                af::hydro::contact(source, old, now, Radius * 100, Radius * 100, t + Step, float(Step));
            if (motion.active())
                ripples.disturb(motion, float(Step));
        }
        if (!ripples.advance(float(Step)))
        {
            ready = false;
            return false;
        }
        ++ticks;
        return true;
    }

private:
    struct ShoreFace
    {
        int i, j, x, y;
    };
    std::unique_ptr<ShoreFace[]> edges;
    int edgeCount = 0;
    af::hydro::Shallows shore;
    af::hydro::ShoreSource source;
    af::hydro::SurfaceTraces traces;
    af::hydro::WakePatch ripples, external;
    double z = 0, vz = 0, exchange = 0, previousHeight = 0;
    std::uint64_t ticks = 0;
    Scenario active = Scenario::Calm;
    af::Point heel{}, tip{};
    bool ready = false, marker = true, held = false;
};
} // namespace station
