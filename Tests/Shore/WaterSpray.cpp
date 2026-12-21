#include <cassert>
#include <cstdio>
#include <cmath>
#if __has_include("AFSpray.h")
#include "AFSpray.h"
using af::Point;
using namespace af::hydro;
int main()
{
    const Fluid world{{0, 0, -1000}};
    const AirParcel launch{{0, 0, 8}, {10, 0, 200}};
    const auto peak = flight(launch, world, .2);
    assert(peak.valid && std::abs(peak.position.z - 28) < 1.e-5 && std::abs(peak.velocity.z) < 1.e-4);
    auto back = flight(launch, world, .4);
    assert(back.valid && std::abs(back.position.z - 8) < 1.e-4);
    auto half = flight(launch, world, .2, {}, .00000008f);
    assert(half.valid && (half.position - peak.position).norm() < 1.e-4f);
    for (float drag : {0.f, .04f, .8f, 4.f, 36.f})
    {
        Point wind{31, -61, 7};
        auto p = flight(launch, world, .14, wind, drag);
        auto q = flight({p.position, p.velocity}, world, .23, wind, drag);
        auto ref = flight(launch, world, .37, wind, drag);
        assert(p.valid && q.valid && ref.valid && (ref.position - q.position).norm() < .0001f
               && (ref.velocity - q.velocity).norm() < .0001f);
        if (drag > 0)
            assert(ref.position.y < 0 && ref.velocity.x > launch.velocity.x);
    }
    auto wall = flight({{1, 2, 3}, {0, 0, 120}}, {{-600, 800, 0}}, .5);
    assert(wall.valid && (wall.position - Point{-74, 102, 63}).norm() < 1.e-5f);
    auto moon = flight(launch, {{0, 0, 0}}, 1.);
    assert(moon.valid && moon.position.z == 208.f);
    assert(!flight(launch, world, -.1).valid && !flight(launch, world, NAN).valid);
    assert(!flight(launch, world, 1., {0, INFINITY, 0}).valid && !flight(launch, world, .3, {}, -1).valid);
    assert(!flight({{0, 0, 0}, {NAN, 0, 0}}, world, 0).valid);
    std::puts("PASS airborne response: gravity, apex, return, time partition, crosswind and near-zero drag");
}
#else
int main()
{
    std::puts("FAIL no portable spray trajectory");
    return 1;
}
#endif
