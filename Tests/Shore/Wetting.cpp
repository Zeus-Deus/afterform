#include "AFWater.h"
#include <cassert>
#include <cmath>
#include <cstdio>
using namespace af;

// A world-relative moving cross section must leave a short-lived crest at its
// boundary, not a permanent patch of foam at the centre or on the whole lake.
int main()
{
    Wake a;
    assert(!a.displace({0, 0, -12}, {0, 0, -10}, 4, 4, 0, 1.f / 60));
    assert(!a.displace({0, 0, -5}, {0, 0, 5}, 0, 3, 0, 1.f / 60));
    assert(!a.displace({0, 0, 0}, {NAN, 0, 0}, 5, 8, 0, 1.f / 60));
    assert(!a.displace({0, 0, 0}, {0, 0, 0}, 10, 14, 0, 1.f / 60));
    assert(!a.displace({0, 0, 0}, {0, 0, 0}, 10, 14, 0, 0));
    assert(a.energy() == 0 && a.foamAt(0, 0) == 0);
    float best = 0;
    for (int i = 1; i <= 27; ++i)
    {
        const float h = i * .6f - 11;
        assert(a.displace({-0.4f, 0, h - .6f}, {0, 0, h}, 12.f, 18.f, 0, 1.f / 60));
        a.advance(1.f / 60);
        best = std::max(best, a.foamAt(12, 0));
    }
    const float energy = a.energy();
    assert(energy > .24f && energy < 4.96f && best > .28f && best <= 1.f);
    assert(a.foamAt(54, 0) == 0 && a.foamAt(12, 0) > a.foamAt(0, 0));
    assert(a.foamAt(-4e20f, 0) == 0 && !a.displace({0, 0, -10}, {0, 0, 2}, 1e12f, 12, 0, .03f));
    for (int i = 0; i < 240; ++i)
        a.advance(1.f / 60);
    assert(a.foamAt(12, 0) < .005f && a.energy() < energy * .2f);
    printf("PASS local moving contact, peak froth %.3f, surface %.3f cm; decays after exit.\n", best, energy);
}
