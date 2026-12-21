// A broken, finite water curtain should thin, roll over and disappear, not stay a cone.
#include <cassert>
#include <cstdio>
#include <cmath>
#if __has_include("../../Source/Afterform/ShoalSheet.h")
#include "../../Source/Afterform/ShoalSheet.h"
int main()
{
    using namespace station;
    for (int lod = 0; lod < 3; ++lod)
    {
        int slices = Crown::slices(lod), bands = Crown::bands(lod);
        assert(slices >= 80 && bands >= 4 && slices * bands <= 1800);
        float maxJump = 0, peak = 0;
        int gaps = 0, highlights = 0, bowed = 0;
        for (int i = 0; i < slices; ++i)
        {
            auto s = Crown::section(i, slices, .156f, .69f);
            auto root = s.at(0), midpoint = s.at(.5f), crest = s.at(1.f);
            assert(std::abs(root.r - s.base) < .0001f && root.t == 0 && std::abs(crest.t - 1.f) < .0001f);
            assert(std::abs(root.r - s.base) < .001f && crest.r > root.r);
            if (midpoint.r + 1.2f < .5f * (root.r + crest.r))
                ++bowed;
            if (crest.alpha < .06f)
                ++gaps;
            if (crest.alpha > .27f)
                ++highlights;
            peak = std::max(peak, s.rise);
            for (int j = 0; j <= bands; ++j)
            {
                auto a = s.at(float(j) / bands);
                assert(a.r > 0 && a.r < 39 && a.alpha >= 0 && a.alpha <= 1 && a.light >= 0 && a.light <= 1);
            }
            auto next = Crown::section(i + 1, slices, .156f, .69f);
            maxJump = std::max(maxJump, std::abs(s.rise - next.rise));
        }
        auto x = Crown::section(0, slices, .156f, .69f), y = Crown::section(slices, slices, .156f, .69f);
        assert(std::abs(x.rise - y.rise) < .00001f && std::abs(x.dx - y.dx) < .00001f);
        assert(peak > 12 && peak < 25 && maxJump < 6.4f);
        // A 13 cm radius disturbance should send individual beads, not a
        // continuous wall, above the lip. Require open windows below the rim.
        int windows = 0;
        for (int i = 0; i < slices; ++i)
        {
            auto s = Crown::section(i, slices, .156f, .69f);
            if (s.at(.52f).alpha < .07f && s.at(.9f).alpha > .19f)
                ++windows;
        }
        std::printf("sheet apex %.3f, thin windows %d/%d\n", peak, windows, slices);
        std::fflush(stdout);
        assert(peak < 17.f && windows > slices / 24 && windows < slices / 2 && "solid petal curtain");
        assert(gaps > slices / 20 && highlights > slices / 10 && bowed > slices / 2);
        for (float t : {0.f, .45f, -1.f})
            for (int i = 0; i < slices; ++i)
            {
                auto s = Crown::section(i, slices, t, 1.3f);
                assert(s.at(.48f).alpha == 0);
            }
        std::printf("%d x %d curtain: apex %.2f cm, %d gaps and %d bright lobes\n", slices, bands, peak, gaps,
                    highlights);
    }
    // A rotating radial template had no tangential motion. The stretched rim
    // should lean both ways, but the root footprint must remain attached.
    for (int lod = 0; lod < 3; ++lod)
        for (int launch = 1; launch <= 37; ++launch)
        {
            float left = 0, right = 0;
            const int count = Crown::slices(lod);
            for (int i = 0; i < count; ++i)
            {
                auto wall = Crown::section(i, count, .15f, .69f * launch);
                const float along = wall.at(1.f).cross;
                assert(wall.at(0.f).cross == 0.f && std::abs(along) < 2.8f);
                auto adjacent = Crown::section(i + 1, count, .15f, .69f * launch);
                auto next = adjacent.at(1.f);
                const float outX = adjacent.dx * next.r - adjacent.dy * next.cross;
                const float outY = adjacent.dy * next.r + adjacent.dx * next.cross;
                const float hereX = wall.dx * wall.at(1.f).r - wall.dy * along;
                const float hereY = wall.dy * wall.at(1.f).r + wall.dx * along;
                assert(hereX * outY - hereY * outX > 0.f && "folded sheet");
                left = std::min(left, along);
                right = std::max(right, along);
            }
            assert(left < -.64f && right > .64f && "purely radial crest");
        }
    // A weak second contact must not move or rotate an airborne sheet.
    Crown::Event event;
    assert(!event.active(0.));
    assert(event.start(1.8f, 4., 1));
    const float phase = event.phase;
    assert(!event.start(.53f, 4.1, 2));
    assert(!event.start(NAN, 4.17, 3) && event.phase == phase);
    assert(!event.active(3.9) && event.active(4.2) && !event.active(4.5));
    assert(std::abs(event.age(4.2) - .2) < 1.e-6);
    assert(event.start(1.8f, 4.3, 4) && event.phase != phase);
    event = {};
    assert(!event.active(4.31));
    // Rotating the same perfect ring at each launch used to reproduce the same lobes and rim.
    // Two impacts must differ even after removing a pure rotation, without relaxing the seam.
    constexpr int n = 200;
    for (float time : {.088f, .156f, .226f})
    {
        double best = 1.e9;
        for (int shift = 0; shift < n; ++shift)
        {
            double sum = 0;
            for (int i = 0; i < n; ++i)
            {
                auto a = Crown::section(i, n, time, .69f);
                auto b = Crown::section(i + shift, n, time, 1.38f);
                sum += std::abs(a.rise - b.rise);
            }
            best = std::min(best, sum / n);
        }
        std::printf("Best rotation mean crest separation at %.3f s: %.4f cm\n", time, best);
        std::fflush(stdout);
        assert(best > .95 && best < 8.0);
    }
    std::puts("PASS: curved impact film, distinct launches, coherent seam, dry gaps and finite collapse");
}
#else
int main()
{
    std::puts("FAIL no evolving impact sheet");
    return 1;
}
#endif
