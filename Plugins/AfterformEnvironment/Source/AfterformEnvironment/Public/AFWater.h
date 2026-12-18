#pragma once
#include "AFSorption.h"
#include <array>

namespace af
{
// Small, local linear gravity-wave patch. A sponge at the rim absorbs the
// wake before joining the artist's far-field swells. Bounded by construction.
struct Wake
{
    static constexpr int N = 81;
    static constexpr float spacing = 6.f;
    using Grid = std::array<float, N * N>;
    Grid height{}, velocity{}, froth{};
    // Horizontal section of an ellipsoid in patch coordinates. Sample at the
    // midpoint of the step, so entry and exit work independently of direction.
    // This is a shallow surface response, not a volumetric fluid simulation.
    bool displace(Point previous, Point current, float radiusX, float radiusY, float level, float dt)
    {
        if (!previous.finite() || !current.finite() || !std::isfinite(level)
            || !(dt > 0 && dt <= .125f && radiusX >= 1 && radiusX <= 96 && radiusY >= 1 && radiusY <= 96))
            return false;
        const Point motion = current - previous;
        const float distance = motion.norm();
        if (!(distance > .0001f && distance < 96.f))
            return false; // No contacts on a teleport or a stationary object.
        const Point centre = previous + motion * .5f;
        const float rz = std::max(radiusX, radiusY);
        const float dz = (centre.z - level) / rz;
        if (!(std::abs(dz) < 1.f && std::abs(centre.x) < 240.f + radiusX && std::abs(centre.y) < 240.f + radiusY))
            return false;
        const float scale = std::sqrt(1.f - dz * dz);
        const float rx = std::max(2.4f, radiusX * scale), ry = std::max(2.4f, radiusY * scale);
        const float strength = scale * sat(distance / (dt * 62.f));
        const int ax = std::max(1, int(cell(centre.x - rx - 10))),
                  bx = std::min(N - 2, int(cell(centre.x + rx + 10)));
        const int ay = std::max(1, int(cell(centre.y - ry - 10))),
                  by = std::min(N - 2, int(cell(centre.y + ry + 10)));
        for (int j = ay; j <= by; ++j)
            for (int i = ax; i <= bx; ++i)
            {
                const float dx = ((i - N / 2) * spacing - centre.x) / rx,
                            dy = ((j - N / 2) * spacing - centre.y) / ry;
                const float r = std::sqrt(dx * dx + dy * dy);
                const float d = std::abs(r - 1.f) * std::min(rx, ry);
                if (d >= 9.f)
                    continue;
                const int k = j * N + i;
                const float bow = std::clamp((dx * motion.x + dy * motion.y) / distance, -1.f, 1.f);
                const float band = ease(1.f - d / 8.2f) * strength;
                const float crest = band * (.74f + .22f * bow);
                froth[k] = std::max(froth[k], crest);
                // A bow crest and trailing depression feed the same propagating patch as impacts.
                const float kick = dt * band * (265.f * bow + 98.f * motion.z / distance);
                velocity[k] = std::clamp(velocity[k] + kick, -150.f, 150.f);
            }
        return true;
    }
    float peakFroth() const { return *std::max_element(froth.begin(), froth.end()); }
    float foamAt(float x, float y) const { return interpolate(froth, x, y); }
    static float cell(float p) { return p / spacing + float(N / 2); }
    void impulse(Point p, float strength)
    {
        if (!p.finite() || std::abs(p.x) > 255 || std::abs(p.y) > 255 || !std::isfinite(strength))
            return;
        float x = cell(p.x), y = cell(p.y);
        for (int j = std::max(1, int(y) - 3); j <= std::min(N - 2, int(y) + 3); ++j)
            for (int i = std::max(1, int(x) - 3); i <= std::min(N - 2, int(x) + 3); ++i)
            {
                float d = (i - x) * (i - x) + (j - y) * (j - y);
                auto& v = velocity[j * N + i];
                v = std::clamp(v + strength * (1 - d * .59f) * std::exp(-.59f * d) * 86.f, -150.f, 150.f);
            }
    }
    void advance(float dt)
    {
        if (!(dt > 0 && dt <= .125f))
            return;
        const float fade = std::exp(-4.1f * dt);
        for (auto& f : froth)
            f *= fade;
        int steps = int(std::ceil(dt * 60.f));
        dt /= steps;
        for (int s = 0; s < steps; ++s)
        {
            // c*dt/dx <= .5 for c=180 cm/s. 2-D CFL limit is 1/sqrt(2).
            for (int j = 1; j < N - 1; ++j)
                for (int i = 1; i < N - 1; ++i)
                {
                    int k = j * N + i;
                    float lap = height[k + 1] + height[k - 1] + height[k + N] + height[k - N] - 4 * height[k];
                    int edge = std::min(std::min(j, N - j - 1), std::min(i, N - i - 1));
                    velocity[k] =
                        (velocity[k] + 900 * lap * dt) / (1 + dt * (1.71f + 3.1f * std::max(0, 7 - edge)));
                }
            for (int k = N; k < N * N - N; ++k)
                height[k] = std::clamp(height[k] + dt * velocity[k], -5.f, 5.f);
        }
    }
    float sample(float x, float y) const { return interpolate(height, x, y); }
    static float interpolate(const Grid& values, float x, float y)
    {
        x = cell(x);
        y = cell(y);
        if (!(x >= 0 && x < N - 1 && y >= 0 && y < N - 1))
            return 0;
        int i = int(x), j = int(y), k = i + j * N;
        float a = x - i, b = y - j;
        return (1 - b) * ((1 - a) * values[k] + a * values[k + 1])
               + b * ((1 - a) * values[k + N] + a * values[k + N + 1]);
    }
    float energy() const
    {
        float peak = 0;
        for (float h : height)
            peak = std::max(peak, std::abs(h));
        return peak;
    }
};
} // namespace af
