#pragma once
#include "ShoalLens.h"
namespace station
{
// View across the water plane: same right axis, opposite pitch, a little extra field for chop.
// This camera only sees the game's rock geometry. Nothing feeds its output back into simulation.
struct MirrorLens
{
    af::Point eye, forward, right, up;
    int nx, ny;
    float width;
    af::Point project(af::Point p) const
    {
        const auto d = p - eye;
        const float z = d.dot(forward);
        if (!(z > 0))
            return {-1, -1, 0};
        const float scale = .5f / (width * z);
        return {.5f + d.dot(right) * scale, .5f - d.dot(up) * scale * float(nx) / ny, z};
    }
    af::Point reconstruct(af::Point uvz) const
    {
        return eye
               + (forward + (right * (2.f * uvz.x - 1) + up * ((1.f - 2.f * uvz.y) * float(ny) / nx)) * width)
                     * uvz.z;
    }
};
inline MirrorLens mirror(const Lens& c, float aspect)
{
    // Fixed pixel cap, independent of screen supersampling. Preserve vertical compositions.
    constexpr int longSide = 1152;
    const float ratio = std::clamp(aspect, .25f, 4.f);
    const int w = ratio >= 1.f ? longSide : int(std::lround(longSide * ratio));
    const int h = ratio <= 1.f ? longSide : int(std::lround(longSide / ratio));
    auto eye = c.eye, f = c.forward;
    eye.z = -eye.z;
    f.z = -f.z;
    return {eye, f, c.right, f.cross(c.right), w, h, c.lens * 1.41f};
}
} // namespace station
