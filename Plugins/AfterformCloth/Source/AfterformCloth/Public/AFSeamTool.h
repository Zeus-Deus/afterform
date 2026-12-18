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
    Point delta = axis.unit({0, 1, 0}) * (spanCm * .5f);
    step.grab = {int(a), A.guide + A.normal * liftCm - delta, .92f};
    step.secondary = {int(b), B.guide + B.normal * liftCm + delta, .92f};
    return int(next);
}
} // namespace af
