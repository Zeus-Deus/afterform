#include <cassert>
#include <cmath>
#include <cstdio>
#if __has_include("AFHydroForces.h")
#include "AFHydroForces.h"
using af::Point;
using namespace af::hydro;
int main()
{
    Fluid f;
    f.gravityCmS2 = {0, 0, -1000};
    const auto still = Sample::column({}, {0, 0, 1}, {}, 0, 400);
    const auto half = sphereLoad(still, f, 50, {}, {100, 0, 0});
    const float expected = 1000.f * 10.f * (4.f / 3.f) * 3.14159265359f * .5f * .5f * .5f * .5f;
    assert(std::abs(half.forceN.z - expected) < .001f && std::abs(half.torqueNm.y + expected) < .001f);
    assert(std::abs(half.immersed - .5f) < .0001f && half.forceN.x == 0);
    assert(sphereLoad(Sample::dry(), f, 50, {}, {}).forceN.sq() == 0);
    assert(sphereLoad({}, f, 50, {}, {}).forceN.sq() == 0);
    const auto thin = Sample::column({}, {0, 0, 1}, {}, 50, 50);
    assert(std::abs(sphereLoad(thin, f, 50, {}, {}).immersed - .5f) < 1.e-5f);
    auto flow = Sample::volume({100, 0, 0}, 30);
    const auto fixed = sphereLoad(flow, f, 50, {}, {0, 100, 0});
    const auto drift = sphereLoad(flow, f, 50, {100, 0, 0}, {0, 100, 0});
    const auto upstream = sphereLoad(flow, f, 50, {-100, 0, 0}, {0, 100, 0});
    assert(fixed.forceN.x > 0 && fixed.torqueNm.z < 0 && drift.forceN.x == 0);
    assert(std::abs(upstream.forceN.x / fixed.forceN.x - 4.f) < .001f);
    assert(std::abs(drift.forceN.z - 2 * expected) < .002f);
    float old = fixed.forceN.x;
    f.kinematicViscosityM2S = .05f;
    assert(sphereLoad(flow, f, 50, {}, {}).forceN.x > old);
    f.densityKgM3 = 500;
    f.gravityCmS2 = {-500, 0, 0};
    auto moon = sphereLoad(Sample::volume({}, 100), f, 50, {}, {});
    assert(moon.forceN.z == 0 && std::abs(moon.forceN.x - .5f * expected) < .002f);
    assert(std::abs(gaugePa(Sample::volume({}, 100), f) - 2500) < .01f);
    f.gravityCmS2 = {};
    assert(sphereLoad(flow, f, 50, flow.velocity, {}).forceN.sq() == 0);
    for (float r : {0.f, -20.f, NAN, INFINITY, 1e30f})
        assert(sphereLoad(flow, f, r, {}, {}).forceN.sq() == 0);
    f.densityKgM3 = NAN;
    assert(sphereLoad(flow, f, 50, {}, {}).forceN.sq() == 0);
    std::printf("PASS displaced sphere, projected bed, pressure, torque and relative drag %.3f N\n", old);
}
#else
int main()
{
    std::puts("FAIL no water forces");
    return 1;
}
#endif
