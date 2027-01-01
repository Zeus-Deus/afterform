#include <cassert>
#include <cstdio>
#include "AFDrape.h"
using namespace af;
static void sheet(int n, float size, float z, std::vector<Point>& v, std::vector<unsigned>& f, float x = 0)
{
    for (int i = 0; i <= n; ++i)
        for (int j = 0; j <= n; ++j)
            v.push_back({x + size * (float(i) / float(n) - .5f), size * (float(j) / float(n) - .5f), z});
    for (int i = 0; i < n; ++i)
        for (int j = 0; j < n; ++j)
        {
            const unsigned a = unsigned(i * (n + 1) + j), b = a + 1, c = a + unsigned(n) + 1, d = c + 1;
            f.insert(f.end(), {a, c, b, b, c, d});
        }
}
static std::vector<Point> tilt(std::vector<Point> v, float angle)
{
    for (auto& p : v)
        p = {p.x * std::cos(angle) - p.z * std::sin(angle), p.y, p.x * std::sin(angle) + p.z * std::cos(angle)};
    return v;
}
// Travel along a slope after one second, for a patch that starts at rest on it.
static float slide(float angle)
{
    std::vector<Point> ground, v;
    std::vector<unsigned> faces, f;
    sheet(24, 60, 0, ground, faces);
    sheet(10, 6, .3f, v, f);
    Skin skin;
    skin.bind(tilt(ground, angle), faces);
    Drape cloth;
    assert(cloth.build(tilt(v, angle), f));
    DrapeStep step;
    step.friction = .4f;
    step.air = 0;
    const Point from = cloth.p[60];
    for (int i = 0; i < 120; ++i)
        cloth.advance(step, skin);
    return (cloth.p[60] - from).norm();
}
// Splits the work the way a thread pool would, but in reverse, so any hidden order shows up.
struct Backwards
{
    template <typename Body> void operator()(size_t count, Body body) const
    {
        for (size_t part = 7; part-- > 0;)
            body(count * part / 7, count * (part + 1) / 7);
    }
};
// Cloth edges that pass through a cloth triangle they do not belong to.
static int crossings(const Drape& d)
{
    int count = 0;
    for (const auto& l : d.links())
        for (size_t f = 0; !l.bend && f < d.indices.size(); f += 3)
        {
            const unsigned* id = &d.indices[f];
            if (l.a == id[0] || l.a == id[1] || l.a == id[2] || l.b == id[0] || l.b == id[1] || l.b == id[2])
                continue;
            const Point a = d.p[l.a], e = d.p[l.b] - a, u = d.p[id[1]] - d.p[id[0]], w = d.p[id[2]] - d.p[id[0]];
            const Point h = e.cross(w), q = a - d.p[id[0]], r = q.cross(u);
            const float det = u.dot(h);
            if (std::abs(det) < 1.e-7f)
                continue;
            const float x = q.dot(h) / det, y = e.dot(r) / det, z = w.dot(r) / det;
            count += x > 0 && y > 0 && x + y < 1 && z > 0 && z < 1;
        }
    return count;
}
// A curtain gathered to a third of its width and swung from its rail, so its folds press together.
static float curtain(bool apart)
{
    std::vector<Point> v;
    std::vector<unsigned> f;
    sheet(24, 48, 0, v, f);
    for (auto& p : v)
        p = {p.x, .3f * std::sin(p.x * .8f), p.y + 100};
    Drape d;
    assert(d.build(v, f));
    std::vector<unsigned> rail;
    for (unsigned i = 0; i < v.size(); ++i)
        if (v[i].z > 123.9f)
            rail.push_back(i);
    d.tether(rail);
    Skin none;
    none.bind({{900, 0, 0}, {901, 0, 0}, {900, 1, 0}}, {0, 1, 2});
    DrapeStep step;
    step.separation = apart ? d.spacing() : 0.f;
    float sum = 0;
    int seen = 0;
    for (int i = 0; i < 480; ++i)
    {
        const float t = float(i) / 60, tight = 1 - .65f * ease(t / 2), swing = 8 * std::sin(3 * t) * sat(t - 2);
        for (auto k : rail)
            d.hold(k, {v[k].x * tight, v[k].y + swing, v[k].z});
        d.advance(step, none);
        if (i >= 180 && i % 10 == 0)
        {
            sum += float(crossings(d));
            ++seen;
        }
    }
    return sum / float(seen);
}
int main()
{
    // Hanging folds stay apart at the spacing the solver suggests, and because of it.
    const float loose = curtain(false), kept = curtain(true);
    printf("gathered curtain: %.1f crossings a frame without spacing, %.1f with\n", loose, kept);
    fflush(stdout);
    assert(kept * 4 < loose);

    Drape bad;
    assert(!bad.build({}, {}) && !bad.build({{0, 0, 0}, {1, 0, 0}, {NAN, 0, 0}}, {0, 1, 2})
           && !bad.build({{0, 0, 0}, {1, 0, 0}, {0, 1, 0}}, {0, 1, 7}));

    // The nearest-point search agrees with testing every triangle, with and without a guess.
    std::vector<Point> ground;
    std::vector<unsigned> faces;
    sheet(24, 40, 0, ground, faces);
    for (auto& p : ground)
        p.z = 2.f * std::sin(p.x * .3f) * std::cos(p.y * .25f);
    Skin skin;
    skin.bind(ground, faces);
    for (int i = 0; i < 400; ++i)
    {
        const Point p{std::sin(float(i) * 1.7f) * 16, std::sin(float(i) * 2.9f) * 16, std::sin(float(i) * .7f) * 4};
        Skin wide = skin;
        wide.cell = 50; // one cell holds everything
        wide.bind(ground, faces);
        const auto a = skin.nearest(p, 6), b = wide.nearest(p, 6), c = skin.nearest(p, 6, 3 * (i % 100));
        assert(std::abs(a.distance - b.distance) < 1.e-3f && std::abs(a.distance - c.distance) < 1.e-3f);
    }
    assert(skin.nearest({0, 0, 40}, 3).face < 0);

    // At rest the skin carries exactly the weight of the cloth, and nothing sinks in.
    std::vector<Point> v;
    std::vector<unsigned> f;
    sheet(20, 14, 3.2f, v, f);
    Drape cloth;
    assert(cloth.build(v, f));
    DrapeStep step;
    step.air = 12;
    for (int i = 0; i < 600; ++i)
        cloth.advance(step, skin);
    float weight = 0, carried = 0, lowest = 1.e9f;
    for (size_t i = 0; i < cloth.p.size(); ++i)
    {
        assert(cloth.p[i].finite());
        weight += cloth.mass[i] * 980.665f;
        carried -= cloth.load[i].z;
        lowest = std::min(lowest, cloth.gap[i]);
    }
    assert(std::abs(carried / weight - 1) < .03f && lowest > step.thickness * .8f);

    // The body lifts it. Contact is measured against the moving skin, not the old one.
    auto raised = ground;
    for (int i = 0; i < 60; ++i)
    {
        for (auto& p : raised)
            p.z += .25f;
        skin.move(raised);
        cloth.advance(step, skin);
        for (float g : cloth.gap)
            assert(g > 0);
    }

    // Coulomb friction: tan(angle) against 0.4 decides whether a patch stays.
    const float held = slide(std::atan(.3f)), slid = slide(std::atan(.55f));
    assert(held < .25f && slid > 25);

    // A heavy sheet on two corners hangs from the tether instead of stretching away.
    std::vector<Point> flat;
    std::vector<unsigned> g;
    sheet(40, 40, 200, flat, g);
    float drop[2];
    for (int with = 0; with < 2; ++with)
    {
        Drape hung;
        assert(hung.build(flat, g, .03f));
        const std::vector<unsigned> corner[2] = {{0}, {40}};
        for (auto& c : corner)
        {
            hung.hold(c[0], flat[c[0]]);
            if (with)
                hung.tether(c);
        }
        Skin empty;
        empty.bind({{900, 0, 0}, {901, 0, 0}, {900, 1, 0}}, {0, 1, 2});
        step.air = 6;
        for (int i = 0; i < 480; ++i)
            hung.advance(step, empty);
        float low = 1.e9f;
        for (const auto& p : hung.p)
            low = std::min(low, p.z);
        drop[with] = 200 - low;
        assert((hung.p[0] - flat[0]).norm() < 1.e-4f);
    }
    assert(drop[1] < drop[0] && drop[1] < 58);

    // How the work is split does not change a single bit of the result.
    std::vector<Point> first;
    for (int split = 0; split < 2; ++split)
    {
        Drape same;
        assert(same.build(v, f));
        skin.bind(ground, faces);
        for (int i = 0; i < 90; ++i)
        {
            for (size_t k = 0; k < raised.size(); ++k)
                raised[k] = ground[k] + Point{0, 0, std::sin(float(i) * .1f)};
            skin.move(raised);
            if (split)
                same.advance(DrapeStep{}, skin, {}, {}, Backwards{});
            else
                same.advance(DrapeStep{}, skin);
        }
        if (split)
            for (size_t i = 0; i < first.size(); ++i)
                assert((first[i] - same.p[i]).sq() == 0);
        first = same.p;
    }

    // A moving ball pushes cloth aside and never ends up inside it. The floor stops the rest.
    Skin none;
    none.bind({{900, 0, 0}, {901, 0, 0}, {900, 1, 0}}, {0, 1, 2});
    std::vector<Point> hem;
    std::vector<unsigned> hemFaces;
    sheet(40, 40, 30, hem, hemFaces);
    Drape fallen;
    assert(fallen.build(hem, hemFaces));
    ContactFrame ball, was;
    ball.add({{0, 0, 14}, {0, 0, 14}, 9, -1});
    DrapeStep drop3;
    drop3.floor = 0;
    float inside = 1.e9f, under = 1.e9f;
    for (int i = 0; i < 300; ++i)
    {
        was = ball;
        const Point at{10 * std::sin(float(i) * .03f), 0, 14};
        ball.shapes[0].a = ball.shapes[0].b = at;
        fallen.advance(drop3, none, ball, was);
        for (const auto& p : fallen.p)
        {
            inside = std::min(inside, (p - at).norm() - 9);
            under = std::min(under, p.z);
        }
    }
    assert(inside > 0 && under > 0);

    // Cloth lying on a curved surface comes to rest instead of shivering.
    Drape calm;
    assert(calm.build(v, f));
    skin.bind(ground, faces);
    float shiver = 0;
    for (int i = 0; i < 720; ++i)
    {
        const auto before = calm.p;
        calm.advance(DrapeStep{}, skin);
        if (i >= 600)
            for (size_t k = 0; k < before.size(); ++k)
                shiver = std::max(shiver, (calm.p[k] - before[k]).norm());
    }
    assert(shiver < .02f);

    // Links can be retailored, but not with nonsense.
    auto links = cloth.links();
    assert(cloth.setLinks(links) && cloth.links().size() == links.size());
    links[0].rest = NAN;
    assert(!cloth.setLinks(links));

    // A held point arrives where the caller put it.
    cloth.hold(5, {1, 2, 60});
    cloth.advance(step, skin);
    assert((cloth.p[5] - Point{1, 2, 60}).norm() < 1.e-4f);
    printf("PASS drape: carries %.1f%% of its weight, holds at 0.30 (%.2f cm), slides at 0.55 (%.0f cm), "
           "hangs %.0f cm tethered against %.0f, rests within %.3f mm\n",
           100 * carried / weight, held, slid, drop[1], drop[0], 10 * shiver);
}
