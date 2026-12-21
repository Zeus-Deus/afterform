// A legacy game keeps its own terrain, current field and time. Only the query boundary changes.
#include <cassert>
#include <cmath>
#include <cstdio>
#if __has_include("AFMetricSource.h")
#include "AFMetricSource.h"
#include "AFHydroForces.h"
using af::Point;
using namespace af::hydro;
int main()
{
    const MetricOrigin anchor{278000000., -312000000., 42100000.};
    int calls = 0;
    auto plane = [&](double x, double y, double t) -> MetricColumn
    {
        ++calls;
        if (x < anchor.xM)
            return {};
        double z = anchor.zM + .06 * (x - anchor.xM) - .08 * (y - anchor.yM) + .04 * t;
        return {z, anchor.zM - 1.42, {.75f, -.21f, .04f}, .12f};
    };
    auto source = [&](Point p, double t) { return fromMetres(plane, anchor, p, t, .125); };
    const Point p{50, -25, -10};
    auto s = query(source, p, 2.);
    assert(calls == 5 && s.inside() && std::abs(s.immersionCm - 23) < .0001 && std::abs(s.depthCm - 155) < .0001);
    assert((s.surface - Point{50, -25, 13}).norm() < .0001 && s.aeration == .12f);
    assert((s.velocity - Point{75, -21, 4}).norm() < .00001);
    assert((s.normal - Point{-.06f, .08f, 1}.unit({})).norm() < .00001);
    assert(std::abs(gaugePa(s, {}) - 2255.5295f) < .01f);
    auto edge = query(source, {0, -25, -10}, 2.);
    assert(edge.known() && (edge.normal - s.normal).norm() < .00001);
    auto missing = query(source, {-8, -25, -10}, 2.);
    assert(!missing.known());
    calls = 0;
    auto fast = fromMetres(plane, anchor, p, 2.);
    assert(calls == 1 && fast.surface.z == s.surface.z && fast.normal.z == 1.f);
    const auto atBed = query(source, {50, -25, -143}, 2.);
    assert(!atBed.inside() && gaugePa(atBed, {}) == 0);
    assert(sphereLoad(s, Fluid{}, 12, s.velocity, {}).forceN.z > 0);
    auto bank = [](double, double, double) { return MetricColumn{-.64, -.42}; };
    assert(fromMetres(bank, {}, p, 0.).domain == Domain::Dry);
    auto invalid = [](double, double, double) { return MetricColumn{1.e300, -1.e300}; };
    assert(!fromMetres(invalid, {}, p, 0.).known());
    assert(!fromMetres(plane, anchor, {INFINITY, 0, 0}, 0).known() && !fromMetres(plane, anchor, p, NAN).known());
    assert(!fromMetres(plane, anchor, p, 2., -.05).known());
    auto margin = [](double x, double, double) { return MetricColumn{.1 * x, x < .1 ? -.7 : .5}; };
    assert(std::abs(fromMetres(margin, {}, {0, 0, 0}, 1., .2).normal.x + .09950372) < 1.e-6);
    std::puts("PASS: existing metres field, moving level, shifted origin, wet-only slopes, missing tile, dry bed "
              "and force");
}
#else
int main()
{
    std::puts("FAIL no metric game-field adapter");
    return 1;
}
#endif
