#pragma once
#include "AFContactFrame.h"
#include "AFSeparation.h"
#include <array>
#include <map>
#include <queue>
#include <utility>
#include <vector>
#if !defined(AF_DRAPE_SSE)
#if defined(__SSE2__) || defined(_M_X64)
#define AF_DRAPE_SSE 1
#else
#define AF_DRAPE_SSE 0
#endif
#endif
#if AF_DRAPE_SSE
#include <emmintrin.h>
#endif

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
    float moved = 0; // farthest any vertex went in the last move, cm

    void bind(std::vector<Point> points, std::vector<unsigned> triangles)
    {
        faces = std::move(triangles);
        now = before = std::move(points);
        refresh();
    }
    void move(const std::vector<Point>& points)
    {
        before.swap(now);
        now = points;
        float most = 0;
        for (size_t i = 0; i < now.size(); ++i)
            most = std::max(most, (now[i] - before[i]).sq());
        moved = std::sqrt(most);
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
                        {
                            const Ball& ball = balls[items[at] / 3];
                            const float room = best.distance + ball.radius;
                            if ((p - ball.centre).sq() < room * room)
                                test(p, int(items[at]), best);
                        }
                    }
        }
        return best;
    }

private:
    struct Ball
    {
        Point centre;
        float radius;
    };
    std::vector<Ball> balls;
    std::vector<unsigned> start, items, next;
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
        balls.resize(faces.size() / 3);
        for (size_t f = 0; f < faces.size(); f += 3)
        {
            const Point a = now[faces[f]], b = now[faces[f + 1]], c = now[faces[f + 2]], n = (b - a).cross(c - a);
            const Point m = (a + b + c) / 3;
            balls[f / 3] = {m, std::sqrt(std::max({(a - m).sq(), (b - m).sq(), (c - m).sq()}))};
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
        next.assign(start.begin(), start.end() - 1);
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
    float dt = 1.f / 60;
    unsigned substeps = 16;
    // Times per step that contact is looked up. One is enough unless cloth slides very fast.
    unsigned looks = 1;
    // Cloth rests this far off the skin. Friction is Coulomb, relative to the moving skin.
    float thickness = .3f, friction = .5f, reach = 2.4f;
    // Air slows cloth along its surface by Air per second, and across it by Billow. The
    // difference is what makes a skirt float and a cape flap.
    float air = .1f, billow = 12.f;
    // Cloth points stay this far from each other. Zero turns it off. Folds pass through each other
    // when this is much smaller than the weave: use spacing() for a distance that suits the mesh.
    float separation = .3f;
    // Woven cloth buckles rather than shortens. Links resist squeezing this much less than pulling.
    float buckling = 8.f;
    // Thread friction: neighbours even out their speed at this rate per second.
    float calm = 6.f;
    // Share of each link's error fixed per substep. At 1, neighbouring links overcorrect each other
    // and cloth lying on a curved surface never comes to rest.
    float relax = .5f;
    float speedLimit = 1200.f;
    float floor = -1.e9f;
};

