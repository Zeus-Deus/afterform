#pragma once
#include "AFBudget.h"
#include "AFSeparation.h"
#include <vector>
namespace af
{
struct GuideStep
{
    Quality quality = profile(Tier::Hero);
    ContactFrame contacts;
    Point wind{}, gravity{0, 0, -980.665f}, inertia{};
    float dt = 1.f / 120, wet = 0, immersed = 0, viscosity = 4.8f, stiffness = 59, radius = .25f;
    int group = 0;
};
// One chain per guide, fixed length segments; advance in the caller's coordinates.
// Rest guides are updated by the caller every tick. Root position is never relaxed.
struct Bundle
{
    std::vector<Point> p, guide, before, velocity, centres;
    std::vector<uint8_t> teleport;
    std::vector<float> length, mobility;
    Separation grid;
    unsigned stride = 0, collisions = 0, contacts = 0;
    uint64_t work = 0;
    bool bind(const std::vector<Point>& points, unsigned span)
    {
        if (span < 3 || span > 128 || points.size() % span || points.empty() || points.size() > 65536)
            return false;
        for (unsigned i = 0; i < points.size(); ++i)
            if (!points[i].finite() || (i % span && (points[i] - points[i - 1]).sq() < 1.e-6f))
                return false;
        stride = span;
        guide = points;
        p = points;
        before = p;
        velocity.assign(p.size(), {});
        teleport.assign(p.size(), 0);
        centres = p;
        length.resize(p.size());
        mobility.resize(p.size());
        for (unsigned i = 0; i < p.size(); ++i)
        {
            length[i] = i % stride ? (p[i] - p[i - 1]).norm() : 0;
            mobility[i] = i % stride ? 1.f : 0.f;
        }
        collisions = contacts = 0;
        work = 0;
        return true;
    }
    void snap()
    {
        p = guide;
        std::fill(velocity.begin(), velocity.end(), Point{});
        std::fill(teleport.begin(), teleport.end(), uint8_t(0));
    }
    void advance(const GuideStep& opt)
    {
        const float dt = opt.dt;
        if (p.empty() || !opt.quality.iterations || !(dt >= .0001f && dt <= .05f))
            return;
        ++work;
        float wet = sat(opt.wet), water = sat(opt.immersed);
        const float damping = 1 / (1 + dt * (opt.viscosity + wet * 6 + water * 13));
        unsigned width = opt.group > 0 ? unsigned(opt.group) : unsigned(p.size() / stride);
        unsigned interval = std::min(width, unsigned(p.size() / stride)) * stride;
        for (unsigned base = 0; base < p.size(); base += interval)
        {
            unsigned count = std::min(unsigned(p.size()) - base, interval) / stride;
            for (unsigned k = 1; k < stride; ++k)
            {
                Point mean{};
                for (unsigned j = 0; j < count; ++j)
                    mean += guide[base + j * stride + k];
                centres[base + k] = mean / float(count);
            }
        }
        contacts = collisions = 0;
        for (unsigned i = 0; i < p.size(); ++i)
        {
            unsigned s = i % stride;
            before[i] = p[i];
            if (!s)
            {
                if (teleport[i])
                {
                    const unsigned End = std::min(unsigned(p.size()), i + stride);
                    for (unsigned j = i; j < End; ++j)
                    {
                        p[j] = before[j] = guide[j];
                        velocity[j] = {};
                    }
                    teleport[i] = 0;
                }
                p[i] = guide[i];
                continue;
            }
            float t = float(s) / (stride - 1);
            Point rest = mix(guide[i], centres[i - i % interval + s], wet * ease(t * 1.8f) * .68f);
            float spring = opt.stiffness * (1.f + 3.8f * (1.f - t) * (1.f - t)) + 72.f * wet;
            Point accel = opt.gravity * (1.f - water * 1.1f) - opt.inertia + opt.wind * (1.f - .52f * wet)
                          + (rest - p[i]) * spring;
            p[i] += ((velocity[i] + accel * dt) * damping).limit(450.f) * dt;
        }
        for (unsigned pass = 0; pass < opt.quality.iterations; ++pass)
        {
            for (unsigned k = 0; k < p.size(); ++k)
            {
                unsigned i = (pass & 1) ? unsigned(p.size()) - k - 1 : k, s = i % stride;
                if (!s)
                    continue;
                Point d = p[i] - p[i - 1];
                float dist = d.norm();
                if (dist < 1.e-6f)
                    continue;
                Point fix = d * ((dist - length[i]) / dist);
                float back = s == 1 ? 0 : .39f;
                p[i] -= fix * (1 - back);
                p[i - 1] += fix * back;
            }
            if (opt.quality.selfCollision && pass + 1 == opt.quality.iterations)
            {
                collisions = grid.resolve(p, mobility, opt.radius * 2 * (1 - .5f * wet),
                                          [this](unsigned i, unsigned j) { return i / stride != j / stride; });
            }
            for (unsigned i = 0; i < p.size(); ++i)
                if (i % stride)
                {
                    if (pass + 1 == opt.quality.iterations)
                    {
                        Point d = p[i] - p[i - 1];
                        p[i] = p[i - 1] + d.unit({0, 0, -1}) * length[i];
                    }
                    for (const Collider& shape : opt.contacts)
                        if (shape.expell(p[i], opt.radius) > 0)
                            ++contacts;
                }
        }
        for (unsigned i = 0; i < p.size(); ++i)
            velocity[i] = ((p[i] - before[i]) / dt).limit(450);
    }
    // Catmull-Rom interpolated render path, clamped to a single guide.
    Point curve(unsigned chain, float t) const
    {
        if (!stride || chain >= p.size() / stride || !std::isfinite(t))
            return {};
        float x = sat(t) * (stride - 1);
        int idx = int(x);
        float s = x - idx;
        auto get = [&](int i) { return p[chain * stride + unsigned(std::clamp(i, 0, int(stride - 1)))]; };
        auto a = get(idx - 1), b = get(idx), c = get(idx + 1), d = get(idx + 2);
        return b + ((c - a) + ((a * 2 - b * 5 + c * 4 - d) + (b * 3 - a - c * 3 + d) * s) * s) * (.5f * s);
    }
};
} // namespace af
