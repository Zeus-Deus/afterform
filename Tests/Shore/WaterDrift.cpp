#include "AFWakePatch.h"
#include <cassert>
#include <cmath>
#include <cstdio>
using namespace af::hydro;
int main()
{
    const Fluid earth{};
    WakePatch a, b;
    const PatchSettings settings{81, 480, 32};
    assert(a.configure({}, earth, settings) && b.configure({}, earth, settings));
    const float dt = 1.f / 60;
    a.impact({}, 1.f);
    b.impact({}, 1.f);
    for (int i = 1; i <= 16; ++i)
    {
        assert(a.advance(dt) && b.advance(dt, {360, 0, 0}));
        for (int j = -3; j <= 3; ++j)
            for (int k = -3; k <= 3; ++k)
            {
                auto c = a.read({6.f * j, 6.f * k, 0}), d = b.read({6.f * (j + i), 6.f * k, 0});
                assert(std::abs(c.heightCm - d.heightCm) < .001f && std::abs(c.foam - d.foam) < .0001f);
            }
    }
    Fluid slush{};
    slush.kinematicViscosityM2S = .02319f;
    WakePatch visc;
    assert(visc.configure({}, slush, {81, 480, 32}));
    visc.impact({}, .1f, 2.f);
    float largest = 0;
    for (int i = 0; i < 600; ++i)
    {
        assert(visc.advance(.0185f));
        largest = std::max(largest, visc.peakCm());
    }
    std::printf("high viscosity trial peak %.4f cm, final %.5f cm\n", largest, visc.peakCm());
    assert(!visc.active() && largest < 1.f);
    Fluid moon = earth;
    moon.gravityCmS2 = {0, -500, 0};
    WakePatch world;
    assert(world.configure({0, 600, 0}, moon, {41, 480, 32}));
    assert(world.impact({0, 600, 60}, 1));
    world.advance(dt);
    assert(world.read({0, 600, 60}).heightCm > .1f && world.read({0, 600, -60}).heightCm == 0);
    assert(!world.canAdvance(.016f, {NAN, 0, 0}));
    assert(!world.configure({}, earth, {257, 16, 1.e5f}));
    std::puts("PASS current advection, high viscosity stability and rotated patch");
}
