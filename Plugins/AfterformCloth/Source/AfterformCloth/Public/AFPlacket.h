#pragma once
#include "AFWeave.h"
#include <functional>
#include <queue>

namespace af
{
// An ordered opening in a fitted surface. Nothing is inferred from UVs: texture
// discontinuities do not define physical cuts. All dimensions below are cm.
struct SeamFrame
{
    Point at{}, normal{1, 0, 0}, across{0, 1, 0}, along{0, 0, -1};
};
struct Placket
{
    struct Paint
    {
        unsigned id, row;
        float weight;
    };
    std::vector<Paint> strip;
    std::vector<float> blend, orientation;
    std::vector<Point> bias, curl;

    static Point centre(const Weave& w, unsigned row)
    {
        auto e = w.stitches[row];
        return mix(w.p[e.a], w.p[e.b], .5f);
    }
    SeamFrame frame(const Weave& w, unsigned row) const
    {
        if (row >= w.stitches.size())
            return {};
        auto e = w.stitches[row];
        const auto& a = w.anchor[e.a];
        const auto& b = w.anchor[e.b];
        const Point n = (a.normal + b.normal).unit(a.normal);
        auto guide = [&](unsigned k)
        {
            auto s = w.stitches[k];
            return mix(w.anchor[s.a].guide, w.anchor[s.b].guide, .5f);
        };
        const Point t = guide(std::min(row + 1, unsigned(w.stitches.size() - 1))) - guide(row ? row - 1 : 0);
        const Point fallback = n.cross(std::abs(n.z) < .92f ? Point{0, 0, -1} : Point{0, 1, 0}).unit({1, 0, 0});
        const Point side = n.cross(t).unit(fallback);
        return {centre(w, row), n, side * (row < orientation.size() ? orientation[row] : 1.f), side.cross(n)};
    }
    // Project the hand onto the current polyline, not a world Z interval. The
    // slider's index fraction has the same convention as Seam::closed().
    float fraction(const Weave& w, Point hand) const
    {
        if (!hand.finite() || w.stitches.size() < 2)
            return w.seam.aperture;
        Point a = centre(w, 0);
        float best = 1.e30f, result = w.seam.aperture;
        for (unsigned j = 1; j < w.stitches.size(); ++j)
        {
            Point b = centre(w, j), d = b - a;
            const float s = sat((hand - a).dot(d) / std::max(d.sq(), 1.e-7f));
            const float dist = (a + d * s - hand).sq();
            if (dist < best)
            {
                best = dist;
                result = (j - 1 + s) / float(w.stitches.size() - 1);
            }
            a = b;
        }
        return result;
    }
    void bind(const Weave& w)
    {
        const size_t count = w.stitches.size();
        strip.clear();
        blend.assign(count, 0.f);
        orientation.assign(count, 1.f);
        bias.assign(count, {});
        curl.assign(count, {});
        if (!count)
            return;
        // Precompute a small geodesic strip once. Crossing a face seam or using
        // straight-line distance can assign both sides to the same edge.
        using Edge = std::pair<unsigned, float>;
        std::vector<std::vector<Edge>> graph(w.p.size());
        for (auto c : w.links)
            if (!c.bend)
            {
                graph[c.a].emplace_back(c.b, c.rest);
                graph[c.b].emplace_back(c.a, c.rest);
            }
        using Entry = std::pair<float, unsigned>;
        std::priority_queue<Entry, std::vector<Entry>, std::greater<Entry>> queue;
        constexpr float width = 20.f;
        std::vector<float> distance(w.p.size(), width);
        std::vector<unsigned> source(w.p.size());
        auto interior = [&](unsigned v)
        {
            Point d{};
            for (auto [id, len] : graph[v])
                if (w.stitchId[id] < 0)
                    d += (w.anchor[id].guide - w.anchor[v].guide) / len;
            return d;
        };
        for (unsigned j = 0; j < count; ++j)
        {
            auto e = w.stitches[j];
            Point across = interior(e.b) - interior(e.a);
            if (across.sq() < 1.e-6f)
                across = w.anchor[e.b].guide - w.anchor[e.a].guide;
            if (across.dot(frame(w, j).across) < 0)
                orientation[j] = -1.f;
            for (unsigned id : {e.a, e.b})
            {
                source[id] = 2 * j + unsigned(id == e.b);
                distance[id] = 0;
                queue.emplace(0, id);
            }
        }
        while (!queue.empty())
        {
            auto [d, id] = queue.top();
            queue.pop();
            if (d != distance[id])
                continue;
            float wgt = ease(1.f - d / width) * (1.f - w.anchor[id].pin);
            if (wgt > 0)
                strip.push_back({id, source[id] / 2, (source[id] & 1) ? wgt : -wgt});
            for (auto [other, len] : graph[id])
                if (d + len < distance[other])
                {
                    source[other] = source[id];
                    distance[other] = d + len;
                    queue.emplace(d + len, other);
                }
        }
    }
    // Residual tailoring tension is a soft, optional *force*. Do not move the
    // body projection plane, the pins or the final fabric vertices by hand.
    void relax(Weave& w, const Step& step, float cm)
    {
        if (!(cm > 0.f && cm <= 30.f) || !step.quality.iterations || !(step.dt > 0 && step.dt <= .05f)
            || blend.empty() || blend.size() != w.stitches.size())
            return;
        bool any = false;
        for (unsigned j = 0; j < blend.size(); ++j)
        {
            const float d = step.dt * 2.7f;
            blend[j] = sat(blend[j] + (w.seam.closed(j) ? -d : d));
            if (blend[j] > 0)
            {
                any = true;
                const auto basis = frame(w, j);
                const float impulse = cm * step.follow * step.dt * ease(blend[j]);
                bias[j] = basis.across * impulse;
                curl[j] = basis.normal * (.44f * impulse);
            }
            else
                bias[j] = curl[j] = {};
        }
        if (any)
            for (auto k : strip)
                w.velocity[k.id] += bias[k.row] * k.weight + curl[k.row] * (k.weight * k.weight);
    }
};
} // namespace af
