#include <cassert>
#include <cstdio>
#include <cmath>
#if __has_include("AFShoreSource.h")
#include "AFShoreSource.h"
#include "AFHydroForces.h"
using af::Point;
using namespace af::hydro;
int main()
{
    Shallows patch;
    ShoreSource empty;
    assert(!empty({}, 0).known());
    assert(patch.reset({8, 5, .25, 9.80665, 16}));
    for (int y = 0; y < 5; ++y)
        for (int x = 0; x < 8; ++x)
            assert(patch.setCell(x, y, x >= 6 ? 1. : -.5, .01 * x + .02 * y, .7, -.1, x == 4));
    ShoreSource shore;
    const Point o{300, 150, -30};
    assert(shore.bind(patch, o, {0, 1, 0}, {0, 0, 1}));
    const Point cm = o + Point{-37.5f, 62.5f, -20};
    Sample water = query(shore, cm, 0);
    assert(water.inside() && std::abs(water.surface.z + 26.f) < .001f && std::abs(water.depthCm - 54.f) < .001f);
    assert(std::abs(water.immersionCm - 24.f) < .001f && std::abs(water.velocity.x - 10) < .001f
           && water.velocity.y == 70);
    assert(std::abs(water.normal.x / water.normal.z - .08f) < .001f
           && std::abs(water.normal.y / water.normal.z + .04f) < .001f);
    assert(std::abs(gaugePa(water, {}) - 2353.596f) < .01f);
    assert(query(shore, o + Point{-37, 110, 0}, 0).domain == Domain::Dry);
    assert(query(shore, o + Point{-37, 170, 0}, 0).domain == Domain::Dry);
    assert(!query(shore, o + Point{-37, 220, 0}, 0).known());
    assert(!shore.bind(patch, o, {0, 1, 0}, {0, 1, 0}));
    assert(query(shore, cm, 0).inside());
    ShoreSource alien;
    assert(alien.bind(patch, {}, {1, 0, 0}, {0, 1, 0}));
    assert(std::abs(query(alien, {62.5f, -20, -37.5f}, 0).immersionCm - 24) < .001f);
    assert(shore.bind(patch, {}, {1, 0, 0}, {0, 0, 1}));
    const auto atEdge = shore({87.5f, 37.5f, 0}, 1.);
    assert(std::abs(atEdge.normal.x / atEdge.normal.z + .04f) < .001f); // no gradient into solid
    auto last = patch.volumeM3();
    auto step = patch.advance(1. / 60.);
    assert(step.complete && std::abs(last - patch.volumeM3()) < 1.e-10);
    assert(shore({87.5f, 37.5f, 0}, step.advancedS).surface.z != atEdge.surface.z);
    // At a decimal cell face, subtracting one cell in metres can skip the solid neighbour.
    assert(patch.reset({17, 1, .1}));
    for (int i = 0; i < 17; ++i)
        assert(patch.setCell(i, 0, -1, i == 13 ? 1 : 0, 0, 0, i == 14));
    for (float x : {150.f, 151.f})
    {
        const auto besideWall = shore({x, 5, 0}, 0);
        assert(besideWall.known() && besideWall.normal.z == 1 && besideWall.normal.x == 0);
    }
    // 30 cm is the lower face of cell 3, not the last point of cell 2. Check both
    // orientations and the very same face as an exclusive domain bound.
    for (bool vertical : {false, true})
    {
        auto at = [&](float axisCm)
        { return query(shore, vertical ? Point{5, axisCm, -10} : Point{axisCm, 5, -10}, 0); };
        for (int n : {4, 3})
        {
            assert(patch.reset({vertical ? 1 : n, vertical ? n : 1, .1}));
            for (int i = 0; i < n; ++i)
                assert(patch.setCell(vertical ? 0 : i, vertical ? i : 0, -1, 0, 0, 0, i == 3));
            assert(shore.bind(patch, {}));
            assert(!at(std::nextafter(0.f, -1.f)).known() && at(0).inside());
            assert(at(std::nextafter(30.f, 0.f)).inside());
            const Domain right = n == 4 ? Domain::Dry : Domain::Unknown;
            assert(at(30).domain == right);
            assert(at(std::nextafter(30.f, 40.f)).domain == right);
        }
    }
    std::puts("PASS shoreline source: metres to cm, normals and rigid transform, dry/unknown, current, solid and "
              "live updates");
}
#else
int main()
{
    std::puts("FAIL no mapped shore source");
    return 1;
}
#endif
