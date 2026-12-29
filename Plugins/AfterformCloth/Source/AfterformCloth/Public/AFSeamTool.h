#pragma once
#include "AFWeave.h"
namespace af
{
// This grip is an input. Failure is still decided by per-stitch extension *and* elapsed load.
// A positive axis points from side A to B. The caller supplies a fresh Step each substep.
inline int pullApart(const Weave& cloth, unsigned first, Point axis, float spanCm, Step& step, float liftCm = 0.f)
{
    if (cloth.seam.mode != Closure::Rip || !(spanCm > 0.f && spanCm <= 100.f) || !std::isfinite(liftCm)
        || !axis.finite() || axis.sq() < .000001f || !std::isfinite(axis.sq()))
        return -1;
    unsigned next = first;
    while (next < cloth.stitches.size() && !cloth.seam.closed(next))
        ++next;
    if (next >= cloth.stitches.size())
        return -1;
    auto [a, b] = cloth.stitches[next];
    const auto& A = cloth.anchor[a];
    const auto& B = cloth.anchor[b];
    if (A.pin >= .999f && B.pin >= .999f)
        return -1;
    // Span is the total target gap, independent of authored guide spacing.
    // Lift translates the pair only when neither side fixes the pivot.
    const Point gap = axis.unit({0, 1, 0}) * spanCm;
    Point start;
    if (A.pin >= .999f)
        start = A.guide;
    else if (B.pin >= .999f)
        start = B.guide - gap;
    else
    {
        const Point normal = (A.normal + B.normal).unit(A.normal);
        start = mix(A.guide, B.guide, .5f) + normal * liftCm - gap * .5f;
    }
    step.grab = {int(a), start, .92f};
    step.secondary = {int(b), start + gap, .92f};
    return int(next);
}
} // namespace af
