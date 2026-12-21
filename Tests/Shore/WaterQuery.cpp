#include <cassert>
#include <cmath>
#include <cstdio>
#if __has_include("AFHydro.h")
#include "AFHydro.h"
using af::Point;
using namespace af::hydro;
int main()
{
    const Fluid earth{};
    // A project-owned source: no dependency on Environment, engine, registries or renderer.
    const auto tank = [](Point p, double seconds)
    {
        if (p.y > 50.f)
            return Sample::dry();
        if (p.x < 0.f)
            return Sample{};
        return Sample::column({p.x, p.y, float(seconds)}, {0, 0, 1}, {20, 0, 0}, float(seconds) - p.z, 170.f);
    };
    auto s = query(tank, {1, 0, -98}, 2.0);
    assert(s.known() && s.inside() && s.hasSurface() && s.surface.z == 2 && s.immersionCm == 100);
    assert(s.velocity.x == 20 && std::abs(gaugePa(s, earth) - 9806.65f) < .02f);
    assert(!query(tank, {1, 0, 3}, 2).inside() && !query(tank, {1, 0, -180}, 2).inside());
    assert(!query(tank, {-1, 0, 0}, 2).known());
    auto dry = query(tank, {1, 60, -100}, 2);
    assert(dry.known() && !dry.hasSurface() && !dry.inside());
    assert(!query(tank, {1, 0, 1}, NAN).known() && !query(tank, {NAN, 0, 0}, 0).known());
    auto enclosed = Sample::volume({10, 0, 0}, 50.f);
    assert(enclosed.inside() && !enclosed.hasSurface() && std::abs(gaugePa(enclosed, earth) - 4903.325f) < .01f);
    assert(!Sample::column({}, {}, {}, 1, 200).known());
    assert(!Sample::column({}, {0, 0, 1}, {}, 1, NAN).known());
    assert(!Sample::column({}, {0, 0, 1}, {}, 1, -2).known());
    auto malformed = [s](Point, double) mutable
    {
        s.velocity.z = NAN;
        return s;
    };
    assert(!query(malformed, {}, 0).known());
    std::puts("PASS stock-free water query: air, dry bank, invalid, bed and sealed volumes");
}
#else
int main()
{
    std::puts("FAIL no portable water query contract");
    return 1;
}
#endif
