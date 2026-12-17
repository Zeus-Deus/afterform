#pragma once
#include <algorithm>

namespace afterform
{
struct ArmFit
{
    double width, steer;
};
// Clearance calibrated against independently skinned palm and garment samples, in radians.
// A broad thigh can require space even when hip and arm volume are turned down.
inline ArmFit armFit(int who, const float* k, double run)
{
    const auto positive = [](double x) { return std::max(0., x); };
    const double spread = (who ? .039 : .084) + .054 * (k[2] - .34) + .079 * (k[4] - .36)
                          + .022 * positive(k[3] - .38) + .011 * positive(k[5] - .48) + .011 * positive(k[1] - .16)
                          + .027 * positive(k[4] - k[2] - .22);
    // The forward elbow bends in front of the ribs when running. Roll it out rather
    // than widening the whole stance and moving the planted hand backward.
    const double steer = who ? .037 + .094 * positive(k[0] - .34) : .081 + .248 * positive(k[0] - .29) / .71;
    return {std::clamp(spread, .033, .212), std::clamp(run, 0., 1.) * steer};
}
} // namespace afterform
