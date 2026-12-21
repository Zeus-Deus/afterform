#pragma once
#include "Shoal.h"

namespace station
{
// Passive trim of this game's spherical marker. A bottom tether opposes the
// horizontal drag below the sphere centre; a ballast offset rights the cap.
// This small-angle model rotates the paint, not the spherical displacement.
struct Mooring
{
    af::Point flow{}; // wet contact current, m/s; bounded for the optical wake
    af::Point axis() const { return af::Point{lean.x, lean.y, 1.f}.unit({0, 0, 1}); }
    void observe(const af::hydro::Sample& s)
    {
        if (!s.hasSurface() || !s.valid())
        {
            *this = {};
            return;
        }
        constexpr float dt = float(Shoal::Step);
        constexpr float r = Shoal::Radius;
        constexpr float mass = 500.f * (4.f / 3.f) * 3.14159265f * r * r * r;
        constexpr float inertia = .4f * mass * r * r;
        constexpr float restoring = mass * 9.80665f * .022f; // N m/rad, centre of mass 22 mm below centre
        constexpr float damping = .19f;                      // N m s/rad
        const auto load = af::hydro::sphereLoad(s, {}, r * 100.f, {}, {});
        const af::Point current{s.velocity.x * .01f, s.velocity.y * .01f, 0};
        flow = current * (std::min(1.f, 2.f * load.immersed) / std::max(1.f, current.norm()));
        // 70 mm effective lever arm. Limit drive to the small-angle regime,
        // not each component separately: diagonal flow gets the same response.
        const af::Point force{load.forceN.x, load.forceN.y, 0};
        const auto drive = force * (.07f / std::max(1.f, force.norm() / 3.f));
        rate = rate + (drive - lean * restoring - rate * damping) * (dt / inertia);
        lean = lean + rate * dt;
    }

private:
    af::Point lean{}, rate{};
};
} // namespace station
