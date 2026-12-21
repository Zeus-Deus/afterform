#pragma once
#include "AFHydro.h"

namespace af::hydro
{
// Passive visual parcel, in centimetres and seconds. No implicit clock, reservoir or random generator.
// A game chooses launch velocities and lifetimes, tests against its own surface, and decides what to draw.
struct AirParcel
{
    Point position{};
    Point velocity{};
};
struct AirSample : AirParcel
{
    bool valid = false;
};

// Closed form for dv/dt = gravity + dragPerS * (constantWind - v).
// This models short flights under linear resistance, not an aerodynamic droplet-size law.
inline AirSample flight(AirParcel p, const Fluid& fluid, double ageS, Point windCmS = {}, float dragPerS = 0)
{
    if (!fluid.valid() || !(ageS >= 0 && ageS <= 3600 && dragPerS >= 0 && dragPerS <= 10000) || !p.position.finite()
        || !(p.velocity.sq() <= 1.e14f && windCmS.sq() <= 1.e14f))
        return {};
    const double k = dragPerS, kt = k * ageS;
    double speedTime = ageS, travelTime2 = .5 * ageS * ageS;
    if (kt > 1.e-4)
    {
        speedTime = -std::expm1(-kt) / k;
        travelTime2 = (ageS - speedTime) / k;
    }
    else if (kt > 0)
    {
        // Avoid cancellation in (t - (1-exp(-kt))/k)/k close to free flight.
        speedTime = ageS * (1. - kt * (.5 - kt / 6.));
        travelTime2 = ageS * ageS * (.5 - kt * (1. / 6. - kt / 24.));
    }
    const auto position = p.position + p.velocity * float(speedTime) + windCmS * float(ageS - speedTime)
                          + fluid.gravityCmS2 * float(travelTime2);
    const auto velocity = p.velocity * float(1. - k * speedTime) + windCmS * float(k * speedTime)
                          + fluid.gravityCmS2 * float(speedTime);
    return position.finite() && velocity.finite() ? AirSample{{position, velocity}, true} : AirSample{};
}
} // namespace af::hydro
