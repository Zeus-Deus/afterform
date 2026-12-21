#pragma once
#include "Shoal.h"

namespace station
{
// Same ray basis used for picking and for the perspective water material. Local metres. +y is camera right.
struct Lens
{
    af::Point eye, forward, right, up;
    float lens; // tangent of horizontal half FOV
    af::Point direction(float u, float v) const { return (forward + (right * u + up * v) * lens).unit(forward); }
    bool pick(const Shoal& site, float u, float v, af::Point& hit) const
    {
        if (!std::isfinite(u) || !std::isfinite(v))
            return false;
        const af::Point ray = direction(u, v);
        if (ray.z >= -.008f)
            return false;
        float lo = 0;
        // Walk at less than half the narrowest survey cell. Never see through a dry
        // bank merely because the camera ray is still above mean water level.
        for (int i = 1; i <= 256; ++i)
        {
            float hi = .0625f * i;
            const af::Point p = eye + ray * hi;
            if (std::abs(p.x) >= 4.79f || std::abs(p.y) >= 4.79f)
                return false;
            const auto s = site.water(p.x, p.y);
            if (!s.known())
                return false;
            if (s.hasSurface() && p.z <= (s.surface.z + site.wake(p.x, p.y).heightCm) * .01f)
            {
                for (int pass = 0; pass < 9; ++pass)
                {
                    const float t = (lo + hi) * .5f;
                    const af::Point q = eye + ray * t;
                    const auto column = site.water(q.x, q.y);
                    if (column.hasSurface() && q.z <= (column.surface.z + site.wake(q.x, q.y).heightCm) * .01f)
                        hi = t;
                    else
                        lo = t;
                }
                const af::Point q = eye + ray * hi;
                const auto c = site.water(q.x, q.y);
                // Do not turn a dry-bank jump into a splash far below the surface.
                if (!c.hasSurface() || std::abs(q.z - .01f * (c.surface.z + site.wake(q.x, q.y).heightCm)) > .03f)
                    return false;
                hit = q;
                return true;
            }
            if (!s.hasSurface() && site.blocked(p))
                return false;
            lo = hi;
        }
        return false;
    }
};

inline Lens frame(int view, double seconds, float pan, float tilt, float zoom, float aspect = 16.f / 9.f)
{
    using af::Point;
    Point eye{-3.56f, .44f, .83f}, target{1.22f, -.35f, .04f};
    float width = .65f;
    if (view == 1)
    {
        eye = {-.48f, -1.87f, .49f};
        target = {Shoal::MarkerX, Shoal::MarkerY, .065f};
        width = .39f;
    }
    if (view == 2)
    {
        eye = {-2.14f, -1.28f, 4.7f};
        target = {-.54f, 0, 0};
        width = .78f;
    }
    if (view == 3)
    {
        const float u = float(.5 - .5 * std::cos(seconds * .274));
        eye = {-3.68f + 1.54f * u, -2.16f + 4.38f * u, .93f - .36f * u + .07f * std::sin(float(seconds) * .58f)};
        target = {1.04f + .88f * u, -.56f + .64f * u, 0};
        width = .56f - .11f * u;
    }
    if (view == 4)
    {
        // A close lens leaves headroom for the ballistic crest.
        eye = {-1.11f, -.41f, .59f};
        target = {.14f, .16f, .108f};
        width = .436f;
    }
    if (view == 5)
    {
        float phase = float(.5 - .5 * std::cos(seconds * .328));
        eye = {-3.85f + .36f * phase, -1.69f + .64f * phase, .56f};
        target = {-2.23f + .31f * phase, .86f + .48f * phase, .015f};
        width = .59f;
    }
    // Portrait centres the same action instead of opening the vertical field to almost 150 degrees.
    width *= std::clamp(aspect * (9.f / 16.f), .325f, 1.f);
    const Point to = target - eye;
    const float yaw = std::atan2(to.y, to.x) + pan;
    const float pitch = std::clamp(std::atan2(to.z, std::hypot(to.x, to.y)) + tilt, -1.54f, .4f);
    const Point f{std::cos(yaw) * std::cos(pitch), std::sin(yaw) * std::cos(pitch), std::sin(pitch)};
    const Point r{-std::sin(yaw), std::cos(yaw), 0};
    return {eye, f, r, f.cross(r), width * std::clamp(zoom, .46f, 1.64f)};
}
} // namespace station
