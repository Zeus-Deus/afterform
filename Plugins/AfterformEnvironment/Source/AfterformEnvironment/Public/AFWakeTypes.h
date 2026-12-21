#pragma once
#include "AFWaterContact.h"

namespace af::hydro
{
struct WakeCell
{
    float heightCm = 0, rateCmS = 0, foam = 0;
};

struct PatchSettings
{
    unsigned side = 81; // odd. Width is the distance between the first and last sample, not the texture width.
    float widthCm = 480, columnCm = 32, dampingPerS = 1.65f, foamDecayPerS = 3.4f, limitCm = 8;
};
} // namespace af::hydro
