#pragma once
#include "AFHydro.h"

namespace af::hydro
{
// Newtons and Newton-metres. This load excludes gravity on the body itself.
struct Load
{
    Point forceN{}, torqueNm{};
    float displacedM3 = 0;
    float immersed = 0;
};

// Fraction of a sphere below a plane; positive distance means submerged centre.
inline float capFraction(float distanceCm, float radiusCm)
{
    const float h = sat(.5f + .5f * (distanceCm / radiusCm));
    return h * h * (3.f - 2.f * h);
}

// One pontoon, using locally parallel free surface and bottom. Pass the velocity at the probe
// (including rotation), not just at the centre of mass. No hidden force application or tick.
inline Load sphereLoad(const Sample& water, const Fluid& fluid, float radiusCm, Point velocityCmS, Point armCm,
                       float dragCoefficient = .47f)
{
    if (!water.valid() || !fluid.valid() || water.domain == Domain::Dry
        || !(radiusCm >= .001f && radiusCm <= 1.e5f && dragCoefficient >= 0 && dragCoefficient <= 100
             && armCm.sq() <= 1.e14f && velocityCmS.sq() <= 1.e14f))
        return {};
    float fraction = 1.f;
    if (water.hasSurface())
    {
        const float cosine = water.normal.dot(fluid.up());
        if (!(cosine > 0))
            return {};
        fraction = capFraction(water.immersionCm * cosine, radiusCm)
                   - capFraction((water.immersionCm - water.depthCm) * cosine, radiusCm);
        if (!(fraction > 0))
            return {};
    }
    constexpr float pi = 3.14159265358979323846f;
    const float r = radiusCm * .01f;
    const float area = pi * r * r;
    const float volume = (4.f / 3.f) * area * r * fraction;
    const Point buoyancy = fluid.gravityCmS2 * (-.01f * fluid.densityKgM3 * volume);
    const Point flow = (water.velocity - velocityCmS) * .01f;
    // Reduced-order blend of viscous and speed-squared resistance. Partial immersion scales
    // both drag terms by the wetted volume fraction, not a reconstruction of the entire hull.
    const float drag = fluid.densityKgM3 * fraction
                       * (.5f * dragCoefficient * area * flow.norm() + 6.f * pi * fluid.kinematicViscosityM2S * r);
    const Point force = buoyancy + flow * drag;
    return {force, (armCm * .01f).cross(force), volume, fraction};
}
} // namespace af::hydro
