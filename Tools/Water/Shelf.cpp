// Offline top-down rasterizer for two textured, Y-up survey meshes. All positions are metres.
#include <algorithm>
#include <cmath>
#include <cstdint>

namespace
{
struct Vertex
{
    float x, y, z, u, v, light;
};
struct Pixel
{
    float z, r, g, b, light;
};
} // namespace
extern "C" void projectShelf(int side, int resolution, int triangles, const uint32_t* indices,
                             const Vertex* vertices, const uint8_t* rgb, Pixel* output)
{
    for (int i = 0; i < triangles; ++i)
    {
        Vertex a = vertices[*indices++], b = vertices[*indices++], c = vertices[*indices++];
        const float ax = b.x - a.x, ay = b.y - a.y, bx = c.x - a.x, by = c.y - a.y;
        const float det = ax * by - bx * ay;
        if (std::abs(det) < 1.e-7f)
            continue;
        const int firstX = std::max(0, int(std::ceil(std::min({a.x, b.x, c.x}))));
        const int lastX = std::min(side - 1, int(std::floor(std::max({a.x, b.x, c.x}))));
        const int firstY = std::max(0, int(std::ceil(std::min({a.y, b.y, c.y}))));
        const int lastY = std::min(side - 1, int(std::floor(std::max({a.y, b.y, c.y}))));
        for (int y = firstY; y <= lastY; ++y)
            for (int x = firstX; x <= lastX; ++x)
            {
                float w = ((x - a.x) * by - (y - a.y) * bx) / det, k = (ax * (y - a.y) - ay * (x - a.x)) / det,
                      q = 1 - w - k;
                if (std::min({q, w, k}) < -1.e-6f)
                    continue;
                auto& target = output[side * y + x];
                float z = a.z * q + b.z * w + c.z * k;
                if (z <= target.z)
                    continue;
                const int tx = std::clamp(int((a.u * q + b.u * w + c.u * k) * resolution), 0, resolution - 1);
                const int ty = std::clamp(int((a.v * q + b.v * w + c.v * k) * resolution), 0, resolution - 1);
                const auto* src = rgb + 3 * (resolution * ty + tx);
                target = {z, src[0] / 255.f, src[1] / 255.f, src[2] / 255.f,
                          std::clamp(a.light * q + b.light * w + c.light * k, 0.f, 1.f)};
            }
    }
}

// A soft visibility and a very short-range horizon term; outside the survey, assume open sky.
extern "C" void shadeShelf(int side, float dx, const Pixel* p, float* aoLight, float azimuth, float elevation)
{
    auto sample = [&](int x, int y) { return x < 0 || y < 0 || x >= side || y >= side ? -1.f : p[y * side + x].z; };
    const float fall = std::tan(elevation) * dx;
    int hx[9][7], hy[9][7], ox[450], oy[450];
    for (int i = 0; i < 450; ++i)
    {
        ox[i] = std::lround(i * std::cos(azimuth));
        oy[i] = std::lround(i * std::sin(azimuth));
    }
    for (int i = 0; i < 9; ++i)
        for (int j = 0; j < 7; ++j)
        {
            hx[i][j] = std::lround((1 << j) * std::cos(i * 6.283185f / 9));
            hy[i][j] = std::lround((1 << j) * std::sin(i * 6.283185f / 9));
        }
    for (int y = 0; y < side; ++y)
        for (int x = 0; x < side; ++x)
        {
            float z = std::max(-.15f, p[side * y + x].z), ao = 0;
            for (int i = 0; i < 9; ++i)
            {
                float rise = 0;
                for (int j = 0; j < 7; ++j)
                    rise = std::max(rise, (sample(x + hx[i][j], y + hy[i][j]) - z - .004f) / (dx * (1 << j)));
                ao += rise / std::sqrt(1.f + rise * rise);
            }
            float light = 1;
            for (int i = 2; i < 450 && light > 0; i += 1 + i / 40)
            {
                const float softness = .009f + .012f * i * dx;
                const float clearance = z + fall * i + .005f - sample(x + ox[i], y + oy[i]);
                light = std::min(light, .5f + clearance / softness);
            }
            *aoLight++ = 1 - ao / 9;
            *aoLight++ = std::clamp(light, 0.f, 1.f);
        }
}
