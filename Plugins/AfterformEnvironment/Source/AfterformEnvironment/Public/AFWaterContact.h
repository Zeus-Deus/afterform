#pragma once
#include "AFHydro.h"

namespace af::hydro
{
struct Crossing
{
    Point point{};
    unsigned segment = 0;
    bool valid = false;
};

// First bracketed free-surface crossing of an articulated chain, in chain order. Re-query at the
// intersection so curved, sloping and time-varying surfaces need no linear-height assumption.
template <class Source>
Crossing intersectChain(Source&& source, const Point* points, unsigned count, double seconds)
{
    if (!points || count < 2 || count > 128)
        return {};
    Sample a = query(source, points[0], seconds);
    for (unsigned i = 1; i < count; ++i)
    {
        const Sample b = query(source, points[i], seconds);
        if (a.hasSurface() && b.hasSurface()
            && ((a.immersionCm < 0) != (b.immersionCm < 0) || a.immersionCm == 0 || b.immersionCm == 0))
        {
            Point lo = points[i - 1], hi = points[i];
            float below = a.immersionCm, above = b.immersionCm;
            if (below < above)
            {
                std::swap(lo, hi);
                std::swap(below, above);
            }
            if (below == 0 || above == 0)
                return {below == 0 ? lo : hi, i - 1, true};
            // Refresh the secant on the shrinking bracket for curved surfaces. Alternate
            // with bisection to guarantee progress even if one end hardly moves.
            for (int iteration = 0; iteration < 32; ++iteration)
            {
                const Point p = mix(lo, hi, iteration % 2 == 0 ? below / (below - above) : .5f);
                const auto s = query(source, p, seconds);
                if (!s.hasSurface())
                    break;
                if (std::abs(s.immersionCm) < .005f)
                    return {p, i - 1, true};
                if (s.immersionCm > 0)
                {
                    lo = p;
                    below = s.immersionCm;
                }
                else
                {
                    hi = p;
                    above = s.immersionCm;
                }
            }
        }
        a = b;
    }
    return {};
}

// A source step, distinct from an instantaneous impact. The snapshot can also drive game-specific
// sound, particles or materials. Never treat this estimate as displaced volume or force.
struct Contact
{
    Point point{}, relativeCmS{};
    float radiusXCm = 0, radiusYCm = 0, coupling = 0;
    bool active() const
    {
        return point.finite() && relativeCmS.sq() > .01f && relativeCmS.sq() <= 1.e14f && radiusXCm > 0
               && radiusXCm <= 1.e5f && radiusYCm > 0 && radiusYCm <= 1.e5f && coupling > 0 && coupling <= 1;
    }
};

// seconds is the END of this step. The ellipse is aligned to the wake frame; the caller owns
// pose interpolation. Reject teleports before evaluating water-relative motion.
template <class Source>
Contact contact(Source&& source, Point previous, Point current, float radiusXCm, float radiusYCm, double seconds,
                float dt, float teleportCm = 96.f)
{
    const Point delta = current - previous;
    if (!(dt > 0 && dt <= .125f && radiusXCm > 0 && radiusXCm <= 1.e5f && radiusYCm > 0 && radiusYCm <= 1.e5f
          && teleportCm > 0 && teleportCm <= 1.e6f && delta.sq() < teleportCm * teleportCm))
        return {};
    const Sample a = query(source, previous, seconds - dt), b = query(source, current, seconds);
    if (!a.hasSurface() || !b.hasSurface())
        return {};
    // Clip to the portion of the step where the splashing section actually straddles the surface.
    const float rz = std::max(radiusXCm, radiusYCm);
    const float change = b.immersionCm - a.immersionCm;
    float t = .5f, duration = 1;
    if (std::abs(change) > 1.e-6f)
    {
        const float u = (-rz - a.immersionCm) / change, v = (rz - a.immersionCm) / change;
        const float start = sat(std::min(u, v)), end = sat(std::max(u, v));
        if (!(end > start))
            return {};
        t = .5f * (start + end);
        duration = end - start;
    }
    const auto sampleAt = [&](float u) { return query(source, mix(previous, current, u), seconds - dt * (1 - u)); };
    Sample s = sampleAt(t);
    // Keep the linear duration estimate. If curvature put its midpoint outside the
    // section, bisect only a real sign bracket; a jump alone never seeds a wake.
    float lo = 0, hi = 1;
    for (int i = 0; s.hasSurface() && std::abs(s.immersionCm) >= rz; ++i)
    {
        if (i == 24 || (a.immersionCm < 0) == (b.immersionCm < 0))
            return {};
        if ((s.immersionCm < 0) == (a.immersionCm < 0))
            lo = t;
        else
            hi = t;
        t = .5f * (lo + hi);
        if (!(lo < t && t < hi))
            return {};
        s = sampleAt(t);
    }
    if (!s.hasSurface())
        return {};
    const float depth = s.immersionCm / rz;
    const float scale = std::sqrt(std::max(0.f, 1.f - depth * depth));
    Contact hit{s.surface, delta / dt - s.velocity, radiusXCm * scale, radiusYCm * scale,
                duration * scale * sat(s.depthCm / rz)};
    return hit.active() ? hit : Contact{};
}
} // namespace af::hydro
