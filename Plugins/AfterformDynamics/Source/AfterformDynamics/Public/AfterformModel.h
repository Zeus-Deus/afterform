#pragma once
// Reduced-order soft-tissue model. Units: cm, s, and dimensionless artist controls.
// This header has no UE dependencies so exactly the shipped solver can be tested offline.
#include <algorithm>
#include <cmath>
namespace afterform
{
struct Vec
{
    double x = 0, y = 0, z = 0;
    Vec operator+(Vec v) const { return {x + v.x, y + v.y, z + v.z}; }
    Vec operator-(Vec v) const { return {x - v.x, y - v.y, z - v.z}; }
    Vec operator*(double f) const { return {x * f, y * f, z * f}; }
    Vec mul(Vec v) const { return {x * v.x, y * v.y, z * v.z}; }
    double dot(Vec v) const { return x * v.x + y * v.y + z * v.z; }
    double length() const { return std::sqrt(dot(*this)); }
    Vec clampLength(double m) const
    {
        double d = length();
        return d > m ? *this * (m / d) : *this;
    }
};
enum class Region
{
    Chest,
    Hip,
    Leg,
    Arm,
    Belly
};
struct Params
{
    double size = .5, firmness = .45, damping = .45, support = .2;
    Region region = Region::Chest;
};
struct Model
{
    Vec core, coreSpeed, surface, surfaceSpeed;
    void reset() { *this = Model{}; }
    // Excitation = -anchor acceleration + change in local gravity from authored rest.
    Vec step(double dt, Vec excitation, const Params& p)
    {
        if (!std::isfinite(dt) || dt > .125 || !std::isfinite(excitation.dot(excitation)))
        {
            reset();
            return {};
        }
        if (dt <= 0)
            return surface;
        auto fit = [](double v) { return std::isfinite(v) ? std::clamp(v, 0., 1.) : .5; };
        double size = fit(p.size), firm = fit(p.firmness), support = fit(p.support), damping = fit(p.damping);
        double speed = 1., gain = 1., cap = 1.;
        Vec axes{1.15, 1.64, 1.};
        switch (p.region)
        {
        case Region::Chest:
            break;
        case Region::Hip:
            speed = 1.13;
            gain = .89;
            cap = .83;
            axes = {1.21, 1.3, 1.};
            break;
        case Region::Belly:
            speed = .94;
            gain = .84;
            cap = .88;
            axes = {1.17, 1.15, 1.};
            break;
        case Region::Leg:
            speed = 1.21;
            gain = .54;
            cap = .56;
            axes = {1., 1.15, 1.48};
            break;
        case Region::Arm:
            speed = 1.33;
            gain = .42;
            cap = .43;
            axes = {1.14, 1., 1.27};
            break;
        }
        // Effective stiffness/mass. A more compliant superficial layer is attached to a
        // stiffer deep layer, not to the skeleton directly. Elastic strain stiffens at large stretch.
        const double omega =
            speed * (15.4 + 13.8 * firm + 10.2 * support + 5.0 * (1. - size)) / std::sqrt(.66 + .78 * size);
        const double wc = omega * 1.78, zeta = .175 + .48 * damping + .10 * support,
                     radius = cap * (1.12 + 2.6 * size) * (1. - .32 * support);
        const Vec input =
            excitation.clampLength(3800) * (gain * (.24 + .77 * size) * (1. - .53 * support) * (1. - .25 * firm));
        const int steps = std::max(1, int(std::ceil(dt * 360. - 1.e-7)));
        const double h = dt / steps;
        for (int iter = 0; iter < steps; ++iter)
        {
            Vec rel = surface - core, vel = surfaceSpeed - coreSpeed;
            Vec load = rel.mul(axes) * (omega * omega * (1. + .73 * rel.dot(rel) / (radius * radius)))
                       + vel * (2. * zeta * omega);
            Vec anchor = core.mul(axes) * (wc * wc) + coreSpeed * (2. * (.42 + .24 * damping) * wc);
            coreSpeed = coreSpeed + (input * .8 + load * .36 - anchor) * h;
            surfaceSpeed = surfaceSpeed + (input - load) * h;
            core = core + coreSpeed * h;
            surface = surface + surfaceSpeed * h;
            auto bound = [](Vec& x, Vec& v, double maxLen)
            {
                double d = x.length();
                if (d > maxLen)
                {
                    Vec normal = x * (1. / d);
                    x = normal * maxLen;
                    v = v - normal * (1.1 * std::max(0., v.dot(normal)));
                }
            };
            bound(core, coreSpeed, radius * .57);
            bound(surface, surfaceSpeed, radius);
            // One-sided constraint approximates a backing surface at the ribcage or pelvis.
            if (p.region == Region::Chest || p.region == Region::Belly)
            {
                if (surface.y < -.42 * radius)
                {
                    surface.y = -.42 * radius;
                    surfaceSpeed.y = std::max(0., surfaceSpeed.y);
                }
            }
            if (p.region == Region::Hip && surface.y > .48 * radius)
            {
                surface.y = .48 * radius;
                surfaceSpeed.y = std::min(0., surfaceSpeed.y);
            }
        }
        return surface;
    }
};
} // namespace afterform
