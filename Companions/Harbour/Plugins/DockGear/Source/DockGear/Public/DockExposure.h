#pragma once
#include "AFSorption.h"
#include <cstdint>

namespace dock
{
// One outstanding observation. Stock material curves; game-owned inputs, storage and clock policy.
class Exposure
{
public:
    bool queue(std::int64_t id, float wetFraction, float airSpeedCmS)
    {
        if (staged >= 0 || id <= last || !(wetFraction >= 0 && wetFraction <= 1)
            || !(airSpeedCmS >= 0 && airSpeedCmS <= 1.e6f))
            return false;
        staged = id;
        cover = wetFraction;
        air = airSpeedCmS;
        return true;
    }
    void cancel() { staged = -1; }
    bool canAdvance(float seconds) const { return staged >= 0 && seconds > 0 && seconds <= .125f; }
    void commit(float seconds)
    {
        if (!canAdvance(seconds))
            return;
        cloth.advance(seconds, cover, af::Material::Cotton, air);
        coat.advance(seconds, cover, af::Material::Shell, air);
        last = staged;
        cancel();
    }
    std::int64_t lastId() const { return last; }
    float cotton() const { return cloth.moisture; }
    float shell() const { return coat.moisture; }
    float cottonLoad() const { return cloth.load(af::Material::Cotton); }
    float shellLoad() const { return coat.load(af::Material::Shell); }

private:
    af::WaterState cloth{}, coat{};
    std::int64_t last = -1, staged = -1;
    float cover = 0, air = 0;
};
} // namespace dock
