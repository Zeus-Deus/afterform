#pragma once
#include "AFPlacket.h"

namespace af
{
// Small, eyelet-relative depth query. A rigid torso capsule cannot resolve
// folds moving across an aglet. Project only the front patch onto the local
// seam frame; query entire links against its current triangles.
struct CordContact
{
    struct Face
    {
        Point a, b, c;
        float x0, x1, y0, y1, inv;
    };
    std::vector<Face> patch;
    std::vector<Point> uvw;
    SeamFrame frame;
    Point project(Point p) const
    {
        const Point d = p - frame.at;
        return {d.dot(frame.across), d.dot(frame.along), d.dot(frame.normal)};
    }
    void gather(const Weave& w, const SeamFrame& f, const Cord (&cords)[2])
    {
        frame = f;
        patch.clear();
        uvw.resize(w.p.size());
        float x0 = 0, x1 = 0, y0 = 0, y1 = 0;
        for (const auto& cord : cords)
            for (auto q : cord.p)
            {
                auto c = project(q);
                x0 = std::min(x0, c.x);
                x1 = std::max(x1, c.x);
                y0 = std::min(y0, c.y);
                y1 = std::max(y1, c.y);
            }
        for (size_t i = 0; i < w.p.size(); ++i)
            uvw[i] = project(w.p[i]);
        for (size_t j = 0; j < w.indices.size(); j += 3)
        {
            unsigned i = w.indices[j], k = w.indices[j + 1], l = w.indices[j + 2];
            const auto a = uvw[i], b = uvw[k], c = uvw[l];
            const float lo = std::min({a.x, b.x, c.x}), hi = std::max({a.x, b.x, c.x});
            if (lo > x1 + 2 || hi < x0 - 2)
                continue;
            const float top = std::min({a.y, b.y, c.y}), bottom = std::max({a.y, b.y, c.y});
            if (top > y1 + 2 || bottom < y0 - 2)
                continue;
            if ((w.anchor[i].normal + w.anchor[k].normal + w.anchor[l].normal).dot(f.normal) < .3f)
                continue;
            const Point u = b - a, v = c - a;
            const float det = u.x * v.y - u.y * v.x;
            if (std::abs(det) > 1.e-6f)
                patch.push_back({a, u, v, lo, hi, top, bottom, 1.f / det});
        }
    }
    // Clip the projected *whole segment* to each triangle. Depth is affine
    // on that interval, so checking both limits also catches a crossing very
    // near the free edge, even when both sampled endpoints miss the triangle.
    float push(Point head, Point tail) const
    {
        const auto a = project(head), b = project(tail), delta = b - a;
        const float left = std::min(a.x, b.x), right = std::max(a.x, b.x);
        const float top = std::min(a.y, b.y), bottom = std::max(a.y, b.y);
        float amount = 0;
        for (const auto& t : patch)
        {
            if (right < t.x0 || left > t.x1 || bottom < t.y0 || top > t.y1)
                continue;
            const Point r = a - t.a;
            const float u = (r.x * t.c.y - r.y * t.c.x) * t.inv;
            const float v = (r.y * t.b.x - r.x * t.b.y) * t.inv;
            const float du = (delta.x * t.c.y - delta.y * t.c.x) * t.inv;
            const float dv = (delta.y * t.b.x - delta.x * t.b.y) * t.inv;
            float nearT = 0, farT = 1;
            auto clip = [&](float start, float slope)
            {
                if (std::abs(slope) < 1.e-7f)
                    return start >= 0.f;
                if (slope < 0.f)
                    farT = std::min(farT, -start / slope);
                else
                    nearT = std::max(nearT, -start / slope);
                return nearT <= farT;
            };
            if (!clip(u, du) || !clip(v, dv) || !clip(1 - u - v, -du - dv))
                continue;
            const float d0 = t.b.z * u + t.c.z * v - r.z;
            const float slope = t.b.z * du + t.c.z * dv - delta.z;
            const float depth = d0 + slope * (slope < 0.f ? farT : nearT);
            // Keep a small outward clearance so an exact-threshold tangent cannot
            // slip through after link relaxation and re-enter the authored cloth.
            if (depth < 7.f)
                amount = std::max(amount, depth + .50f);
        }
        return std::min(amount, 3.f);
    }
    void resolve(Cord& cord) const
    {
        auto& p = cord.p;
        for (int pass = 0; pass < 3; ++pass)
        {
            bool touched = false;
            for (int j = 1; j < Cord::Count; ++j)
            {
                float d = push(p[j - 1], p[j]);
                if (d > .0001f)
                {
                    p[j] += frame.normal * d;
                    if (j > 1)
                        p[j - 1] += frame.normal * d;
                    touched = true;
                }
            }
            if (!touched)
                break;
            for (int j = 1; j < Cord::Count; ++j)
                p[j] = p[j - 1] + (p[j] - p[j - 1]).limit(1.0075f * Cord::Length / (Cord::Count - 1));
        }
    }
};
} // namespace af
