#include <cassert>
#include <cstdio>
#include <cmath>
#if __has_include("../../Source/Afterform/ShoalLens.h")
#include "../../Source/Afterform/ShoalLens.h"
#include "../../Source/Afterform/ShoalBed.h"
#if __has_include("../../Source/Afterform/ShoalMesh.h")
#include "../../Source/Afterform/ShoalMesh.h"
#endif
using af::Point;
using namespace station;
int main()
{
    Shoal s;
    assert(s.reset(Profile::Low, Scenario::Calm));
    for (int view = 0; view < 6; ++view)
    {
        for (int tick = 0; tick < 600; tick += 10)
        {
            auto c = frame(view, tick / 60., 0.f, 0.f, 1.f);
            assert(std::abs(c.forward.norm() - 1) < 1.e-5f && c.eye.z > .15f && c.lens > .15f && c.lens < 1.6f);
            assert(std::abs(c.right.dot(c.forward)) < 1.e-5f && std::abs(c.up.dot(c.forward)) < 1.e-5f);
            const auto ray = c.direction(0, 0);
            assert(ray.z < -.03f);
            Point hit;
            assert(c.pick(s, 0, 0, hit));
            assert(std::abs(hit.z) < .001f && std::abs(hit.x) < 4.8f && std::abs(hit.y) < 4.8f);
            assert(s.water(hit.x, hit.y).hasSurface());
            const auto above = c.direction(0, .1f), right = c.direction(.1f, 0);
            assert(above.z > ray.z && (right - ray).dot(c.right) > 0);
            if (view == 1)
                assert(std::abs(hit.y - Shoal::MarkerY) < .38f);
            if (view == 4)
            {
                // The macro lens must include the drop point and apex, not merely the right ocean.
                for (float h : {-.06f, .36f})
                {
                    Point delta = Point{.14f, .16f, h} - c.eye;
                    assert(delta.dot(c.forward) > 0
                           && std::abs(delta.dot(c.up)) < .55f * c.lens * delta.dot(c.forward));
                }
                assert(c.eye.z < .9f && c.eye.x > -2.f && c.lens < .55f);
            }
            if (view == 5)
                assert(c.eye.z < .78f && hit.x < -1.6f);
            auto portrait = frame(view, tick / 60., 0, 0, 1, 9.f / 16);
            assert(portrait.lens < .54f * c.lens && portrait.lens > .28f * c.lens);
            assert(portrait.pick(s, 0, 0, hit));
            assert(!c.pick(s, NAN, 0, hit));
        }
    }
    // The survey obstructs a shallow left ray, but not the centre or the same ray over open sand.
    const auto shore = frame(0, 0, 0, 0, 1);
    Point behind{42, 42, 42};
    assert(s.reset(Profile::High, Scenario::Calm));
    assert(shore.pick(s, -.6f, .07f, behind) && behind.x > 2.9f);
    assert(s.reset(Profile::High, Scenario::Calm, true, survey));
    assert(shore.pick(s, 0, 0, behind) && s.water(behind.x, behind.y).hasSurface());
    const auto clear = behind;
    assert(!shore.pick(s, -.6f, .07f, behind) && "picked water through the solid left bank");
    assert((behind - clear).sq() == 0);
    assert(s.reset(Profile::Medium, Scenario::Coast));
    const auto c = frame(2, 2., 0, 0, 1.);
    for (int i = 0; i < 320; i++)
    {
        assert(s.tick());
        Point p;
        assert(c.pick(s, 0, 0, p));
        auto sample = s.water(p.x, p.y);
        assert(sample.hasSurface() && std::abs(sample.surface.z * .01f - p.z) < .03f);
    }
    std::puts("PASS six playable lenses: landscape, portrait, water contact, macro and moving shots");
#if __has_include("../../Source/Afterform/ShoalMesh.h")
    for (int q = 0; q < 3; ++q)
    {
        const station::SurfaceGrid g(q);
        assert(g.nx() > 0 && g.ny() > 0 && g.nx() * g.ny() < 300000);
        assert(g.x(0) <= -6 && g.y(0) < -800 && g.x(g.nx() - 1) > 800 && g.y(g.ny() - 1) > 800);
        const float gap = q == 0 ? .106f : q == 1 ? .063f : .037f;
        for (int i = 1; i < g.nx(); ++i)
        {
            float a = g.x(i - 1), b = g.x(i);
            assert(b > a);
            if (a >= -4.8 && b <= 4.8)
                assert(b - a <= gap);
        }
        for (int i = 1; i < g.ny(); ++i)
        {
            float a = g.y(i - 1), b = g.y(i);
            assert(b > a);
            if (a >= -4.8 && b <= 4.8)
                assert(b - a <= gap);
            assert(std::abs(a + g.y(g.ny() - i)) < .001f);
        }
        std::printf("water detail %d: %d x %d vertices\n", q, g.nx(), g.ny());
    }
#else
    std::puts("FAIL no world water geometry");
    return 1;
#endif
}
#else
int main()
{
    std::puts("FAIL no coastal camera");
    return 1;
}
#endif
