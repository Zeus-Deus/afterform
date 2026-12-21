#pragma once
#include "AFWakeTypes.h"
#include <array>

namespace af::hydro
{
// A few analytic wave packets instead of a lattice. Useful when only a handful of probes need
// values. Finite packet capacity and lifetime; no interactions or reflected waves between packets.
class RingWake
{
public:
    static constexpr unsigned Capacity = 16;
    bool configure(Point originCm, const Fluid& fluid, PatchSettings settings = {})
    {
        if (!fluid.valid()
            || !(originCm.sq() <= 1.e16f && fluid.gravityCmS2.sq() >= 1.e-6f && settings.widthCm >= 16
                 && settings.widthCm <= 1.e6f && settings.columnCm >= .1f && settings.columnCm <= 1.e5f
                 && settings.dampingPerS >= .01f && settings.dampingPerS <= 100 && settings.foamDecayPerS >= .01f
                 && settings.foamDecayPerS <= 100 && settings.limitCm >= .01f && settings.limitCm <= 1.e4f))
            return false;
        origin = originCm;
        normal = fluid.up();
        x = (std::abs(normal.x) < .9f ? Point{1, 0, 0} : Point{0, 1, 0});
        y = normal.cross(x).unit({});
        x = y.cross(normal);
        c = std::sqrt(fluid.gravityCmS2.norm() * settings.columnCm);
        options = settings;
        reset();
        return true;
    }
    void reset()
    {
        centreCm = origin;
        packets = {};
        next = 0;
        live = false;
    }
    bool active() const { return live; }
    float spacingCm() const { return 2.f; }
    Point centre() const { return centreCm; }
    Point axisX() const { return x; }
    Point axisY() const { return y; }
    bool canAdvance(float dt, Point current = {}) const
    {
        return c > 0 && dt > 0 && dt <= .125f && current.sq() <= 1.e14f;
    }
    bool follow(Point p)
    {
        if (!(c > 0 && p.sq() <= 1.e16f))
            return false;
        if (flat(p - centreCm).sq() >= options.widthCm * options.widthCm)
            reset();
        centreCm = p;
        return true;
    }
    bool impact(Point p, float strength, float radiusCm = 12)
    {
        if (!(c > 0 && radiusCm > 0 && radiusCm <= 1.e5f && std::isfinite(strength) && strength != 0 && within(p)))
            return false;
        packets[next] = {p,    0, std::max(3.f, radiusCm), std::clamp(strength, -2.f, 2.f), sat(std::abs(strength)),
                         false};
        next = (next + 1) % Capacity;
        live = true;
        return true;
    }
    bool disturb(const Contact& hit, float dt)
    {
        if (!canAdvance(dt) || !hit.active() || !within(hit.point))
            return false;
        const float radius = std::max(hit.radiusXCm, hit.radiusYCm);
        const float intensity = sat(hit.relativeCmS.norm() / 95.f) * hit.coupling;
        // Accumulate short bursts rather than spending a packet for every fixed step.
        for (auto& pulse : packets)
            if (pulse.continuous && pulse.age < .12f && pulse.strength > 0
                && (pulse.at - hit.point).sq() < radius * radius)
            {
                pulse.strength = std::min(1.5f, pulse.strength + dt * 6.f * intensity);
                pulse.air = std::max(pulse.air, intensity);
                return true;
            }
        if (!impact(hit.point, dt * 6.f * intensity, radius))
            return false;
        auto& last = packets[(next + Capacity - 1) % Capacity];
        last.air = intensity;
        last.continuous = true;
        return true;
    }
    bool advance(float dt, Point current = {})
    {
        if (!canAdvance(dt, current))
            return false;
        if (!live)
            return true;
        live = false;
        for (auto& pulse : packets)
            if (pulse.strength != 0)
            {
                pulse.at += flat(current) * dt;
                pulse.age += dt;
                if (pulse.age >= Life)
                    pulse = {};
                else
                    live = true;
            }
        return true;
    }
    WakeCell read(Point p) const
    {
        if (!live || !within(p))
            return {};
        WakeCell result{};
        for (const auto& pulse : packets)
            if (pulse.strength != 0)
            {
                const float distance = flat(p - pulse.at).norm();
                const float v = (distance - c * pulse.age) / pulse.radius;
                if (std::abs(v) >= 4)
                    continue;
                const float fade = sat((Life - pulse.age) * 2.f);
                const float magnitude = pulse.strength * std::exp(-options.dampingPerS * pulse.age - v * v);
                const float pulseShape = 1 - 2 * v * v;
                result.heightCm += magnitude * fade * pulseShape;
                result.rateCmS +=
                    magnitude
                    * ((fade * (2 * v * (3 - 2 * v * v) * c / pulse.radius - options.dampingPerS * pulseShape))
                       - (fade < 1 ? 2 * pulseShape : 0.f));
                result.foam =
                    std::max(result.foam, pulse.air * fade * std::exp(-options.foamDecayPerS * pulse.age - v * v));
            }
        if (std::abs(result.heightCm) > options.limitCm)
        {
            result.heightCm = std::copysign(options.limitCm, result.heightCm);
            result.rateCmS = 0;
        }
        return result;
    }

private:
    struct Pulse
    {
        Point at{};
        float age = 0, radius = 0, strength = 0, air = 0;
        bool continuous = false;
    };
    static constexpr float Life = 2.5f;
    Point flat(Point v) const { return v - normal * v.dot(normal); }
    bool within(Point p) const { return flat(p - centreCm).sq() < .25f * options.widthCm * options.widthCm; }
    std::array<Pulse, Capacity> packets{};
    PatchSettings options{};
    Point origin{}, centreCm{}, normal{}, x{}, y{};
    unsigned next = 0;
    float c = 0;
    bool live = false;
};
} // namespace af::hydro
