#include "AfterformLoad.h"
#include <cassert>
#include <algorithm>
#include <cmath>
#include <cstdio>
int main()
{
    using namespace afterform;
    for (int fps : {24, 30, 60, 90, 120, 165, 240})
    {
        RegionLoad load;
        load.impulse({20, 8, -35});
        load.pressure({0, 0, 180});
        Vec velocity;
        double dt = 1. / fps;
        for (int i = 0; i < fps; i++)
            velocity = velocity + load.consume(dt) * dt;
        assert((velocity - Vec{20, 8, 145}).length() < .001);
        assert((load.consume(dt) - Vec{0, 0, 180}).length() < .0001);
        load.clear();
        assert(load.consume(dt).length() == 0);
        load.impulse({0, 1e10, 0});
        assert(load.consume(.01).length() <= 3600.01);
        load.pressure({NAN, 0, 1});
        assert(std::isfinite(load.consume(dt).length()));
    }
    std::puts(
        "PASS: Blueprint drive pulse area invariant 24-240 Hz, sustained pressure, finite limits and release");
}
