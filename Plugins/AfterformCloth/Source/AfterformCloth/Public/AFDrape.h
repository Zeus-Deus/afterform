#pragma once
#include "AFContactFrame.h"
#include "AFSeparation.h"
#include <array>
#include <map>
#include <queue>
#include <utility>
#include <vector>

// Free-hanging cloth over a deforming body. Unlike Weave, nothing pulls a point back to a
// skinned guide: the garment is held up only by its own tension, contact and friction.
// Units: cm, seconds, grams. Forces are g cm/s^2 (dyn); 1 mN = 100 dyn.
namespace af
{
// The moving skin. The caller owns the vertices and supplies both ends of each step.
struct Skin
{
    struct Hit
    {
        int face = -1;
        std::array<float, 3> weight{};
        float distance = 1.e9f;
    };
    std::vector<unsigned> faces;
    std::vector<Point> now, before, normal;
    float cell = 1.6f;

    void bind(std::vector<Point> points, std::vector<unsigned> triangles)
    {
        faces = std::move(triangles);
        now = before = std::move(points);
        refresh();
    }
    void move(const std::vector<Point>& points)
    {
        before = now;
        now = points;
        refresh();
    }
    static Point blend(const std::vector<Point>& v, const unsigned* id, const std::array<float, 3>& w)
    {
        return v[id[0]] * w[0] + v[id[1]] * w[1] + v[id[2]] * w[2];
    }
    // Nearest surface point within Reach, including the interior. face < 0 when there is none.
    // A guess, such as the last hit, only makes the search shorter.
    Hit nearest(Point p, float reach, int guess = -1) const
    {
        Hit best;
        best.distance = reach;
        if (guess >= 0 && size_t(guess) + 2 < faces.size())
            test(p, guess, best);
        const int span = int(std::ceil(reach / cell));
        const int x = grid(p.x), y = grid(p.y), z = grid(p.z);
        for (int ring = 0; ring <= span; ++ring)
        {
            // Anything in a farther ring is at least this far away.
            if (best.face >= 0 && float(ring - 1) * cell > best.distance)
                break;
            for (int i = -ring; i <= ring; ++i)
                for (int j = -ring; j <= ring; ++j)
                    for (int k = -ring; k <= ring; ++k)
                    {
                        if (std::max({std::abs(i), std::abs(j), std::abs(k)}) != ring)
                            continue;
                        const Point off{outside(p.x, x + i), outside(p.y, y + j), outside(p.z, z + k)};
                        if (off.sq() > best.distance * best.distance)
                            continue;
                        const unsigned h = Separation::key(x + i, y + j, z + k) & mask;
                        for (unsigned at = start[h]; at < start[h + 1]; ++at)
                            test(p, int(items[at]), best);
                    }
        }
        return best;
    }

private:
    std::vector<unsigned> start, items;
    unsigned mask = 0;
    int grid(float v) const { return int(std::floor(v / cell)); }
    float outside(float v, int at) const { return std::max({float(at) * cell - v, v - float(at + 1) * cell, 0.f}); }
    template <typename Visit> void cover(size_t face, Visit visit) const
    {
        const Point a = now[faces[face]], b = now[faces[face + 1]], c = now[faces[face + 2]];
        const int x0 = grid(std::min({a.x, b.x, c.x})), x1 = grid(std::max({a.x, b.x, c.x}));
        const int y0 = grid(std::min({a.y, b.y, c.y})), y1 = grid(std::max({a.y, b.y, c.y}));
        const int z0 = grid(std::min({a.z, b.z, c.z})), z1 = grid(std::max({a.z, b.z, c.z}));
        for (int x = x0; x <= x1; ++x)
            for (int y = y0; y <= y1; ++y)
                for (int z = z0; z <= z1; ++z)
                    visit(Separation::key(x, y, z) & mask);
    }
    void refresh()
    {
        normal.assign(now.size(), {});
        for (size_t f = 0; f < faces.size(); f += 3)
        {
            const Point a = now[faces[f]], n = (now[faces[f + 1]] - a).cross(now[faces[f + 2]] - a);
            for (int k = 0; k < 3; ++k)
                normal[faces[f + k]] += n;
        }
        for (auto& n : normal)
            n = n.unit({0, 0, 1});
        unsigned size = 1024;
        while (size < faces.size())
            size *= 2;
        mask = size - 1;
        start.assign(size + 1, 0);
        for (size_t f = 0; f < faces.size(); f += 3)
            cover(f, [&](unsigned h) { ++start[h + 1]; });
        for (unsigned h = 0; h < size; ++h)
            start[h + 1] += start[h];
        items.resize(start[size]);
        std::vector<unsigned> next(start.begin(), start.end() - 1);
        for (size_t f = 0; f < faces.size(); f += 3)
            cover(f, [&](unsigned h) { items[next[h]++] = unsigned(f); });
    }
    void test(Point p, int face, Hit& best) const
    {
        const Point a = now[faces[face]], b = now[faces[face + 1]], c = now[faces[face + 2]];
        const Point ab = b - a, ac = c - a, ap = p - a, bp = p - b, cp = p - c;
        const float d1 = ab.dot(ap), d2 = ac.dot(ap), d3 = ab.dot(bp), d4 = ac.dot(bp), d5 = ab.dot(cp),
                    d6 = ac.dot(cp);
        std::array<float, 3> w{};
        const float va = d3 * d6 - d5 * d4, vb = d5 * d2 - d1 * d6, vc = d1 * d4 - d3 * d2;
        if (d1 <= 0 && d2 <= 0)
            w = {1, 0, 0};
        else if (d3 >= 0 && d4 <= d3)
            w = {0, 1, 0};
        else if (d6 >= 0 && d5 <= d6)
            w = {0, 0, 1};
        else if (vc <= 0 && d1 >= 0 && d3 <= 0)
            w = {1 - d1 / (d1 - d3), d1 / (d1 - d3), 0};
        else if (vb <= 0 && d2 >= 0 && d6 <= 0)
            w = {1 - d2 / (d2 - d6), 0, d2 / (d2 - d6)};
        else if (va <= 0 && d4 >= d3 && d5 >= d6)
        {
            const float t = (d4 - d3) / ((d4 - d3) + (d5 - d6));
            w = {0, 1 - t, t};
        }
        else
        {
            const float sum = va + vb + vc;
            if (!(std::abs(sum) > 1.e-12f))
                return;
            w = {va / sum, vb / sum, vc / sum};
        }
        const float d = (p - (a * w[0] + b * w[1] + c * w[2])).norm();
        if (d < best.distance)
            best = {face, w, d};
    }
};

struct DrapeStep
{
    Point gravity{0, 0, -980.665f}, wind{};
    float dt = 1.f / 120;
    unsigned substeps = 12;
    // Cloth rests this far off the skin. Friction is Coulomb, relative to the moving skin.
    float thickness = .16f, friction = .4f, reach = 2.4f;
    float air = 1.1f, separation = .3f;
    // Woven cloth buckles rather than shortens. Links resist squeezing this much less than pulling.
    float buckling = 60.f;
    float speedLimit = 600.f;
};

struct Drape
{
    // Compliance is stretch per unit load (cm per dyn). Zero is inextensible.
    struct Link
    {
        unsigned a, b;
        float rest, compliance;
        bool bend;
    };
    std::vector<Point> p, velocity;
    std::vector<float> mass, inverse;
    std::vector<unsigned> indices;
    std::vector<Link> links;
    // Results of the last step, per cloth point. Gap is the signed distance to the skin in cm
    // and is valid where contact[i].face >= 0. Load is what the cloth did to the skin, in dyn.
    std::vector<Skin::Hit> contact;
    std::vector<float> gap;
    std::vector<Point> load;

