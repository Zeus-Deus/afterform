#include <cassert>
#include <cmath>
#include <cstdio>
#if __has_include("AFWaterFilm.h")
#include "AFWaterFilm.h"
using af::Material;
using af::Point;
using namespace af::hydro;
int main()
{
    const auto wet = Sample::column({}, {0, 0, 1}, {}, 7, 80);
    const auto dry = Sample::dry();
    auto cotton = Retention::from(Material::Cotton), shell = Retention::from(Material::Shell);
    Film skin, quick, coarse;
    for (int i = 0; i < 120; ++i)
    {
        assert(skin.step(wet, cotton, 1.f / 60));
        assert(quick.step(wet, shell, 1.f / 60));
        if (i % 4 == 0)
            assert(coarse.step(wet, cotton, 1.f / 15));
    }
    assert(skin.moisture > .99f && quick.moisture > .98f && skin.surface > .9f);
    assert(std::abs(skin.moisture - coarse.moisture) < .00001f);
    auto copy = skin;
    auto wind = skin;
    assert(!skin.step({}, cotton, .1f) && !skin.step(wet, cotton, 0));
    assert(skin.moisture == copy.moisture && skin.surface == copy.surface);
    for (int i = 0; i < 240; ++i)
    {
        skin.step(dry, cotton, 1.f / 60);
        quick.step(dry, shell, 1.f / 60);
        wind.step(dry, cotton, 1.f / 60, 500);
        if (i % 4 == 0)
            coarse.step(dry, cotton, 1.f / 15);
    }
    assert(skin.moisture > .7f && quick.moisture < .11f && wind.moisture < skin.moisture);
    assert(std::abs(skin.moisture - coarse.moisture) < .00001f && skin.surface < .01f);
    Film stone;
    Retention custom{.5f, .2f, 10.f, 2.f};
    for (int i = 0; i < 60; ++i)
        assert(stone.step(dry, custom, 1.f / 60, 0, .5f));
    assert(stone.surface > stone.moisture && stone.moisture > 0);
    auto old = stone;
    custom.uptake = -1;
    assert(!stone.step(wet, custom, .1f) && old.moisture == stone.moisture);
    Film below;
    assert(below.step(Sample::volume({}, 40), cotton, .1f) && below.surface > 0);
    std::printf("PASS wet history: retained %.4f, shell %.4f, airflow %.4f, film %.6f\n", skin.moisture,
                quick.moisture, wind.moisture, skin.surface);
}
#else
int main()
{
    std::puts("FAIL no independent surface / retained water memory");
    return 1;
}
#endif
