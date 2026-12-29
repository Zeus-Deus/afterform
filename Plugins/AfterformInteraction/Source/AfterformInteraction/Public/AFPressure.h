#pragma once
#include "AFContactFrame.h"
namespace af
{
// Negative centre, positive compensating skirt. With q = r^2/R^2 the
// planar integral is pi*R^2 * integral[(4q-1)(1-q)^2,0..1] = 0.
// Local volume cue, not a 3D incompressibility constraint.
inline float pressureKernel(float dSquared, float radius)
{
    if (!(radius > 0 && dSquared < radius * radius))
        return 0;
    float q = dSquared / (radius * radius);
    return (4 * q - 1) * (1 - q) * (1 - q);
}
struct PressureHand
{
    ContactFrame tips;
    void fan(Point centre, Point normal, Point across, float open)
    {
        tips.clear();
        Point n = normal.unit({0, 0, 1});
        Point a = (across - n * n.dot(across))
                      .unit(n.cross(std::abs(n.z) < .9f ? Point{0, 0, 1} : Point{0, 1, 0}).unit({1, 0, 0}));
        Point v = n.cross(a);
        float spread = sat(open);
        constexpr float x[] = {-4.6f, -2.5f, -.79f, .91f, 2.52f}, y[] = {-2.f, 1.f, 1.9f, 1.2f, .15f};
        for (int i = 0; i < 5; ++i)
        {
            Point p = centre + a * (x[i] * (.74f + .59f * spread)) + v * y[i];
            tips.add({p, p + n * .9f, i == 0 ? 1.35f : 1.04f, i});
        }
    }
    Point sample(Point p, Point normal, float depth) const
    {
        float net = 0;
        for (auto& shape : tips)
            net += pressureKernel((p - shape.nearest(p)).sq(), shape.radius * 2.85f);
        return normal * (depth * std::clamp(net, -1.f, .48f));
    }
};
// Legacy spelling for callers that use this module alone. When both are present use
// RiggedHand for joints and PressureHand for collision samples, in either include order.
inline namespace InteractionNames
{
using Hand = PressureHand;
}
} // namespace af
