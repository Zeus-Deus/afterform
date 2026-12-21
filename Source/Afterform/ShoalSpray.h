#pragma once
#include "Shoal.h"
#include "ShoalSheet.h"
#include "AFSpray.h"
#include <array>

namespace station
{
// Passive visual detail. The game specifies launch distribution, slot bounds, and the receiving surface.
// The only clock is the fixed tick of the owner; do not generate a second impact on landing.
struct Particle
{
    af::Point position{}, velocity{};
    float diameterCm = 0, age = 0, drag = 0;
};
class Spindrift
{
public:
    static constexpr int MaxDrops = 288;
    static constexpr int capacity(int budget) { return budget <= 0 ? 56 : budget == 1 ? 144 : MaxDrops; }
    int count() const { return live; }
    const Particle& operator[](int i) const { return particles[i]; }
    void clear()
    {
        live = 0;
        seed = 3721u;
    }
    bool emit(const Shoal& site, float x, float y, float strength, int budget, int serial = 1)
    {
        if (!(strength > 0 && strength <= 4 && std::abs(x) < 4.8f && std::abs(y) < 4.8f) || budget < 0
            || budget > 2)
            return false;
        auto base = site.water(x, y);
        if (!base.hasSurface())
            return false;
        int room = capacity(budget) - live;
        if (room <= 0)
            return false;
        const int n = std::min(room, int((budget == 0 ? 17 : budget == 1 ? 39 : 73) * strength) + 1);
        const float h = base.surface.z + std::max(0.f, site.wake(x, y).heightCm);
        const float energy = std::sqrt(strength / 1.8f);
        float phase = random() * 6.2831853f;
        for (int i = 0; i < n; ++i)
        {
            float azimuth = phase + 2.399963f * i;
            af::Point out{std::cos(azimuth), std::sin(azimuth), 0};
            float radial = energy * (25.f + random() * 93.f), elevation = energy * (98.f + random() * 181.f);
            float size = random();
            float diameter = .39f + size * size * .99f;
            Particle& p = particles[live++];
            p.position = af::Point{x * 100, y * 100, h + 1.1f} + out * (4.f + random() * 6.f);
            p.velocity = base.velocity * .48f + out * radial + af::Point{0, 0, elevation};
            p.diameterCm = diameter;
            p.drag = .48f / diameter;
            p.age = 0;
            // Some spray peels off the curling rim. Choose its launch from the
            // same lobe, then let gravity, drag and wind separate it. This samples
            // the launch profile only, never the display mesh or optical budget.
            if (strength >= 1.f && i % 2 == 0)
            {
                constexpr float split = .13f, baseRadius = 6.6f;
                const auto wall = Crown::section(i * 89, 233, split, Crown::phaseFor(serial));
                const auto tip = wall.at(1.f);
                if (tip.alpha > .25f && wall.rise > 6.f)
                {
                    const af::Point radialAxis{wall.dx, wall.dy, 0}, tangent{-wall.dy, wall.dx, 0};
                    const float upSpeed = wall.rise / split + 490.3325f * split;
                    p.position = af::Point{x * 100, y * 100, h + .72f} + radialAxis * baseRadius;
                    p.velocity = base.velocity * .48f
                                 + (radialAxis * ((tip.r - baseRadius) / split + size * 5.f)
                                    + tangent * (tip.cross / split) + af::Point{0, 0, upSpeed + 5.f * size})
                                       * energy;
                }
            }
        }
        return true;
    }
    int advance(const Shoal& site)
    {
        int returned = 0;
        for (int i = 0; i < live;)
        {
            Particle& p = particles[i];
            auto s = af::hydro::flight({p.position, p.velocity}, {}, Shoal::Step, {-26, 7, 0}, p.drag);
            p.position = s.position;
            p.velocity = s.velocity;
            p.age += float(Shoal::Step);
            bool done = !s.valid || p.age > 1.05f;
            if (!done && s.velocity.z < 0)
            {
                float x = p.position.x * .01f, y = p.position.y * .01f;
                auto base = site.water(x, y);
                if (!base.hasSurface())
                    done = true;
                else if (p.position.z <= base.surface.z + site.wake(x, y).heightCm)
                {
                    ++returned;
                    done = true;
                }
            }
            if (done)
            {
                --live;
                if (i < live)
                    p = particles[live];
            }
            else
                ++i;
        }
        return returned;
    }

private:
    float random()
    {
        seed = 1664525u * seed + 1013904223u;
        return (seed >> 8) * (1.f / 16777216.f);
    }
    std::array<Particle, MaxDrops> particles{};
    int live = 0;
    std::uint32_t seed = 3721u;
};
} // namespace station
