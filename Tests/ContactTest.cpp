#include "AfterformContact.h"
#include <cassert>
#include <cmath>
#include <cstdio>
using namespace afterform;
int main()
{
    const Vec outward{1, 0, 0}, lateral{0, -1, 0}, drag{0, -4, 4};
    double peak[6] = {};
    for (int id = 1; id <= 5; ++id)
    {
        LocalContact c;
        bool rebound = false;
        double drift = 0;
        for (int i = 1; i <= 360; ++i)
        {
            c.step(1. / 120., id, i / 120., i < 76, outward, lateral, drag, .85, 1., .51, .38, .28);
            auto d = c.displacement;
            peak[id] = std::max(peak[id], d.length());
            drift = std::max(drift, std::abs(d.y));
            if ((i > 77 || id == 1 || id > 3) && ((id == 3 && d.x < -.001) || (id != 3 && d.x > .001)))
                rebound = true;
            assert(std::isfinite(d.length()) && d.length() < 6.251 && c.drive.length() <= 3600.01);
            if (i == 63 && (id == 2 || id == 3))
                assert(d.length() > 1.);
        }
        assert(peak[id] > .1 && rebound && c.displacement.length() < .001);
        if (id == 4)
            assert(drift > 1.);
        std::printf("Tool %d peak %.3f cm; returned to rest\n", id, peak[id]);
    }
    assert(peak[5] > peak[1] * 1.5);
    // A held point must be movable in depth with no mouse-plane motion, on any face.
    for (Vec n : {Vec{1, 0, 0}, Vec{0, 1, 0}, Vec{0, 0, -1}, Vec{.6, -.8, 0}})
    {
        LocalContact depth;
        for (double request : {4.6, -5.75, 0.})
        {
            for (int i = 0; i < 80; ++i)
                depth.step(1. / 120., 3, 1., true, n, lateral, {}, .64, .85, .42, .45, .24, request);
            const double d = depth.displacement.dot(n);
            assert(request > 0. ? d > 1.65 : request < 0. ? d < -1.65 : (d > 0. && d < .48));
            assert((depth.displacement - n * d).length() < .001);
        }
        for (int i = 0; i < 300; ++i)
            depth.step(1. / 120., 3, 1., false, n, lateral, {}, 1., 1., 0., 0., 0., 4.6);
        assert(depth.displacement.length() < .001);
        for (double far : {-1.e8, 1.e8})
        {
            depth.step(1. / 120., 3, 1., true, n, lateral, drag, 1., 1., 0., 0., 0., far);
            assert(depth.displacement.length() < 6.251 && depth.drive.length() <= 3600.01);
        }
    }
    std::puts("PASS: reversible depth control, arbitrary surface normals, depth clamp and release");
    LocalContact light, heavy, off;
    for (int j = 0; j < 90; ++j)
    {
        light.step(1. / 120., 2, .1, true, outward, lateral, {}, .7, 1., .2, .4, .1);
        heavy.step(1. / 120., 2, .1, true, outward, lateral, {}, .7, 1., .85, .4, .75);
        off.step(1. / 120., 2, .1, true, outward, lateral, {}, 0., 1., .5, .4, .5);
    }
    assert(heavy.displacement.length() < light.displacement.length() && off.displacement.length() == 0.);
    for (int i = 0; i < 50000; ++i)
    {
        double a = std::sin(i * .144);
        light.step(1. / 120., 1 + i % 5, (i % 45) / 120., i % 187 < 162, outward, lateral, {a * 14., a * -5., 2.8},
                   1., 1., .5 + .5 * a, 0., 0.);
        assert(light.displacement.length() <= 6.251 && light.velocity.length() < 1300.);
    }
    std::puts("PASS: distinct tap, press, grab, swipe and direct impact; zero load, firmness, bounded motion and "
              "recovery");
}
