#include <cassert>
#include <cstdio>
#include <cmath>
#if __has_include("AFSurfaceTraces.h")
#include "AFSurfaceTraces.h"
using af::hydro::Shallows;
using af::hydro::SurfaceTraces;
int main()
{
    Shallows patch;
    SurfaceTraces memory;
    assert(!memory.reset(patch));
    assert(patch.reset({72, 10, .1, 9.81, 12}));
    for (int y = 0; y < 10; ++y)
        for (int x = 0; x < 72; ++x)
            assert(patch.setCell(x, y, -.4, 0, 1.2, 0, x == 70));
    assert(memory.reset(patch));
    for (int i = 0; i < 60; ++i)
        assert(memory.step(patch, 1.f / 60));
    assert(memory.peak() == 0); // advection alone makes no bubbles
    assert(memory.emit(13, 5, 1.f));
    for (int i = 0; i < 30; ++i)
        assert(memory.step(patch, 1.f / 60));
    float sum = 0, avg = 0;
    for (int i = 0; i < 72; ++i)
    {
        const float f = memory.at(i, 5);
        avg += i * f;
        sum += f;
    }
    assert(sum > .25f && sum < 1 && std::abs(avg / sum - 19.f) < .03f);
    assert(!memory.step(patch, NAN) && !memory.step(patch, .2f) && !memory.emit(800, 0, 1));
    const float prior = memory.at(19, 5);
    assert(prior > 0 && !memory.emit(19, 5, NAN) && memory.at(19, 5) == prior);
    assert(memory.reset(patch));
    for (int y = 0; y < 10; ++y)
        for (int i = 0; i < 72; ++i)
            assert(patch.setCell(i, y, i > 60 ? 1. : -.09, 0, i < 30 ? 1.5 : -.8, 0, i == 42));
    for (int i = 0; i < 15; ++i)
        assert(memory.step(patch, 1.f / 60));
    float peak = memory.peak();
    assert(memory.at(29, 4) > .1f && memory.at(15, 4) == 0 && memory.at(42, 4) == 0 && memory.at(61, 5) == 0);
    for (int y = 0; y < 10; ++y)
        for (int i = 0; i < 72; ++i)
            assert(patch.setCell(i, y, -.4, 0));
    for (int i = 0; i < 300; ++i)
        assert(memory.step(patch, 1.f / 60));
    assert(memory.peak() < .01f);
    assert(patch.reset({72, 10, .2, 9.81, 12}) && !memory.step(patch, 1.f / 60));
    std::printf("PASS advected aeration: +%.3f cells, %.3f retained, convergence %.3f -> %.6f\n", avg / sum - 13,
                sum, peak, memory.peak());
}
#else
int main()
{
    std::puts("FAIL no advected aeration history");
    return 1;
}
#endif
