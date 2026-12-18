#include <cassert>
#include <cstdio>
#if __has_include("AFWater.h")
#include "AFWater.h"
using namespace af;
int main()
{
    WaterState cotton, tech;
    WaterField field;
    field.level = -8;
    assert(field.submerged(-19) == 1 && !field.submerged(100));
    for (int i = 0; i < 240; ++i)
    {
        cotton.advance(1.f / 120, 1, Material::Cotton);
        tech.advance(1.f / 120, 1, Material::Shell);
    }
    assert(cotton.moisture > .9f && cotton.load(Material::Cotton) > tech.load(Material::Shell));
    auto wet = cotton;
    for (int i = 0; i < 360; ++i)
    {
        cotton.advance(1.f / 120, 0, Material::Cotton);
        tech.advance(1.f / 120, 0, Material::Shell);
    }
    assert(cotton.moisture > tech.moisture && cotton.moisture < wet.moisture && cotton.moisture > .55f);
    for (int i = 0; i < 90; ++i)
        wet.advance(1.f / 30, 0, Material::Cotton);
    assert(std::abs(wet.moisture - cotton.moisture) < .0001);
    Wake wake;
    wake.impulse({20, 20, 0}, .8f);
    float high = 0;
    for (int i = 0; i < 240; ++i)
    {
        wake.advance(1.f / 120);
        high = std::max(high, std::abs(wake.sample(48, 20)));
    }
    assert(high > .005f);
    for (int i = 0; i < 1080; ++i)
        wake.advance(1.f / 120);
    assert(wake.energy() < .005f);
    printf("PASS propagation %.4f, residual %.6f; cotton %.3f, shell %.3f\n", high, wake.energy(), cotton.moisture,
           tech.moisture);
}
#else
int main()
{
    puts("FAIL no waterline, absorbency or wake solver");
    return 1;
}
#endif
