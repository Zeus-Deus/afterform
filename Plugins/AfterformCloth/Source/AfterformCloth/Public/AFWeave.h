#pragma once
#include "AFBudget.h"
#include "AFSeparation.h"
#include "AFClosures.h"
#include <map>
#include <utility>
#include <vector>

namespace af
{
struct Node
{
    Point guide{}, skin{}, normal{};
    float pin = 0, leash = 18, wet = 0, immersed = 0, adhesion = 0, mass = 1;
    int region = -1;
};
struct Pair
{
    unsigned a, b;
};
struct Constraint
{
    unsigned a, b;
    float rest;
    bool bend;
};
struct Grab
{
    int id = -1;
    Point target{};
    float amount = 0;
};
struct Step
{
    Point gravity{0, 0, -980.665f}, wind{}, inertia{};
    Quality quality = profile(Tier::Hero);
    float dt = 1.f / 120, stretch = .89f, bend = .14f, follow = 88.f, drag = 4.8f, clearance = .22f,
          thickness = .58f;
    ContactFrame contacts;
    Grab grab;
    Grab secondary;
};
struct RayHit
{
    int vertex = -1;
    float distance = 1.e7f;
    Point position{};
};
struct Weave
{
    std::vector<Node> anchor;
    std::vector<Point> p, velocity, before, previousGuide;
    struct Limit
    {
        Point axis{};
        float travel = 0;
    };
    // Optional unilateral constraints. Empty unless a pad or tool touches this layer.
    std::vector<Limit> pads;
    std::vector<float> mobility;
    std::vector<unsigned> indices;
    std::vector<Constraint> links;
    std::vector<Pair> stitches;
    std::vector<int> stitchId;
    std::array<Point, 32> reaction{};
    Seam seam;
    Separation grid;
    uint64_t work = 0;
    unsigned separations = 0;
    bool build(const std::vector<Node>& bind, const std::vector<unsigned>& faces)
    {
        if (bind.empty() || bind.size() > 65535 || faces.empty() || faces.size() > 65535 * 12 || faces.size() % 3)
            return false;
        for (const auto& v : bind)
            if (!v.guide.finite() || !v.skin.finite() || !v.normal.finite() || !std::isfinite(v.pin + v.leash)
                || v.pin < 0 || v.pin > 1 || v.leash < 0)
                return false;
        std::map<std::pair<unsigned, unsigned>, unsigned> edges;
        std::vector<Constraint> list;
        list.reserve(faces.size());
        for (size_t j = 0; j < faces.size(); j += 3)
            for (unsigned k = 0; k < 3; ++k)
            {
                unsigned a = faces[j + k], b = faces[j + (k + 1) % 3], c = faces[j + (k + 2) % 3];
                if (a >= bind.size() || b >= bind.size() || c >= bind.size() || a == b || b == c || a == c)
                    return false;
                if (a > b)
                    std::swap(a, b);
                auto [it, newEdge] = edges.emplace(std::make_pair(a, b), c);
                if (!newEdge)
                {
                    // Opposite vertices form a cheap bending spring. A seam has no neighbour across it.
                    if (it->second >= bind.size() || it->second == c)
                        return false;
                    a = it->second;
                    b = c;
                    it->second = ~0u;
                }
                float len = (bind[a].guide - bind[b].guide).norm();
                if (!std::isfinite(len) || len < .00001f)
                    return false;
                list.push_back({a, b, len, !newEdge});
            }
        anchor = bind;
        indices = faces;
        links = std::move(list);
        size_t n = bind.size();
        p.resize(n);
        velocity.resize(n);
        before.resize(n);
        previousGuide.resize(n);
        mobility.resize(n);
        stitchId.assign(n, -1);
        stitches.clear();
        seam.configure(Closure::Slider, 0);
        reset();
        return true;
    }
    bool sew(const std::vector<Pair>& ordered, Closure mode)
    {
        std::vector<int> ids(p.size(), -1);
        for (unsigned k = 0; k < ordered.size(); ++k)
        {
            auto [a, b] = ordered[k];
            if (a >= p.size() || b >= p.size() || a == b || ids[a] >= 0 || ids[b] >= 0)
                return false;
            ids[a] = ids[b] = int(k);
        }
        stitches = ordered;
        stitchId = std::move(ids);
        seam.configure(mode, unsigned(stitches.size()));
        return true;
    }
    // Rebase after culling, a teleport or an LOD change. This is not a repair.
    void snap()
    {
        for (size_t i = 0; i < p.size(); ++i)
        {
            p[i] = before[i] = previousGuide[i] = anchor[i].guide;
            velocity[i] = {};
        }
        pads.clear();
        reaction = {};
        separations = 0;
    }
    void reset()
    {
        snap();
        seam.reset();
        work = 0;
    }
    RayHit pick(Point eye, Point dir) const
    {
        RayHit hit;
        for (size_t i = 0; i < indices.size(); i += 3)
        {
            auto a = indices[i], b = indices[i + 1], c = indices[i + 2];
            Point u = p[b] - p[a], v = p[c] - p[a], h = dir.cross(v), s = eye - p[a];
            float d = h.dot(u);
            if (std::abs(d) < 1.e-7f)
                continue;
            float x = s.dot(h) / d, y = dir.dot(s.cross(u)) / d, z = v.dot(s.cross(u)) / d;
            if (x < 0 || y < 0 || x + y > 1 || z <= 0 || z >= hit.distance)
                continue;
            hit = {int(x > y ? (x > 1 - x - y ? b : a) : (y > 1 - x - y ? c : a)), z, eye + dir * z};
        }
        return hit;
    }
    void constrain(unsigned a, unsigned b, float length, float stiffness)
    {
        const float total = mobility[a] + mobility[b];
        if (total < 1.e-7f)
            return;
        const Point d = p[b] - p[a];
        float l = d.norm();
        if (l < 1.e-6f)
            return;
        const Point v = d * ((l - length) * stiffness / (l * total));
        p[a] += v * mobility[a];
        p[b] -= v * mobility[b];
    }
    void advance(const Step& f)
    {
        const float dt = f.dt;
        if (!f.quality.iterations || !(dt >= .0001f && dt <= .05f) || p.empty())
            return;
        ++work;
        reaction = {};
        separations = 0;
        for (unsigned i = 0; i < p.size(); ++i)
        {
            auto& q = anchor[i];
            Point motion = q.guide - previousGuide[i];
            previousGuide[i] = q.guide;
            // Reset on a discontinuity instead of injecting its displacement as a velocity.
            if (q.pin >= .999f || motion.sq() > 65 * 65)
            {
                p[i] = before[i] = q.guide;
                mobility[i] = 0;
                velocity[i] = {};
                continue;
            }
            before[i] = p[i];
            float mass = std::max(.25f, q.mass);
            mobility[i] = (1 - sat(q.pin)) / mass;
            const float stick = sat(q.wet * q.adhesion), buoy = sat(q.immersed);
            Point target = mix(q.guide, q.skin + q.normal * (f.clearance + .11f), stick);
            const float follow = f.follow + 595.f * q.pin + 260.f * stick;
            Point accel = f.gravity * (1.f - .96f * buoy) + f.wind / mass - f.inertia + (target - p[i]) * follow;
            float damp = 1.f / (1.f + dt * (f.drag + 14 * stick + 9 * buoy + 23 * q.pin));
            Point delta = velocity[i] * dt + accel * (dt * dt);
            p[i] += (delta * damp + motion * (1 - damp)).limit(480 * dt);
        }
        const auto pull = [&](const Grab& g)
        {
            if (g.id >= 0 && unsigned(g.id) < p.size() && mobility[g.id] > 0 && g.target.finite())
            {
                auto& pos = p[g.id];
                pos += ((g.target - pos) * sat(g.amount)).limit(8.f);
            }
        };
        // Sample overload before stitches correct it; never multiply exposure by solver passes.
        pull(f.grab);
        pull(f.secondary);
        if (seam.mode == Closure::Rip)
            for (unsigned i = 0; i < stitches.size(); ++i)
            {
                auto e = stitches[i];
                seam.strain(i, (p[e.a] - p[e.b]).norm(), dt);
            }
        for (unsigned pass = 0; pass < f.quality.iterations; ++pass)
        {
            for (size_t k = 0; k < links.size(); ++k)
            {
                auto& c = links[(pass & 1) ? links.size() - k - 1 : k];
                constrain(c.a, c.b, c.rest, c.bend ? f.bend : f.stretch);
            }
            pull(f.grab);
            pull(f.secondary);
            if (f.quality.selfCollision && pass + 1 == f.quality.iterations && f.thickness > 0)
                separations =
                    grid.resolve(p, mobility, f.thickness,
                                 [&](unsigned a, unsigned b)
                                 {
                                     if (stitchId[a] >= 0 && stitchId[a] == stitchId[b] && seam.closed(stitchId[a]))
                                         return false;
                                     return (anchor[a].guide - anchor[b].guide).sq() > f.thickness * f.thickness
                                            || stitchId[a] >= 0;
                                 });
            for (unsigned k = 0; k < stitches.size(); ++k)
            {
                auto e = stitches[k];
                if (seam.closed(k))
                    constrain(e.a, e.b, .12f, .995f);
            }
            for (unsigned i = 0; i < p.size(); ++i)
            {
                if (mobility[i] <= 0.f)
                    continue;
                auto& q = anchor[i];
                Point disp = p[i] - q.guide;
                p[i] = q.guide + disp.limit(q.leash);
                for (auto& c : f.contacts)
                    c.expell(p[i], f.thickness * .5f);
                if (pads.size() == p.size() && pads[i].travel > 0)
                {
                    const auto& pad = pads[i];
                    float travel = (p[i] - q.guide).dot(pad.axis) + pad.travel;
                    if (travel > 0)
                        p[i] -= pad.axis * travel;
                }
                // First-order, moving skin plane; the body owns the opposite reaction next step.
                float distance = (p[i] - q.skin).dot(q.normal);
                float overlap = f.clearance - distance;
                if (overlap > 0)
                {
                    Point restore = q.normal * overlap;
                    p[i] += restore;
                    if (unsigned(q.region) < reaction.size())
                        reaction[q.region] -= restore / float(f.quality.iterations);
                }
            }
        }
        for (unsigned i = 0; i < p.size(); ++i)
            velocity[i] = ((p[i] - before[i]) / dt).limit(390);
    }
};
} // namespace af