// Runs everything on the calling thread. An engine can pass its own ParallelFor instead.
struct Serial
{
    template <typename Body> void operator()(size_t count, Body body) const { body(size_t(0), count); }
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
    std::vector<Point> p, velocity, normal;
    std::vector<float> mass, inverse;
    std::vector<unsigned> indices;
    // Results of the last step, per cloth point. Gap is the signed distance to the skin in cm.
    // Where contact[i].face < 0 it is only a lower bound. Load is the push on the skin, in dyn.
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
        std::vector<Link> made;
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
                    made.push_back({a, b, (points[a] - points[b]).norm(), stretch, false});
                else if (it->second != c)
                    made.push_back({it->second, c, (points[it->second] - points[c]).norm(), bending, true});
            }
        }
        const size_t n = points.size();
        indices = faces;
        p = rest = goal = points;
        if (!setLinks(std::move(made)))
        {
            p.clear();
            return false;
        }
        velocity.assign(n, {});
        normal.assign(n, {0, 0, 1});
        mass.resize(n);
        inverse.resize(n);
        for (size_t i = 0; i < n; ++i)
        {
            mass[i] = std::max(area[i] * gramsPerCm2, 1.e-5f);
            inverse[i] = 1 / mass[i];
        }
        tethers.clear();
        contact.assign(n, {});
        gap.assign(n, 0.f);
        load.assign(n, {});
        return true;
    }

    const std::vector<Link>& links() const { return list; }
    // The self distance that keeps folds apart: three quarters of a typical edge.
    float spacing() const
    {
        std::vector<float> edge;
        for (const auto& l : list)
            if (!l.bend)
                edge.push_back(l.rest);
        if (edge.empty())
            return 0;
        std::nth_element(edge.begin(), edge.begin() + long(edge.size() / 2), edge.end());
        return .75f * edge[edge.size() / 2];
    }
    // Tailoring: a longer rest length adds fabric, a shorter one gathers it.
    void setRest(size_t link, float length) { list[link].rest = std::max(length, 1.e-4f); }
    // Replaces every link. They are reordered into groups that share no point, so each group can
    // be solved side by side and the result never depends on the number of threads.
    bool setLinks(std::vector<Link> next)
    {
        for (const auto& l : next)
            if (l.a >= p.size() || l.b >= p.size() || l.a == l.b || !(l.rest > 1.e-5f) || !(l.compliance >= 0))
                return false;
        // Visit links in a scattered order. Mesh order would let tension lean to one side.
        const auto scatter = [](const Link& l)
        { return Separation::key(int(l.a), int(l.b), int(l.a ^ l.b)) * 2654435761u; };
        std::stable_sort(next.begin(), next.end(),
                         [&](const Link& a, const Link& b) { return scatter(a) < scatter(b); });
        std::vector<std::vector<Link>> groups;
        std::vector<std::vector<bool>> used;
        for (const auto& l : next)
        {
            size_t g = 0;
            while (g < groups.size() && (used[g][l.a] || used[g][l.b]))
                ++g;
            if (g == groups.size())
            {
                groups.emplace_back();
                used.emplace_back(p.size(), false);
            }
            used[g][l.a] = used[g][l.b] = true;
            groups[g].push_back(l);
        }
        list.clear();
        group.assign(1, 0);
        for (const auto& g : groups)
        {
            list.insert(list.end(), g.begin(), g.end());
            group.push_back(list.size());
        }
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
    // Call once per held attachment, after setting rest lengths. Slack 1.02 allows 2 percent stretch.
    void tether(const std::vector<unsigned>& anchors, float slack = 1.02f)
    {
        std::vector<std::vector<std::pair<unsigned, float>>> next(p.size());
        for (const auto& l : list)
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
    // Put the cloth somewhere else at rest, for a reset or a teleport.
    void place(const std::vector<Point>& points)
    {
        if (points.size() != p.size())
            return;
        p = goal = points;
        velocity.assign(p.size(), {});
        contact.assign(p.size(), {});
        gap.assign(p.size(), 0.f);
    }

    // Solids are capsules and spheres, given where they were and where they are now.
    template <typename Run = Serial>
    void advance(const DrapeStep& f, const Skin& skin, const ContactFrame& solids = {},
                 const ContactFrame& were = {}, Run run = {})
    {
        if (p.empty() || !f.substeps || !(f.dt >= .0001f && f.dt <= .05f))
            return;
        const size_t n = p.size();
        const float h = f.dt / float(f.substeps), over = 1 / (h * h);
        gather(f, solids, were);
        if (f.separation > 0)
            pair(f.separation);
        face();
        const float along = std::exp(-f.air * h), across = std::exp(-(f.air + f.billow) * h);
        q.resize(n);
        last.resize(n);
        for (size_t i = 0; i < n; ++i)
        {
            q[i] = {p[i].x, p[i].y, p[i].z, inverse[i]};
            load[i] = {};
        }
        const unsigned looks = std::clamp(f.looks, 1u, f.substeps);
        for (unsigned s = 0; s < f.substeps; ++s)
        {
            const float t0 = float(s) / f.substeps, t1 = float(s + 1) / f.substeps;
            if (!s || s * looks / f.substeps != (s - 1) * looks / f.substeps)
                find(f, skin, t0, 1.f / float(looks), run);
            for (size_t i = 0; i < n; ++i)
            {
                last[i] = q[i];
                if (q[i].w <= 0)
                {
                    q[i].set(mix(p[i], goal[i], t1));
                    continue;
                }
                const Point v = velocity[i] - f.wind, out = normal[i] * v.dot(normal[i]);
                velocity[i] = ((v - out) * along + out * across + f.wind + f.gravity * h).limit(f.speedLimit);
                q[i].add(velocity[i] * h);
            }
            // Alternate the sweep so tension does not favour one side of the garment.
            const size_t groups = group.size() - 1;
            for (size_t g = 0; g < groups; ++g)
            {
                const size_t k = (s & 1) ? groups - 1 - g : g, first = group[k];
                const size_t size = group[k + 1] - first;
                const auto part = [&](size_t a, size_t b) { pull(first + a, first + b, over, f); };
                if (size >= 4096)
                    run(size, part);
                else
                    part(0, size);
            }
            for (const auto& l : tethers)
            {
                if (q[l.b].w <= 0)
                    continue;
                const Point d = q[l.b].at() - q[l.a].at();
                const float far = d.sq();
                if (far > l.length * l.length)
                    q[l.b].add(d * (l.length / std::sqrt(far) - 1));
            }
            if (f.separation > 0 && s % 4 == 3)
                part(f.separation);
            for (const auto& c : touch)
            {
                Node& at = q[c.point];
                const Point base = mix(c.from, c.to, t1);
                const float depth = c.lift - (at.at() - base).dot(c.out);
                if (depth <= 0 || at.w <= 0)
                    continue;
                const Point start = at.at(), up = start + c.out * depth;
                const Point slip = (up - last[c.point].at()) - (c.to - c.from) * (t1 - t0);
                at.set(up - (slip - c.out * slip.dot(c.out)).limit(f.friction * depth));
                if (c.skin)
                    load[c.point] -= (at.at() - start) * (mass[c.point] * over / float(f.substeps));
            }
            for (const auto& c : bump)
                strike(c, solids, were, t0, t1, f);
            for (size_t i = 0; i < n; ++i)
                velocity[i] = q[i].w > 0 ? ((q[i].at() - last[i].at()) / h).limit(f.speedLimit) : Point{};
        }
        for (size_t i = 0; i < n; ++i)
            p[i] = q[i].at();
        if (f.calm > 0)
            soothe(1 - std::exp(-f.calm * f.dt));
        for (const auto& c : touch)
            if (c.skin)
                gap[c.point] = (p[c.point] - c.to).dot(c.out);
    }

private:
    struct Node
    {
        float x, y, z, w; // w is the inverse mass
        Point at() const { return {x, y, z}; }
        void set(Point v) { x = v.x, y = v.y, z = v.z; }
        void add(Point v) { x += v.x, y += v.y, z += v.z; }
    };
    struct Tether
    {
        unsigned a, b;
        float length;
    };
    // A plane that carries one cloth point through the step.
    struct Touch
    {
        unsigned point;
        bool skin;
        Point from, to, out;
        float lift;
    };
    struct Bump
    {
        unsigned point, solid;
    };
    std::vector<Link> list;
    std::vector<size_t> group;
    std::vector<Tether> tethers;
    std::vector<Point> rest, goal;
    std::vector<Node> q, last;
    std::vector<Touch> touch;
    std::vector<Bump> bump;
    std::vector<std::pair<unsigned, unsigned>> close;
    std::vector<int> heads;
    std::vector<Separation::Cell> cells;

    // Nearest skin for each point. The search runs on the skin as it will be at the end of the
    // step, so a point in contact is first carried along with the skin under it. Guessing from
    // the cloth's own speed instead would feed any wobble back into the contact plane.
    // A point that was well clear cannot have arrived yet and waits until it could have.
    template <typename Run> void find(const DrapeStep& f, const Skin& skin, float t, float share, Run& run)
    {
        run(p.size(),
            [&](size_t from, size_t to)
            {
                for (size_t i = from; i < to; ++i)
                {
                    const Point at = q[i].at();
                    auto& c = contact[i];
                    const float travel = (velocity[i].norm() * f.dt + skin.moved) * share;
                    if (c.face < 0)
                    {
                        if (gap[i] > f.thickness + 2 * travel + .05f)
                        {
                            gap[i] -= travel;
                            continue;
                        }
                    }
                    Point ahead{};
                    if (c.face >= 0)
                    {
                        const unsigned* id = &skin.faces[size_t(c.face)];
                        ahead = Skin::blend(skin.now, id, c.weight) - Skin::blend(skin.before, id, c.weight);
                    }
                    c = skin.nearest(at + ahead * (1 - t), f.reach, c.face);
                    if (c.face < 0)
                        gap[i] = std::max(0.f, f.reach - skin.moved - travel);
                }
            });
        touch.clear();
        for (unsigned i = 0; i < p.size(); ++i)
        {
            const auto& c = contact[i];
            if (c.face >= 0)
            {
                const unsigned* id = &skin.faces[size_t(c.face)];
                touch.push_back({i, true, Skin::blend(skin.before, id, c.weight),
                                 Skin::blend(skin.now, id, c.weight),
                                 Skin::blend(skin.normal, id, c.weight).unit({0, 0, 1}), f.thickness});
            }
            const Point at = q[i].at();
            if (at.z + std::min(velocity[i].z, 0.f) * f.dt < f.floor + 5)
            {
                const Point on{at.x, at.y, f.floor};
                touch.push_back({i, false, on, on, {0, 0, 1}, f.thickness});
            }
        }
    }
    void gather(const DrapeStep& f, const ContactFrame& solids, const ContactFrame& were)
    {
        bump.clear();
        for (unsigned k = 0; k < solids.count; ++k)
        {
            const Collider& c = solids[k];
            const Collider& b = were.count == solids.count ? were[k] : c;
            const float shift = std::max((c.a - b.a).norm(), (c.b - b.b).norm());
            for (unsigned i = 0; i < p.size(); ++i)
            {
                const float room = c.radius + f.thickness + shift + velocity[i].norm() * f.dt + 1;
                if ((p[i] - c.nearest(p[i])).sq() < room * room)
                    bump.push_back({i, k});
            }
        }
    }
    void strike(const Bump& c, const ContactFrame& solids, const ContactFrame& were, float t0, float t1,
                const DrapeStep& f)
    {
        Node& at = q[c.point];
        if (at.w <= 0)
            return;
        const Collider& to = solids[c.solid];
        const Collider& from = were.count == solids.count ? were[c.solid] : to;
        const Point a0 = mix(from.a, to.a, t0), b0 = mix(from.b, to.b, t0);
        const Point a1 = mix(from.a, to.a, t1), b1 = mix(from.b, to.b, t1), axis = b1 - a1;
        const Point start = at.at();
        const float u = sat((start - a1).dot(axis) / std::max(axis.sq(), 1.e-8f)), room = to.radius + f.thickness;
        const Point on = a1 + axis * u, d = start - on;
        if (d.sq() >= room * room)
            return;
        const Point out = d.unit({0, 0, 1});
        const float depth = room - d.dot(out);
        const Point up = start + out * depth, slip = (up - last[c.point].at()) - (on - (a0 + (b0 - a0) * u));
        at.set(up - (slip - out * slip.dot(out)).limit(f.friction * depth));
    }
    void face()
    {
        normal.assign(p.size(), {});
        for (size_t f = 0; f < indices.size(); f += 3)
        {
            const unsigned a = indices[f], b = indices[f + 1], c = indices[f + 2];
            const Point m = (p[b] - p[a]).cross(p[c] - p[a]);
            normal[a] += m;
            normal[b] += m;
            normal[c] += m;
        }
        for (auto& m : normal)
            m = m.unit({0, 0, 1});
    }
    // One group of links. No two share a point, so four can be read, solved and written at once.
    // Written out by hand because compilers disagree on whether they can vectorise it.
    void pull(size_t from, size_t to, float over, const DrapeStep& f)
    {
        size_t k = from;
#if AF_DRAPE_SSE
        const __m128 tiny = _mm_set1_ps(1.e-12f), relax = _mm_set1_ps(f.relax), rate = _mm_set1_ps(over);
        for (; k + 4 <= to; k += 4)
        {
            const Link* l = &list[k];
            __m128 a[4], b[4], d[4];
            for (int i = 0; i < 4; ++i)
            {
                a[i] = _mm_loadu_ps(&q[l[i].a].x);
                b[i] = _mm_loadu_ps(&q[l[i].b].x);
                d[i] = _mm_sub_ps(b[i], a[i]);
            }
            _MM_TRANSPOSE4_PS(d[0], d[1], d[2], d[3]);
            const __m128 ia = _mm_setr_ps(q[l[0].a].w, q[l[1].a].w, q[l[2].a].w, q[l[3].a].w);
            const __m128 ib = _mm_setr_ps(q[l[0].b].w, q[l[1].b].w, q[l[2].b].w, q[l[3].b].w);
            const __m128 length = _mm_setr_ps(l[0].rest, l[1].rest, l[2].rest, l[3].rest);
            const __m128 give = _mm_setr_ps(l[0].compliance, l[1].compliance, l[2].compliance, l[3].compliance);
            const __m128 slack =
                _mm_setr_ps(squeeze(l[0], f), squeeze(l[1], f), squeeze(l[2], f), squeeze(l[3], f));
            const __m128 len = _mm_sqrt_ps(_mm_add_ps(_mm_add_ps(_mm_mul_ps(d[0], d[0]), _mm_mul_ps(d[1], d[1])),
                                                      _mm_add_ps(_mm_mul_ps(d[2], d[2]), tiny)));
            const __m128 is = _mm_cmplt_ps(len, length);
            const __m128 soft = _mm_or_ps(_mm_and_ps(is, slack), _mm_andnot_ps(is, give));
            const __m128 stiff = _mm_add_ps(_mm_add_ps(ia, ib), _mm_add_ps(_mm_mul_ps(soft, rate), tiny));
            const __m128 push = _mm_div_ps(_mm_mul_ps(relax, _mm_sub_ps(len, length)), _mm_mul_ps(len, stiff));
            __m128 x = _mm_mul_ps(d[0], push), y = _mm_mul_ps(d[1], push), z = _mm_mul_ps(d[2], push);
            __m128 none = _mm_setzero_ps();
            _MM_TRANSPOSE4_PS(x, y, z, none);
            const __m128 by[4] = {x, y, z, none};
            for (int i = 0; i < 4; ++i)
            {
                _mm_storeu_ps(&q[l[i].a].x, _mm_add_ps(a[i], _mm_mul_ps(by[i], _mm_set1_ps(q[l[i].a].w))));
                _mm_storeu_ps(&q[l[i].b].x, _mm_sub_ps(b[i], _mm_mul_ps(by[i], _mm_set1_ps(q[l[i].b].w))));
            }
        }
#endif
        for (; k < to; ++k)
        {
            const Link& l = list[k];
            Node &a = q[l.a], &b = q[l.b];
            const Point d = b.at() - a.at();
            const float len = std::sqrt(d.sq() + 1.e-12f);
            const float soft = len < l.rest ? squeeze(l, f) : l.compliance;
            const Point v = d * (f.relax * (len - l.rest) / (len * (a.w + b.w + soft * over + 1.e-12f)));
            a.add(v * a.w);
            b.add(v * -b.w);
        }
    }
    static float squeeze(const Link& l, const DrapeStep& f)
    {
        return l.bend ? l.compliance : std::max(l.compliance, 1.e-6f) * f.buckling;
    }
    // Pairs of cloth points that could meet during this step, apart from neighbours in the pattern.
    void pair(float keep)
    {
        const float room = keep * 1.6f, near = 4 * keep * keep;
        close.clear();
        size_t count = 128;
        while (count < p.size() * 2)
            count *= 2;
        heads.assign(count, -1);
        cells.resize(p.size());
        for (unsigned i = 0; i < p.size(); ++i)
        {
            const Point at = p[i] / room;
            const int x = int(std::floor(at.x)), y = int(std::floor(at.y)), z = int(std::floor(at.z));
            for (int u = x - 1; u <= x + 1; ++u)
                for (int v = y - 1; v <= y + 1; ++v)
                    for (int w = z - 1; w <= z + 1; ++w)
                        for (int j = heads[Separation::key(u, v, w) & (count - 1)]; j != -1; j = cells[j].next)
                            if (cells[j].x == u && cells[j].y == v && cells[j].z == w
                                && (p[i] - p[j]).sq() < room * room && (rest[i] - rest[j]).sq() > near)
                                close.push_back({i, unsigned(j)});
            int& first = heads[Separation::key(x, y, z) & (count - 1)];
            cells[i] = {x, y, z, first};
            first = int(i);
        }
    }
    void part(float keep)
    {
        for (auto [i, j] : close)
        {
            Node &a = q[i], &b = q[j];
            const Point d = a.at() - b.at();
            const float d2 = d.sq(), w = a.w + b.w;
            if (d2 >= keep * keep || w <= 0)
                continue;
            const float r = std::sqrt(d2);
            const Point v = (r < 1.e-5f ? Point{1, 0, 0} : d / r) * ((keep - r) / w);
            a.add(v * a.w);
            b.add(v * -b.w);
        }
    }
    // Equal and opposite, so the garment as a whole keeps its momentum.
    void soothe(float share)
    {
        for (const auto& l : list)
        {
            const float w = inverse[l.a] + inverse[l.b];
            if (l.bend || inverse[l.a] <= 0 || inverse[l.b] <= 0)
                continue;
            const Point j = (velocity[l.b] - velocity[l.a]) * (share / w);
            velocity[l.a] += j * inverse[l.a];
            velocity[l.b] -= j * inverse[l.b];
        }
    }
};
} // namespace af
