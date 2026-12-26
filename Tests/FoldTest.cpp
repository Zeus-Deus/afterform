#include "AfterformFold.h"
#include "AfterformNeural.h"
#include <cassert>
#include <iostream>
using namespace afterform;
static Vec leg(double a)
{
    return {0, std::sin(a), -std::cos(a)};
}
// Lift one leg to 90 degrees in 0.35 s, hold, and lower it. The pelvis never moves.
static double lift(double size, double share, int hz, double* late = nullptr)
{
    NeuralModel tissue;
    Sway sway;
    Params p;
    p.region = Region::Hip;
    p.size = size;
    p.firmness = .3;
    const double dt = 1. / hz;
    auto at = [&](double t)
    {
        const double a = 1.57 * (Fold::ease(t / .35) - Fold::ease((t - 1.5) / .35));
        const Vec c{0, -9, -4}; // tissue centre from the hip joint
        const Vec onThigh{c.x, c.y * std::cos(a) - c.z * std::sin(a), c.y * std::sin(a) + c.z * std::cos(a)};
        return carry(c, onThigh, share);
    };
    double most = 0;
    for (int i = 1; i < hz * 4; ++i)
    {
        const Vec acc = (at((i + 1) * dt) - at(i * dt) * 2. + at((i - 1) * dt)) * (1. / (dt * dt));
        const double d = (tissue.step(dt, acc * -1., p) + sway.step(dt, acc * -1., p)).length();
        most = std::max(most, d);
        if (late && i * dt > .45 && i * dt < 1.4)
            *late = std::max(*late, d);
    }
    return most;
}
int main()
{
    assert(lift(.9, 0, 120) == 0.); // the old behaviour: a leg alone moved nothing
    // Heavy tissue drops further than it lifts, and nothing changes without the heavy setting.
    assert(hang({1, 1, 2}, 0).z == 2. && hang({0, 0, -2}, .8).z == -2.);
    assert(hang({0, 0, 2}, .8).z < 1.4 && hang({0, 0, 2}, .8).z > hang({0, 0, 1}, .8).z && hang({0, 0, .05}, .8).z > .049);
    double after = 0;
    const double slim = lift(.2, .35, 120), curvy = lift(.95, .35, 120, &after);
    std::cout << "leg lift moves tissue, cm: slim " << slim << ", curvy " << curvy << ", curvy after the leg stops "
              << after << std::endl;
    assert(slim > .02 && slim < .3 && curvy > .8 && curvy < 3.5 && after > .25 * curvy);
    for (int hz : {30, 60, 240})
    {
        const double y = lift(.95, .35, hz);
        std::cout << hz << " Hz " << y << std::endl;
        assert(std::abs(y - curvy) < .15 * curvy);
    }
    Params p;
    p.region = Region::Hip;
    for (int hz : {30, 60, 120})
    {
        Fold f;
        double over = 0;
        f.step(1. / hz, leg(0), p);
        assert(f.crease == 0. && f.stretch == 0.);
        for (int i = 0; i < 2 * hz; ++i)
            f.step(1. / hz, leg(-.42), p);
        assert(std::abs(f.crease - 1.) < 1.e-3);
        for (int i = 0; i < 2 * hz; ++i)
        {
            f.step(1. / hz, leg(1.75), p);
            over = std::max(over, f.stretch - 1.);
        }
        assert(std::abs(f.crease + .3) < 1.e-3 && std::abs(f.stretch - 1.) < 1.e-3 && over > 0. && over < .3);
        f.step(.5, leg(0), p);
        assert(!f.started);
    }
    std::cout << "PASS: leg-driven tissue, crease, stretch, size and frame rate\n";
}
