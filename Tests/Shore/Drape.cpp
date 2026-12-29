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
    sheet(10, 6, .16f, v, f);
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
int main()
{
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
        Skin none;
        none.bind({{900, 0, 0}, {901, 0, 0}, {900, 1, 0}}, {0, 1, 2});
        step.air = 6;
        for (int i = 0; i < 480; ++i)
            hung.advance(step, none);
        float low = 1.e9f;
        for (const auto& p : hung.p)
            low = std::min(low, p.z);
        drop[with] = 200 - low;
        assert((hung.p[0] - flat[0]).norm() < 1.e-4f);
    }
    assert(drop[1] < drop[0] && drop[1] < 58);

    // A held point arrives where the caller put it.
    cloth.hold(5, {1, 2, 60});
    cloth.advance(step, skin);
    assert((cloth.p[5] - Point{1, 2, 60}).norm() < 1.e-4f);
    printf("PASS drape: carries %.1f%% of its weight, holds at 0.30 (%.2f cm), slides at 0.55 (%.0f cm), "
           "hangs %.0f cm tethered against %.0f\n",
           100 * carried / weight, held, slid, drop[1], drop[0]);
}