    bool build(const std::vector<Point>& points, const std::vector<unsigned>& faces, float gramsPerCm2 = .010f,
               float stretch = 1.e-5f, float bending = 4.e-2f)
    {
        if (points.empty() || faces.empty() || faces.size() % 3 || !(gramsPerCm2 > 0))
            return false;
        for (const auto& v : points)
            if (!v.finite())
                return false;
        for (auto id : faces)
            if (id >= points.size())
                return false;
        std::map<std::pair<unsigned, unsigned>, unsigned> edges;
        std::vector<Link> list;
        std::vector<float> area(points.size(), 0.f);
        for (size_t f = 0; f < faces.size(); f += 3)
        {
            const float share =
                (points[faces[f + 1]] - points[faces[f]]).cross(points[faces[f + 2]] - points[faces[f]]).norm() / 6;
            for (int k = 0; k < 3; ++k)
            {
                area[faces[f + k]] += share;
                unsigned a = faces[f + k], b = faces[f + (k + 1) % 3];
                const unsigned c = faces[f + (k + 2) % 3];
                if (a == b)
                    return false;
                if (a > b)
                    std::swap(a, b);
                auto [it, fresh] = edges.emplace(std::make_pair(a, b), c);
                if (fresh)
                    list.push_back({a, b, (points[a] - points[b]).norm(), stretch, false});
                else if (it->second != c)
                    list.push_back({it->second, c, (points[it->second] - points[c]).norm(), bending, true});
            }
        }
        for (const auto& l : list)
            if (!(l.rest > 1.e-5f))
                return false;
        // Visit links in a scattered order. Mesh order would let tension lean to one side.
        const auto scatter = [](const Link& l)
        { return Separation::key(int(l.a), int(l.b), int(l.a ^ l.b)) * 2654435761u; };
        std::stable_sort(list.begin(), list.end(),
                         [&](const Link& a, const Link& b) { return scatter(a) < scatter(b); });
        links = std::move(list);
        indices = faces;
        p = points;
        const size_t n = p.size();
        velocity.assign(n, {});
        mass.resize(n);
        inverse.resize(n);
        for (size_t i = 0; i < n; ++i)
        {
            mass[i] = std::max(area[i] * gramsPerCm2, 1.e-5f);
            inverse[i] = 1 / mass[i];
        }
        rest = p;
        goal = p;
        tethers.clear();
        last = p;
        contact.assign(n, {});
        gap.assign(n, 1.e9f);
        load.assign(n, {});
        return true;
    }
    // A held point follows Target over the next step, whatever the cloth does.
    void hold(unsigned i, Point target)
    {
        inverse[i] = 0;
        goal[i] = target;
    }
    void release(unsigned i) { inverse[i] = 1 / mass[i]; }
    // Nothing can hang farther from an attachment than the cloth between them allows. Light
    // cloth on thin straps needs this: link by link, the weight takes too many passes to arrive.
    // Call once per attachment, after setting rest lengths. Slack 1.02 allows 2 percent stretch.
    void tether(const std::vector<unsigned>& anchors, float slack = 1.02f)
    {
        std::vector<std::vector<std::pair<unsigned, float>>> next(p.size());
        for (const auto& l : links)
            if (!l.bend)
            {
                next[l.a].push_back({l.b, l.rest});
                next[l.b].push_back({l.a, l.rest});
            }
        std::vector<float> far(p.size(), 1.e9f);
        std::vector<unsigned> from(p.size(), 0);
        using Item = std::pair<float, unsigned>;
        std::priority_queue<Item, std::vector<Item>, std::greater<Item>> open;
        for (auto a : anchors)
        {
            far[a] = 0;
            from[a] = a;
            open.push({0.f, a});
        }
        while (!open.empty())
        {
            const auto [d, at] = open.top();
            open.pop();
            if (d > far[at])
                continue;
            for (auto [to, length] : next[at])
                if (d + length < far[to])
                {
                    far[to] = d + length;
                    from[to] = from[at];
                    open.push({far[to], to});
                }
        }
        for (unsigned i = 0; i < p.size(); ++i)
            if (far[i] > 0 && far[i] < 1.e8f)
                tethers.push_back({from[i], i, far[i] * slack});
    }
    void untether() { tethers.clear(); }

