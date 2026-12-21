#pragma once
#include "AFHydro.h"
#include "AFSorption.h"

namespace af::hydro
{
// Response curves in inverse seconds. Game controls what retained water does to colour, friction,
// garment load, etc. One history per material point, whether a world tile or a moving body.
struct Retention
{
    float uptake = 5.4f, evaporation = .058f, coat = 18.f, drain = 2.3f;
    static Retention from(Material kind)
    {
        const Sorption m = material(kind);
        return {m.uptake, m.evaporation};
    }
    bool valid() const
    {
        for (auto v : {uptake, evaporation, coat, drain})
            if (!(v >= 0 && v <= 1.e5f))
                return false;
        return true;
    }
};

struct Film
{
    float moisture = 0, surface = 0;
    bool step(const Sample& water, Retention rates, float dt, float airSpeedCmS = 0, float spray = 0)
    {
        if (!water.valid() || !rates.valid()
            || !(dt > 0 && dt <= .125f && airSpeedCmS >= 0 && std::isfinite(airSpeedCmS) && spray >= 0 && spray <= 1
                 && moisture >= 0 && moisture <= 1 && surface >= 0 && surface <= 1))
            return false;
        const float amount = water.inside() ? 1.f : spray;
        const float air = (1 - amount) * (1.f + .5f * sat(airSpeedCmS / 200));
        auto change = [&](float value, float in, float out)
        {
            const float a = amount * in, b = air * out;
            if (!(a + b > 0))
                return value;
            const float target = a / (a + b);
            return sat(value + (target - value) * -std::expm1(-dt * (a + b)));
        };
        moisture = change(moisture, rates.uptake, rates.evaporation);
        surface = change(surface, rates.coat, rates.drain);
        return true;
    }
};
} // namespace af::hydro
