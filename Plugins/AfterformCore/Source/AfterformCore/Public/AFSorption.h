#pragma once
#include "AFContactFrame.h"
namespace af
{
// Visual and animation response curves, not calibrated fluid or fabric measurements.
enum class Material
{
    Cotton,
    Shell,
    Hair,
    Skin
};
struct Sorption
{
    float uptake, evaporation, addedMass, adhesion, transmission;
};
constexpr Sorption material(Material m)
{
    switch (m)
    {
    case Material::Cotton:
        return {5.4f, .058f, .78f, .86f, .51f};
    case Material::Shell:
        return {3.8f, .68f, .08f, .12f, .035f};
    case Material::Hair:
        return {6.1f, .109f, .42f, .61f, 0};
    default:
        return {7.f, .14f, .01f, .13f, 0};
    }
}
struct WaterState
{
    float moisture = 0;
    void advance(float dt, float submerged, Material kind, float airflow = 0)
    {
        if (!(dt > 0) || !std::isfinite(dt + submerged + airflow))
            return;
        auto m = material(kind);
        submerged = sat(submerged);
        float a = m.uptake * submerged, b = m.evaporation * (1 - submerged) * (1 + .5f * sat(airflow / 200.f));
        float equilibrium = a / (a + b);
        moisture = sat(equilibrium + (moisture - equilibrium) * std::exp(-dt * (a + b)));
    }
    float load(Material m) const { return 1 + material(m).addedMass * moisture; }
};
struct WaterField
{
    float level = -8;
    Point wind{};
    float submerged(float height) const { return ease(.5f + (level - height) * .25f); }
};
} // namespace af
