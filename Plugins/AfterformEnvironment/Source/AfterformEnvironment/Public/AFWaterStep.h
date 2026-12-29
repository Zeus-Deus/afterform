#pragma once
#include "AFWakeTypes.h"
#include <array>

namespace af::hydro
{
struct Motion
{
    Point previous{}, current{};
    float radiusXCm = 10, radiusYCm = 10;
};
struct Impact
{
    Point point{};
    float strength = 1, radiusCm = 12;
};

// Borrowed arrays for the duration of a call. Time is simulation time, never a render-frame number.
struct WaterStep
{
    std::uint64_t id = 0;
    float dt = 0;
    Point follow{}, transport{};
    const Motion* motions = nullptr;
    unsigned motionCount = 0;
    const Impact* impacts = nullptr;
    unsigned impactCount = 0;
    float teleportCm = 96;
};

// One owner per backend. Sensor callbacks are pure; a failed sample (e.g. unloaded tile) is retryable.
// A known dry bank is valid: no wake, but time advances. Backends must accept a preflighted step, and
// reject an invalid follow without side effects. Individual stamps outside a moving window are clipped.
class StepOwner
{
public:
    static constexpr unsigned MaxInputs = 64;
    double time() const { return elapsed; }
    template <class Backend> void reset(Backend& backend)
    {
        if (dispatching)
            return;
        Dispatch guard{dispatching};
        backend.reset();
        elapsed = 0;
        hasPrevious = false;
    }
    template <class Backend, class Source> bool advance(Backend& backend, Source&& source, const WaterStep& batch)
    {
        auto along = [&](unsigned, double, Point p, double t) { return source(p, t); };
        auto at = [&](unsigned, Point p, double t) { return source(p, t); };
        return advancePaths(backend, batch, along, at);
    }
    // Same transaction, with source indices and a path fraction for high-precision hosts.
    // A teleported motion is skipped. Never infer the input index from the number of reads.
    template <class Backend, class Along, class At>
    bool advancePaths(Backend& backend, const WaterStep& batch, Along&& along, At&& at)
    {
        const double next = elapsed + batch.dt;
        if (dispatching || !(next > elapsed))
            return false;
        Dispatch guard{dispatching};
        if ((hasPrevious && batch.id <= lastId) || !batch.follow.finite() || !(batch.dt > 0 && batch.dt <= .125f)
            || !(batch.transport.sq() <= 1.e14f) || !backend.canAdvance(batch.dt, batch.transport)
            || !(batch.teleportCm > 0 && batch.teleportCm <= 1.e6f) || batch.motionCount > MaxInputs
            || batch.impactCount > MaxInputs || (batch.motionCount && !batch.motions)
            || (batch.impactCount && !batch.impacts))
            return false;
        bool available = true;
        auto fetch = [&](auto&& sampler, Point point, double t)
        {
            const Sample s = query(sampler, point, t);
            available &= s.known();
            return s;
        };
        std::array<Contact, MaxInputs> hits;
        for (unsigned i = 0; i < batch.motionCount; ++i)
        {
            const auto& m = batch.motions[i];
            if (!(m.previous.finite() && m.current.finite() && m.radiusXCm > 0 && m.radiusXCm <= 1.e5f
                  && m.radiusYCm > 0 && m.radiusYCm <= 1.e5f))
                return false;
            auto read = [&](detail::PathFraction u, Point p, double t)
            { return fetch([&](Point q, double time) { return along(i, u, q, time); }, p, t); };
            hits[i] = detail::contactAlong(read, m.previous, m.current, m.radiusXCm, m.radiusYCm, next, batch.dt,
                                           batch.teleportCm);
        }
        std::array<bool, MaxInputs> wet;
        for (unsigned i = 0; i < batch.impactCount; ++i)
        {
            const auto& m = batch.impacts[i];
            if (!(std::isfinite(m.strength) && m.radiusCm > 0 && m.radiusCm <= 1.e5f && m.point.finite()))
                return false;
            auto read = [&](Point p, double t) { return at(i, p, t); };
            wet[i] = fetch(read, m.point, next).hasSurface();
        }
        if (!available || !backend.follow(batch.follow))
            return false;
        for (unsigned i = 0; i < batch.motionCount; ++i)
            if (hits[i].active())
                backend.disturb(hits[i], batch.dt);
        for (unsigned i = 0; i < batch.impactCount; ++i)
            if (wet[i])
            {
                const auto& m = batch.impacts[i];
                backend.impact(m.point, m.strength, m.radiusCm);
            }
        backend.advance(batch.dt, batch.transport);
        elapsed = next;
        lastId = batch.id;
        hasPrevious = true;
        return true;
    }

private:
    // Reject re-entry from project-owned sampling, preflight and commit code. This is a
    // synchronous owner, not a cross-thread lock. Early failures must release it for retry.
    struct Dispatch
    {
        bool& active;
        explicit Dispatch(bool& flag) : active(flag) { active = true; }
        ~Dispatch() { active = false; }
    };
    bool dispatching = false;
    double elapsed = 0;
    std::uint64_t lastId = 0;
    bool hasPrevious = false;
};

// Keep this view separate: a boat should normally sample its base source, not steer from its own wake.
template <class Backend> Sample overlay(Sample base, const Backend& patch, const Fluid& fluid)
{
    if (!base.valid() || !fluid.valid())
        return {};
    if (!base.hasSurface() || !patch.active())
        return base;
    const Point p = base.surface, up = fluid.up();
    const auto c = patch.read(p);
    if (base.depthCm + c.heightCm <= 0)
        return Sample::dry();
    const float h = patch.spacingCm();
    const auto gradient = [&](Point axis)
    { return axis * ((patch.read(p + axis * h).heightCm - patch.read(p - axis * h).heightCm) / (2 * h)); };
    const Point n = base.normal - (gradient(patch.axisX()) + gradient(patch.axisY())) * base.normal.dot(up);
    return Sample::column(p + up * c.heightCm, n, base.velocity + up * c.rateCmS, base.immersionCm + c.heightCm,
                          base.depthCm + c.heightCm, std::max(base.aeration, c.foam));
}
} // namespace af::hydro
