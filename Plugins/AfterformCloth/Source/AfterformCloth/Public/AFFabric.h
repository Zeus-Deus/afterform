#pragma once
#include "AFWeave.h"
#include "AFSorption.h"
namespace af
{
// No environment plugin required. Supply a water height from any game or an explicit moisture value.
struct FabricBath
{
    Material kind = Material::Cotton;
    bool enabled = false, soaked = false;
    float waterline = 0, airSpeed = 0, uniform = 0;
    void coat(Node& node, WaterState& state, float height, float dt) const
    {
        const bool valid = enabled && std::isfinite(waterline) && std::isfinite(height);
        node.immersed = valid ? WaterField{waterline}.submerged(height) : 0.f;
        if (valid || soaked)
            state.advance(dt, soaked ? 1.f : node.immersed, kind, airSpeed);
        else
            state.moisture = std::isfinite(uniform) ? sat(uniform) : 0.f;
        node.wet = state.moisture;
        node.mass = state.load(kind);
        node.adhesion = material(kind).adhesion;
    }
};
} // namespace af
