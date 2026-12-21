#pragma once
#include <cmath>

namespace station
{
// One fixed drawing lattice per budget; no CPU mesh deformation or triangle rebuild per frame.
// Local patch has two edges per simulation interval. Continue out through the driven band,
// then space the optical-only offshore rows more widely. Quantities in metres.
struct SurfaceGrid
{
    explicit SurfaceGrid(int quality) : half(quality == 0 ? 48 : quality == 1 ? 96 : 144) {}
    int nx() const { return 3 * half + 35; }
    int ny() const { return 3 * half + 65; }
    float x(int i) const
    {
        if (i == 0)
            return -7.2f;
        if (i <= 2 * half + 1)
            return (i - half - 1) * (4.8f / half);
        if (i <= 3 * half + 1)
            return 4.8f + (i - 2 * half - 1) * (9.6f / half);
        return 14.4f + outer(i - 3 * half - 1);
    }
    float y(int j) const
    {
        const int offset = j - ny() / 2;
        const int row = std::abs(offset);
        const float extent = row <= half           ? row * (4.8f / half)
                             : row <= half * 3 / 2 ? 4.8f + (row - half) * (9.6f / half)
                                                   : 9.6f + outer(row - half * 3 / 2);
        return offset < 0 ? -extent : extent;
    }

private:
    static float outer(int i) { return .32f * (std::exp(.26f * i) - 1.f); }
    int half;
};
} // namespace station
