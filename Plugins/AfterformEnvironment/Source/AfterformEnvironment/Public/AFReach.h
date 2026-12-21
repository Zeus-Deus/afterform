#pragma once
#include "AFHydro.h"

namespace af::hydro
{
struct Section
{
    Point surface;
    float halfWidthCm, depthCm;
    bool valid() const
    {
        return surface.sq() <= 1.e16f && halfWidthCm >= 1 && halfWidthCm <= 1.e7f && depthCm >= 1
               && depthCm <= 1.e7f;
    }
};

// A fast, steady reach between two surveyed cross-sections. The caller supplies discharge
// (signed, m^3/s); no terrain access or inference of discharge from slope.
class Reach
{
public:
    bool configure(const Fluid& fluid, Section a, Section b, float dischargeM3S)
    {
        if (!a.valid() || !b.valid() || !fluid.valid() || !std::isfinite(dischargeM3S))
            return false;
        const Point n = fluid.up();
        const Point span = b.surface - a.surface;
        const float dz = span.dot(n);
        const Point along = span - n * dz;
        const float length = along.norm();
        if (!(length >= 1.f && std::abs(dz) <= length))
            return false;
        // Both depth and speed follow 1-r^2 across the stream. Integral of (1-r^2)^2 is 16/15.
        const float strength = dischargeM3S * (1.e6f * 15.f / 16.f);
        if (!(std::abs(strength) <= 1.e5f * std::min(a.halfWidthCm * a.depthCm, b.halfWidthCm * b.depthCm)))
            return false;
        start = a;
        end = b;
        flux = strength;
        up = n;
        const Point forward = along / length;
        // Keep the original direction for projection, with the same fallback as Fluid::up().
        gravity = fluid.gravityCmS2.sq() > 1.e-10f ? fluid.gravityCmS2 : -up;
        side = difference(b.surface, a.surface).cross(gravity);
        inverseSideLength = 1.0 / std::sqrt(side.dot(side));
        normal = (up - forward * (dz / length)).unit(up);
        tangent = forward + up * (dz / length);
        return true;
    }
    Sample operator()(Point p, double seconds) const
    {
        if (inverseSideLength <= 0 || !p.finite() || !std::isfinite(seconds))
            return {};
        const Offset offset = difference(p, start.surface);
        // Project offset x gravity onto span x gravity. Subtract and cross in double
        // so a deep column does not shift station on a short, tilted reach.
        const double t = offset.cross(gravity).dot(side) * inverseSideLength * inverseSideLength;
        if (!(t >= -1.e-6f && t <= 1.000001f))
            return {}; // let a neighbouring reach answer
        const float u = sat(float(t));
        const float width = start.halfWidthCm + (end.halfWidthCm - start.halfWidthCm) * u;
        const float depth = start.depthCm + (end.depthCm - start.depthCm) * u;
        const float r = float(offset.dot(side) * inverseSideLength / width);
        if (std::abs(r) >= 1.f)
            return Sample::dry();
        const float weight = 1.f - r * r;
        const float immersion = (mix(start.surface, end.surface, u) - p).dot(up);
        const Point current = tangent * (flux * weight / (width * depth));
        return Sample::column(p + up * immersion, normal, current, immersion, weight * depth);
    }

private:
    struct Offset
    {
        double x, y, z;
        Offset cross(Point b) const { return {y * b.z - z * b.y, z * b.x - x * b.z, x * b.y - y * b.x}; }
        double dot(Offset b) const { return x * b.x + y * b.y + z * b.z; }
    };
    static Offset difference(Point a, Point b)
    {
        return {double(a.x) - b.x, double(a.y) - b.y, double(a.z) - b.z};
    }
    Section start{}, end{};
    Point gravity{}, normal{}, tangent{}, up{};
    Offset side{};
    double inverseSideLength = 0;
    float flux = 0;
};

struct Jet
{
    Point position{}, velocity{};
    float widthCm = 0, thicknessCm = 0;
    bool valid = false;
};

// A cohesive falling sheet from a lip to a plane a given distance below it along gravity.
// A separately sampled receiver supplies the pool/current. Do not query a vertical sheet as a height field.
class Sheet
{
public:
    bool configure(const Fluid& fluid, Point lipCm, Point exitCmS, float widthCm, float dischargeM3S, float dropCm)
    {
        const float g = fluid.gravityCmS2.norm();
        if (!fluid.valid()
            || !(g > 1.e-3f && widthCm >= .1f && widthCm <= 1.e6f && dischargeM3S > 0 && dischargeM3S <= 1.e6f
                 && dropCm > 0 && dropCm <= 1.e7f && lipCm.sq() <= 1.e16f && exitCmS.sq() >= 1.e-4f
                 && exitCmS.sq() <= 1.e10f))
            return false;
        const float down = exitCmS.dot(fluid.gravityCmS2 / g);
        const float endSpeed = std::sqrt(down * down + 2.f * g * dropCm);
        if (down < 0 && (exitCmS - fluid.gravityCmS2 * (down / g)).sq() < 1.e-4f)
            return false;
        const float duration = down > 0 ? 2 * dropCm / (endSpeed + down) : (endSpeed - down) / g;
        if (!(duration > 0 && duration <= 3600.f))
            return false;
        time = duration;
        origin = lipCm;
        gravity = fluid.gravityCmS2;
        velocity = exitCmS;
        width = widthCm;
        fluxPerWidth = dischargeM3S * 1.e6f / width;
        return true;
    }
    float flightSeconds() const { return time; }
    Jet at(float seconds) const
    {
        if (!(time > 0 && seconds >= 0 && seconds <= time))
            return {};
        const Point speed = velocity + gravity * seconds;
        if (!(speed.sq() > 1.e-6f))
            return {};
        return {origin + (velocity + speed) * (.5f * seconds), speed, width, fluxPerWidth / speed.norm(), true};
    }

private:
    Point origin{}, gravity{}, velocity{};
    float time = 0, width = 0, fluxPerWidth = 0;
};
} // namespace af::hydro
