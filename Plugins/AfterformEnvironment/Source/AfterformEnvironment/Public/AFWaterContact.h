#pragma once
#include "AFHydro.h"
#include <type_traits>

namespace af::hydro
{
struct Crossing
{
    Point point{};
    unsigned segment = 0;
    bool valid = false;
};

namespace detail
{
// Carry weights until the last coordinate operation. Dividing first can put an
// exactly representable cell face one ULP on the wrong side (notably 5/17).
// Never snap to a tolerance: adjacent points can belong to different sources.
struct PathFraction
{
    double part, whole;
    operator double() const { return part / whole; }
    double between(double a, double b) const
    {
        if (part <= 0 || a == b)
            return a;
        if (part >= whole)
            return b;
        const double x = ((whole - part) * a + part * b) / whole;
        return std::clamp(x, std::min(a, b), std::max(a, b));
    }
};

// Forward the segment index and the original interpolation fraction. A streaming
// provider may store coordinates more precisely than the local float geometry.
// First bracketed free-surface crossing of an articulated chain, in chain order. Re-query at the
// intersection so curved, sloping and time-varying surfaces need no linear-height assumption.
template <class Source>
Crossing intersectAlong(Source&& sample, const Point* points, unsigned count, double seconds)
{
    if (!points || count < 2 || count > 128)
        return {};
    Sample a = sample(0, PathFraction{0, 1}, points[0], seconds);
    for (unsigned i = 1; i < count; ++i)
    {
        const Sample b = sample(i - 1, PathFraction{1, 1}, points[i], seconds);
        if (a.hasSurface() && b.hasSurface()
            && ((a.immersionCm < 0) != (b.immersionCm < 0) || a.immersionCm == 0 || b.immersionCm == 0))
        {
            Point lo = points[i - 1], hi = points[i];
            double loU = 0, hiU = 1;
            float below = a.immersionCm, above = b.immersionCm;
            if (below < above)
            {
                std::swap(lo, hi);
                std::swap(loU, hiU);
                std::swap(below, above);
            }
            if (below == 0 || above == 0)
                return {below == 0 ? lo : hi, i - 1, true};
            // Refresh the secant on the shrinking bracket for curved surfaces. Alternate
            // with bisection to guarantee progress even if one end hardly moves.
            for (int iteration = 0; iteration < 32; ++iteration)
            {
                const bool secant = iteration % 2 == 0;
                const double left = secant ? -above : 1, right = secant ? below : 1;
                const Point p = mix(lo, hi, float(right / (left + right)));
                const PathFraction u{loU * left + hiU * right, left + right};
                const auto s = sample(i - 1, u, p, seconds);
                if (!s.hasSurface())
                    break;
                if (std::abs(s.immersionCm) < .005f)
                    return {p, i - 1, true};
                if (s.immersionCm > 0)
                {
                    lo = p;
                    loU = u;
                    below = s.immersionCm;
                }
                else
                {
                    hi = p;
                    hiU = u;
                    above = s.immersionCm;
                }
            }
        }
        a = b;
    }
    return {};
}

} // namespace detail

template <class Source>
Crossing intersectChain(Source&& source, const Point* points, unsigned count, double seconds)
{
    auto read = [&](unsigned, double, Point p, double t) { return query(source, p, t); };
    return detail::intersectAlong(read, points, count, seconds);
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
template <class Source, bool Parametric = false>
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
    // Only the parametric provider needs a wider clip and bracket. Do not
    // round an interior fraction to the geometry type before a coverage test.
    using Fraction = std::conditional_t<Parametric, double, float>;
    const Fraction startDepth = a.immersionCm, change = b.immersionCm - startDepth;
    Fraction t = .5f, whole = 1;
    float duration = 1;
    if (std::abs(change) > 1.e-6f)
    {
        // Clip in units of depth for a path provider. The ordinary float kernel
        // keeps its original [0,1] interval and operation order.
        if constexpr (Parametric)
            whole = std::abs(change);
        const Fraction divisor = Parametric ? std::copysign(Fraction(1), change) : change;
        const Fraction u = (-rz - startDepth) / divisor, v = (rz - startDepth) / divisor;
        const Fraction start = std::clamp(std::min(u, v), Fraction(0), whole);
        const Fraction end = std::clamp(std::max(u, v), Fraction(0), whole);
        if (!(end > start))
            return {};
        t = .5f * (start + end);
        duration = float((end - start) / whole);
    }
    const auto sampleAt = [&](Fraction u)
    {
        if constexpr (Parametric)
        {
            const detail::PathFraction f{u, whole};
            return source.pathQuery(f, mix(previous, current, float(f)), seconds - dt * (1 - double(f)));
        }
        else
            return query(source, mix(previous, current, u), seconds - dt * (1 - u));
    };
    Sample s = sampleAt(t);
    // Keep the linear duration estimate. If curvature put its midpoint outside the
    // section, bisect only a real sign bracket; a jump alone never seeds a wake.
    Fraction lo = 0, hi = whole;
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
namespace detail
{
template <class Source>
Contact contactAlong(Source&& sample, Point previous, Point current, float radiusXCm, float radiusYCm,
                     double seconds, float dt, float teleportCm)
{
    // Only the two endpoints use operator(); their times are distinct.
    // Every interior sample receives its actual fraction, even if a rounded
    // position or timestamp would coincide with one of those endpoints.
    struct Segment
    {
        Source& pathQuery;
        double end;
        Sample operator()(Point p, double t) const { return pathQuery(PathFraction{t == end ? 1. : 0., 1}, p, t); }
    };
    if (!(seconds - dt < seconds))
        return {};
    return contact<Segment, true>(Segment{sample, seconds}, previous, current, radiusXCm, radiusYCm, seconds, dt,
                                  teleportCm);
}
} // namespace detail
} // namespace af::hydro
