#pragma once
#include "AFHydro.h"
#include <array>

namespace af::hydro
{
// Small superposition of linear finite-depth waves with a uniform current. It is not a breaker,
// an FFT ocean or a composited normal map. One evaluation supplies both contacts and rendering.
class Sea
{
public:
    static constexpr unsigned Capacity = 24;
    bool configure(Point originCm, const Fluid& fluid, float depthCm, Point driftCmS)
    {
        if (!fluid.valid()
            || !(fluid.gravityCmS2.sq() > 1.e-6f && originCm.sq() <= 1.e16f && depthCm >= .1f && depthCm <= 1.e8f
                 && driftCmS.sq() <= 1.e12f))
            return false;
        origin = originCm;
        gravity = fluid.gravityCmS2.norm();
        up = fluid.up();
        drift = driftCmS - up * driftCmS.dot(up);
        depth = depthCm;
        count = 0;
        steepness = amplitude = 0;
        return true;
    }

    // Phase is in radians. Limit total slope and elevation so the small-wave approximation cannot
    // fold the surface or expose the bed. Set new parameters between steps, not inside a query.
    bool addWave(Point direction, float heightCm, float lengthCm, float phase = 0)
    {
        if (count == Capacity
            || !(depth > 0 && heightCm > 0 && lengthCm >= 1 && lengthCm <= 1.e7f && direction.sq() <= 1.e10f
                 && std::isfinite(phase)))
            return false;
        const float k = 6.28318530718f / lengthCm;
        const float kd = k * depth;
        // The final cross keeps the projection tangent even for nearly vertical inputs.
        const Point horizontal = up.cross(direction).cross(up);
        if (horizontal.sq() <= 1.e-10f * std::max(1.f, direction.sq()) || steepness + k * heightCm > .85f
            || amplitude + heightCm > .45f * depth)
            return false;
        const Point axis = horizontal.unit({});
        const float omega = std::sqrt(gravity * k * std::tanh(kd));
        waves[count++] = {
            axis, heightCm, k, omega, omega + k * drift.dot(axis), phase, 1.f / -std::expm1(-2.f * kd)};
        steepness += k * heightCm;
        amplitude += heightCm;
        return true;
    }
    unsigned size() const { return count; }
    Sample operator()(Point location, double seconds) const
    {
        if (depth <= 0 || !location.finite() || !std::isfinite(seconds))
            return {};
        const Point delta = location - origin;
        const float z = delta.dot(up), below = std::clamp(-z, 0.f, depth);
        Point flow = drift, n = up;
        float rise = 0;
        for (unsigned i = 0; i < count; ++i)
        {
            const auto& w = waves[i];
            const double a = double(w.k) * delta.dot(w.axis) + w.phase - seconds * w.frequency;
            const float c = w.amplitude * float(std::cos(a)), s = w.amplitude * float(std::sin(a));
            rise += c;
            n += w.axis * (w.k * s);
            // sinh(k(z+h))/sinh(kh) and cosh(k(z+h))/sinh(kh), without overflow in deep water.
            const float direct = below > 0 ? std::exp(-w.k * below) : 1.f;
            const float reflected = std::exp(-w.k * (2 * depth - below));
            const float rate = w.omega * w.scale;
            flow += w.axis * (c * rate * (direct + reflected)) + up * (s * rate * (direct - reflected));
        }
        return Sample::column(location + up * (rise - z), n, flow, rise - z, depth + rise);
    }

private:
    struct Wave
    {
        Point axis;
        float amplitude, k, omega, frequency, phase, scale;
    };
    std::array<Wave, Capacity> waves{};
    Point origin{}, up{}, drift{};
    float gravity = 0, depth = 0, steepness = 0, amplitude = 0;
    unsigned count = 0;
};
} // namespace af::hydro
