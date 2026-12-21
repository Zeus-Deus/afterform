#pragma once
#include "AFContactFrame.h"

// A renderer-free, synchronous query. Positions in a caller-chosen local frame (cm), velocities in cm/s.
// A provider is any callable Sample(Point, double seconds); it does not advance on reads.
namespace af::hydro
{
inline constexpr int QueryVersion = 1;

struct Fluid
{
    Point gravityCmS2{0, 0, -980.665f};
    float densityKgM3 = 1000.f;
    float kinematicViscosityM2S = 1.e-6f;
    bool valid() const
    {
        return gravityCmS2.sq() <= 1.e12f && densityKgM3 > 0 && densityKgM3 <= 1.e6f && kinematicViscosityM2S >= 0
               && kinematicViscosityM2S <= 100.f;
    }
    Point up() const { return (-gravityCmS2).unit({0, 0, 1}); }
};

// Unknown (e.g. unloaded tile) is NOT a dry point. Column includes air above the surface and ground
// below its bed. A fully flooded Volume has a pressure head, but no free surface for seeding ripples.
enum class Domain : std::uint8_t
{
    Unknown,
    Dry,
    Column,
    Volume
};
struct Sample
{
    Domain domain = Domain::Unknown;
    Point surface{}, normal{0, 0, 1}, velocity{};
    float immersionCm = 0; // signed along gravity, positive below the surface; pressure head in Volume
    float depthCm = 0;     // surface to bed, not depth of the query point
    float aeration = 0;    // unitless visual signal, never a force

    bool known() const { return domain != Domain::Unknown; }
    bool hasSurface() const { return domain == Domain::Column; }
    bool inside() const
    {
        return domain == Domain::Volume || (hasSurface() && immersionCm > 0 && immersionCm <= depthCm);
    }
    bool valid() const
    {
        if (!(surface.finite() && velocity.sq() <= 1.e14f && std::abs(immersionCm) <= 1.e10f && depthCm >= 0
              && depthCm <= 1.e10f && aeration >= 0 && aeration <= 1 && std::abs(normal.sq() - 1.f) < 1.e-3f))
            return false;
        return domain == Domain::Dry || (hasSurface() && depthCm > 0)
               || (domain == Domain::Volume && immersionCm >= 0);
    }
    static Sample dry()
    {
        Sample s;
        s.domain = Domain::Dry;
        return s;
    }
    static Sample volume(Point flow, float headCm)
    {
        Sample s{Domain::Volume, {}, {0, 0, 1}, flow, headCm, 0, 0};
        return s.valid() ? s : Sample{};
    }
    static Sample column(Point p, Point n, Point flow, float immersion, float depth, float foam = 0.f)
    {
        Sample s{Domain::Column, p, n.unit({}), flow, immersion, depth, foam};
        return s.valid() ? s : Sample{};
    }
};

template <class Source> inline Sample query(Source&& source, Point position, double seconds)
{
    if (!position.finite() || !std::isfinite(seconds))
        return {};
    const Sample result = source(position, seconds);
    return result.valid() ? result : Sample{};
}

inline float gaugePa(const Sample& s, const Fluid& fluid)
{
    return s.valid() && s.inside() && fluid.valid()
               ? fluid.densityKgM3 * (.01f * fluid.gravityCmS2.norm()) * (.01f * s.immersionCm)
               : 0.f;
}
} // namespace af::hydro
