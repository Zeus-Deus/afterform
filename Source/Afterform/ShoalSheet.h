#pragma once
#include <algorithm>
#include <cmath>

namespace station
{
// Passive visual interpolation between the impact and a few outgoing droplet trajectories.
// This little sheet has no mass or clock. Only the local disturbance adds an impulse.
struct Crown
{
    static constexpr int slices(int quality) { return quality <= 0 ? 88 : quality == 1 ? 136 : 200; }
    static constexpr int bands(int quality) { return quality <= 0 ? 4 : quality == 1 ? 6 : 8; }
    static constexpr float lifetime = .405f;
    static constexpr float phaseFor(int serial) { return float(serial % 37) * .69f; }
    struct Event
    {
        double birth = -1.;
        float phase = 0;
        bool start(float strength, double now, int serial)
        {
            if (!(strength >= 1.f && strength <= 4.f && now >= 0. && std::isfinite(now)))
                return false;
            birth = now;
            phase = phaseFor(serial);
            return true;
        }
        double age(double now) const { return now - birth; }
        bool active(double now) const { return birth >= 0. && now >= birth && age(now) < lifetime; }
    };
    struct PointOnSheet
    {
        float r, t, alpha, light, cross;
    };
    struct Section
    {
        float dx, dy, base, rise, throwCm, turn, torn, opacity, lighting;
        float perforation, centre, shear;
        PointOnSheet at(float t) const
        {
            // Concave wall and a turned-out lip. Thin the centre of each lobe; tear from the top.
            float bend = t * (1.f - t);
            float r = base + t * throwCm - turn * bend;
            float transparency = std::clamp((torn - t) * 6.f + .62f, 0.f, 1.f);
            float tension = std::clamp(.65f + lighting * .22f - 1.10f * bend + .17f * t * t, 0.f, 1.f);
            // The body of a stretching film thins first. A local hole can expose
            // the water behind it while the thicker moving rim still reflects light.
            const float edge = std::clamp((perforation - std::abs(t - centre)) * 14.f, 0.f, 1.f);
            const float skin = 1.f - .96f * edge * edge * (3.f - 2.f * edge);
            return {r, t, opacity * transparency * tension * skin,
                    std::clamp(lighting + .29f * t - .7f * bend, 0.f, 1.f), shear * t * t};
        }
    };
    static Section section(int i, int n, float age, float phase)
    {
        const float t = std::clamp(age, 0.f, lifetime);
        const float a = 6.28318530718f * float(i % n) / float(n);
        const float a0 = a + phase;
        // Change launch direction, focus and ligament spacing separately. Integer modes keep the seam closed.
        const float bias = std::sin(2.f * a - 1.54f * phase);
        const float pitch = a0 + .077f * bias + .038f * std::cos(5.f * a - 1.6f * phase);
        const float high = std::cos(17.f * a - 3.3f * phase + 1.3f * bias + 3.f * t);
        const float strand = std::sin(29.f * a + .78f * high + 5.09f * phase - 5.2f * t);
        // Blend two dissimilar splash profiles at roughly equal energy, not equal orientation.
        const float broad = .19f * bias + .35f * std::sin(4.f * pitch + t)
                            + .27f * std::sin(9.f * pitch - 5.05f * phase - 2.3f * t) + .13f * high + .06f * strand;
        const float narrow = .16f * std::sin(3.f * a + 3.86f * phase)
                             + .45f * std::cos(6.f * pitch + 2.7f * phase + t)
                             + .21f * std::cos(13.f * a - 6.1f * phase - 1.6f * t) + .12f * high + .06f * strand;
        const float focus = .7853981634f * (1.f - std::cos(4.3f * phase));
        const float body = std::clamp(std::cos(focus) * broad + std::sin(focus) * narrow, -1.f, 1.f);
        const float dx = std::cos(a), dy = std::sin(a);
        // Vary launch speed rather than giving every ligament the same cut-off.
        const float launch = 134.f + 60.f * body + 8.f * std::sin(a + phase * .73f);
        const float rise = std::max(0.f, t * (launch - 490.3325f * t));
        const float fade = std::clamp(t * 16.f, 0.f, 1.f) * std::clamp((lifetime - t) * 6.8f, 0.f, 1.f);
        const float opacity = fade * std::clamp(rise * .18f, 0.f, 1.f) * std::clamp(.72f + .32f * body, .16f, 1.f);
        const float radius = 5.1f + t * (32.f + 7.f * body + 4.f * bias);
        const float spread = 1.5f + t * (35.f + 9.f * bias - 6.f * body + 3.f * high);
        const float curl = (1.f + .29f * body + .14f * high) * std::min(spread, 9.f);
        const float tear = 1.045f + .65f * body + .14f * high + .11f * strand - std::max(0.f, t - .08f) * 1.86f;
        float light = .48f + .31f * dx + .15f * dy + .21f * std::sin(14.f * a0 - .5f);
        const float stretch = std::clamp((t - .046f) * 10.f, 0.f, 1.f);
        const float thin = std::clamp(.19f + .54f * high + .26f * strand + .14f * bias, 0.f, 1.f);
        const float breach = stretch * (.039f + .34f * thin);
        const float centre = .59f + .073f * std::cos(5.f * a0 + 1.4f * strand) - .32f * t;
        // The wet base stays pinned. Small variations in tangential exit speed
        // shear the rim without inverting adjacent angular samples.
        const float shear =
            std::min(t, .245f) * (6.4f * std::sin(3.f * a + phase) + 2.4f * std::cos(7.f * a - phase));
        return {dx, dy, radius, rise, spread, curl, tear, opacity, light, breach, centre, shear};
    }
};
} // namespace station
