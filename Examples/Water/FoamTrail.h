#pragma once
#include "AFWaterStep.h"

// Example game code. Copy this file into your game module, not an installed Afterform folder.
// A stylized Z-up pond wants drifting foam prints, no height displacement or body feedback.
namespace example
{
class FoamTrail
{
    using Point = af::Point;
    struct Print
    {
        Point centre;
        float radius = 0, amount = 0;
    };
    std::array<Print, 24> marks{};
    unsigned next = 0;
    bool live = false;

public:
    void reset() { *this = {}; }
    bool active() const { return live; }
    // The common owner validates dt and transport first. This game only accepts a horizontal current.
    bool canAdvance(float, Point current) const { return current.z == 0; }
    bool follow(Point) const { return true; } // Positions are world-anchored, no moving lattice.
    void impact(Point p, float strength, float radius)
    {
        if (!(strength > 0) || !(radius > 0))
            return;
        marks[next] = {p, radius, std::min(strength, 1.f)};
        next = (next + 1) % marks.size();
        live = true;
    }
    void disturb(const af::hydro::Contact& hit, float dt)
    {
        float distance = hit.relativeCmS.norm() * dt;
        impact(hit.point, distance * .25f * hit.coupling, std::max(hit.radiusXCm, hit.radiusYCm));
    }
    // Commit is infallible after preflight. StepOwner calls it exactly once per accepted step.
    void advance(float dt, Point current)
    {
        if (!live)
            return;
        live = false;
        const float fade = std::exp(-1.6f * dt);
        for (auto& m : marks)
        {
            m.amount *= fade;
            if (m.amount < .003f)
            {
                m.amount = 0;
                continue;
            }
            m.centre = m.centre + current * dt;
            live = true;
        }
    }
    // Read-only overlay contract: only foam varies, so its vertical displacement and rate stay zero.
    Point axisX() const { return {1, 0, 0}; }
    Point axisY() const { return {0, 1, 0}; }
    float spacingCm() const { return 1.f; }
    af::hydro::WakeCell read(Point p) const
    {
        float foam = 0;
        for (const auto& m : marks)
        {
            if (m.amount == 0)
                continue;
            const float dx = (p.x - m.centre.x) / m.radius;
            const float dy = (p.y - m.centre.y) / m.radius;
            foam = std::max(foam, m.amount * std::max(0.f, 1.f - dx * dx - dy * dy));
        }
        return {0, 0, foam};
    }
};
} // namespace example
