#include <cassert>
#include <cmath>
#include <cstdio>
#if __has_include("AFReach.h")
#include "AFReach.h"
using af::Point;
using namespace af::hydro;
int main()
{
    const Fluid earth{};
    Reach r;
    assert(!query(r, {}, 0).known());
    assert(r.configure(earth, {{0, 0, 50}, 200, 60}, {{1000, 0, 0}, 100, 40}, 1.2f));
    assert(!query(r, {-2, 0, 0}, 0).known());
    assert(query(r, {1000, 110, -5}, 0).domain == Domain::Dry);
    assert(!query(r, {1010, 0, -5}, 0).known());
    for (int x : {0, 500, 1000})
    {
        double flux = 0;
        for (int i = -200; i < 200; ++i)
        {
            auto s = query(r, {float(x), float(i) + .5f, -20}, 0);
            if (s.hasSurface())
                flux += s.depthCm * s.velocity.x * 1.e-6;
        }
        assert(std::abs(flux - 1.2) < 1.e-5);
    }
    auto upper = query(r, {0, 0, 40}, 0);
    auto lower = query(r, {1000, 0, -10}, 0);
    assert(lower.velocity.x > upper.velocity.x * 2.f && lower.inside());
    assert(lower.normal.x > 0 && std::abs(lower.velocity.dot(lower.normal)) < .001f);
    assert(!r.configure(earth, {{0, 0, 10}, 2, 3}, {{0, 0, -10}, 5, 8}, 1.f));
    assert(!r.configure(earth, {{0, 0, 10}, 2, 3}, {{100, 0, -10}, 5, 8}, NAN));
    assert(query(r, {1000, 0, -10}, 0).inside());
    // A column parallel to gravity stays at the same station, even at a short reach's ends.
    Fluid tilted = earth;
    tilted.gravityCmS2 = {-500, -500, -500};
    Reach channel;
    const Section start{{}, 60, 500}, end{{30, 0, 0}, 60, 500};
    assert(channel.configure(tilted, start, end, .1f));
    for (float d : {-150.f, -175.f, -180.f, -200.f})
    {
        const Point down{d, d, d};
        assert(query(channel, down, 0).inside());
        assert(query(channel, end.surface + down, 0).inside());
        assert(!query(channel, down - Point{.001f, 0, 0}, 0).known());
        assert(!query(channel, end.surface + down + Point{.001f, 0, 0}, 0).known());
    }
    assert(!query(channel, {-300, -300, -300}, 0).inside());
    assert(query(channel, {15, 50, -50}, 0).domain == Domain::Dry);
    assert(!channel.configure(tilted, start, {{30, 30, 30}, 60, 500}, .1f));
    assert(!channel.configure(tilted, start, {{30, 30, 0}, 60, 500}, .1f));
    // Unequal components: normalizing gravity in float can shift an exact column off its section.
    tilted.gravityCmS2 = {-450, -100, -700};
    assert(channel.configure(tilted, start, end, .1f));
    const Point belowStart{-261, -58, -406}; // exactly 0.58 times gravity
    const Point belowEnd = end.surface + belowStart;
    const Point step{.001f, 0, 0};
    assert(query(channel, belowStart, 0).inside());
    assert(query(channel, belowEnd, 0).inside());
    assert(query(channel, belowStart + step, 0).inside());
    assert(query(channel, belowEnd - step, 0).inside());
    assert(!query(channel, belowStart - step, 0).known());
    assert(!query(channel, belowEnd + step, 0).known());
    // Reverse the reach. Subtracting this origin in float loses its fractional part at the far column.
    assert(channel.configure(tilted, {{31.99999f, 0, 0}, 60, 500}, end, .1f));
    assert(query(channel, belowEnd, 0).inside());
    assert(query(channel, belowEnd + step, 0).inside());
    assert(!query(channel, belowEnd - step, 0).known());
    // Match Fluid::up()'s vertical fallback when gravity has no usable direction.
    for (float g : {0.f, 1.e-6f})
    {
        tilted.gravityCmS2 = {g, 0, 0};
        assert(channel.configure(tilted, start, end, .1f));
        assert(query(channel, {30, 0, -400}, 0).inside());
    }
    const auto at = r({1000, 0, 0}, 1);
    Sheet sheet;
    assert(sheet.configure(earth, at.surface, at.velocity, 100, 1.2f, 250));
    auto hit = sheet.at(sheet.flightSeconds());
    assert(hit.valid && std::abs(hit.position.z + 250) < .001f && hit.position.x > 1000);
    assert(!sheet.at(-.15f).valid && !sheet.at(sheet.flightSeconds() + .001f).valid);
    auto lip = sheet.at(0);
    assert(hit.thicknessCm < lip.thicknessCm);
    for (auto jet : {lip, sheet.at(.3f), hit})
        assert(std::abs(jet.thicknessCm * jet.widthCm * jet.velocity.norm() * 1.e-6f - 1.2f) < 1.e-5f);
    Fluid moon = earth;
    moon.gravityCmS2 = {0, -245.16625f, 0};
    assert(sheet.configure(moon, {}, {300, 0, 0}, 100, .6f, 250));
    auto lunar = sheet.at(sheet.flightSeconds());
    assert(lunar.valid && std::abs(lunar.position.y + 250) < .001f && lunar.position.x > 400);
    assert(!sheet.configure(moon, {}, {}, 10, .1f, 100));
    assert(!sheet.configure(moon, {}, {1, 2, 3}, 10, .1f, -50));
    std::printf("PASS conserved channel, dry banks, ballistic fall and liquid flux; speeds %.3f -> %.3f cm/s\n",
                upper.velocity.x, lower.velocity.x);
}
#else
int main()
{
    std::puts("FAIL no reach and sheet sampler");
    return 1;
}
#endif