    void advance(const DrapeStep& f, const Skin& skin)
    {
        if (p.empty() || !f.substeps || !(f.dt >= .0001f && f.dt <= .05f))
            return;
        const size_t n = p.size();
        const float h = f.dt / float(f.substeps), over = 1 / (h * h);
        const float damp = std::exp(-f.air * h);
        origin = p;
        for (size_t i = 0; i < n; ++i)
        {
            // Predict where the point will be, so a fast body cannot arrive unannounced.
            contact[i] = skin.nearest(p[i] + velocity[i] * f.dt, f.reach, contact[i].face);
            load[i] = {};
        }
        for (unsigned s = 0; s < f.substeps; ++s)
        {
            const float t0 = float(s) / f.substeps, t1 = float(s + 1) / f.substeps;
            for (size_t i = 0; i < n; ++i)
            {
                last[i] = p[i];
                if (inverse[i] <= 0)
                {
                    p[i] = mix(origin[i], goal[i], t1);
                    continue;
                }
                velocity[i] = ((velocity[i] - f.wind) * damp + f.wind + f.gravity * h).limit(f.speedLimit);
                p[i] += velocity[i] * h;
            }
            // Alternate the sweep so tension does not favour one side of the garment.
            for (size_t k = 0; k < links.size(); ++k)
            {
                const auto& l = links[(s & 1) ? links.size() - 1 - k : k];
                const float w = inverse[l.a] + inverse[l.b];
                if (w <= 0)
                    continue;
                const Point d = p[l.b] - p[l.a];
                const float len = d.norm();
                if (len < 1.e-6f)
                    continue;
                float give = l.compliance;
                if (!l.bend && len < l.rest)
                    give = std::max(give * f.buckling, 1.e-6f * f.buckling);
                const Point v = d * ((len - l.rest) / (len * (w + give * over)));
                p[l.a] += v * inverse[l.a];
                p[l.b] -= v * inverse[l.b];
            }
            for (const auto& l : tethers)
            {
                const float w = inverse[l.a] + inverse[l.b];
                const Point d = p[l.b] - p[l.a];
                if (w <= 0 || d.sq() <= l.length * l.length)
                    continue;
                const float len = d.norm();
                const Point v = d * ((len - l.length) / (len * w));
                p[l.a] += v * inverse[l.a];
                p[l.b] -= v * inverse[l.b];
            }
            if (f.separation > 0 && s % 4 == 3)
                grid.resolve(p, inverse, f.separation, [&](unsigned a, unsigned b)
                             { return (rest[a] - rest[b]).sq() > 4 * f.separation * f.separation; });
            for (size_t i = 0; i < n; ++i)
            {
                const auto& c = contact[i];
                if (c.face < 0 || inverse[i] <= 0)
                    continue;
                const unsigned* id = &skin.faces[size_t(c.face)];
                const Point a = Skin::blend(skin.before, id, c.weight), b = Skin::blend(skin.now, id, c.weight);
                const Point base = mix(a, b, t1), m = Skin::blend(skin.normal, id, c.weight).unit({0, 0, 1});
                const float depth = f.thickness - (p[i] - base).dot(m);
                if (depth <= 0)
                    continue;
                const Point start = p[i];
                p[i] += m * depth;
                const Point slip = (p[i] - last[i]) - (base - mix(a, b, t0)), side = slip - m * slip.dot(m);
                p[i] -= side.limit(f.friction * depth);
                load[i] -= (p[i] - start) * (mass[i] * over / float(f.substeps));
            }
            for (size_t i = 0; i < n; ++i)
                velocity[i] = inverse[i] > 0 ? ((p[i] - last[i]) / h).limit(f.speedLimit) : Point{};
        }
        for (size_t i = 0; i < n; ++i)
        {
            const auto& c = contact[i];
            if (c.face < 0)
            {
                gap[i] = f.reach;
                continue;
            }
            const unsigned* id = &skin.faces[size_t(c.face)];
            gap[i] = (p[i] - Skin::blend(skin.now, id, c.weight))
                         .dot(Skin::blend(skin.normal, id, c.weight).unit({0, 0, 1}));
        }
    }

private:
    struct Tether
    {
        unsigned a, b;
        float length;
    };
    std::vector<Tether> tethers;
    std::vector<Point> rest, last, goal, origin;
    Separation grid;
};
} // namespace af
