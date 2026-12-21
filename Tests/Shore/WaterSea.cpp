#include <cassert>
#include <cmath>
#include <cstdio>
#if __has_include("AFSea.h")
#include "AFSea.h"
using af::Point;
using namespace af::hydro;
int main()
{
    const Fluid earth{};
    Sea sea;
    assert(!query(sea, {}, 0).known());
    assert(!sea.configure({}, earth, 0, {}));
    assert(sea.configure({10, 20, 30}, earth, 1000, {30, 0, 0}));
    auto flat = query(sea, {20, 20, 31}, 1.0);
    assert(flat.surface.z == 30 && flat.depthCm == 1000 && flat.immersionCm == -1 && !flat.inside());
    assert(!sea.addWave({0, 0, 1}, 10, 400));
    assert(!sea.addWave({1, 0, 0}, 10, 0));
    assert(!sea.addWave({1, 0, 0}, 100, 100));
    assert(sea.addWave({1, 0, 0}, 10, 400));
    auto peak = query(sea, {10, 20, 30}, 0);
    assert(peak.immersionCm == 10 && peak.normal.z == 1 && peak.depthCm == 1010 && peak.inside());
    auto cross = query(sea, {110, 20, 30}, 0);
    assert(cross.normal.x > 0 && cross.normal.z > .97f && std::abs(cross.immersionCm) < 1.e-4f);
    double t = .0001;
    auto elev = [&](double dt) { return query(sea, {110 + float(30 * dt), 20, 30}, dt).surface.z; };
    assert(std::abs((elev(t) - elev(-t)) / (2 * t) - cross.velocity.z) < .06);
    const double period = std::sqrt(6.283185307179586 * 4. / 9.80665);
    auto wave = query(sea, {10 + float(30 * period), 20, 0}, period);
    assert(std::abs(wave.surface.z - 40) < .001f);
    assert(std::abs(query(sea, {10, 20, -970}, 0).velocity.x - 30) < .001f);
    Fluid moon = earth;
    moon.gravityCmS2 = {0, -245.16625f, 0};
    Sea rotated;
    assert(rotated.configure({}, moon, 1000, {}));
    assert(rotated.addWave({1, 0, 0}, 10, 400));
    assert(std::abs(query(rotated, {}, period).surface.y + 10) < .001f);
    auto under = query(rotated, {0, -30, 10}, 2 * period);
    assert(std::abs(under.immersionCm - 40) < .001f && under.surface.z == 10);
    // A nearly vertical input still defines a wave in the plane perpendicular to gravity.
    Fluid tilted{};
    tilted.gravityCmS2 = {-500, -500, -500};
    assert(rotated.configure({}, tilted, 5000, {}));
    assert(rotated.addWave({1, 1, 1.00003f}, 10, 100));
    for (double time : {0., .1})
    {
        const auto top = query(rotated, {}, time);
        const auto deep = query(rotated, {-2500, -2500, -2500}, time);
        assert(top.known() && deep.known());
        assert(std::abs((top.surface - deep.surface).dot(tilted.up())) < .002f);
        assert((top.normal - deep.normal).norm() < .0001f);
    }
    Fluid zero{};
    zero.gravityCmS2 = {};
    assert(!sea.configure({}, zero, 1000, {}));
    assert(!sea.addWave({NAN, 0, 0}, 10, 400));
    assert(!sea.addWave({1, 0, 0}, 10, 400, NAN));
    assert(query(sea, {}, 20).known()); // rejected reconfig leaves previous state intact
    std::printf("PASS sea: advected phase, derivative, depth, normals and rotated gravity, %.4f s period\n",
                period);
}
#else
int main()
{
    std::puts("FAIL no independent sea source");
    return 1;
}
#endif
