#pragma once
#include "AFReach.h"

namespace mill
{
struct WorldPoint
{
    double x, y, z;
};

// A game selects the two cross-sections, signed discharge and survey extent.
// World input is Z-up centimetres. The returned surface is local to origin().
class Channel
{
public:
    bool configure(WorldPoint a, WorldPoint b, float upstreamHalfWidthCm, float downstreamHalfWidthCm,
                   float upstreamDepthCm, float downstreamDepthCm, float dischargeM3S)
    {
        af::Point span;
        if (!local(b, a, span))
            return false;
        af::hydro::Reach candidate;
        if (!candidate.configure({}, {{}, upstreamHalfWidthCm, upstreamDepthCm},
                                 {span, downstreamHalfWidthCm, downstreamDepthCm}, dischargeM3S))
            return false;
        reach = candidate;
        anchor = a;
        return true;
    }

    WorldPoint origin() const { return anchor; }
    af::hydro::Sample read(WorldPoint p, double seconds) const
    {
        af::Point delta;
        if (!local(p, anchor, delta))
            return {};
        return af::hydro::query(reach, delta, seconds);
    }

private:
    static bool local(WorldPoint p, WorldPoint reference, af::Point& output)
    {
        const double x = p.x - reference.x, y = p.y - reference.y, z = p.z - reference.z;
        // Reject non-finite/out-of-patch offsets before narrowing to the local solver.
        if (!(std::abs(x) <= 1.e8 && std::abs(y) <= 1.e8 && std::abs(z) <= 1.e8))
            return false;
        output = {float(x), float(y), float(z)};
        return true;
    }

    af::hydro::Reach reach;
    WorldPoint anchor{};
};
} // namespace mill
