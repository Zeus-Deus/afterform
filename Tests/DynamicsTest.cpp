#include "AfterformModel.h"
#include <cassert>
#include <iostream>
#include <random>
#include <algorithm>
using namespace afterform;
static double kick(double size, double firmness, double support, int hz, double* settle = nullptr)
{
    Model s;
    Params p;
    p.size = size;
    p.firmness = firmness;
    p.support = support;
    double mx = 0, rebound = 0;
    for (int k = 0; k < hz * 3; ++k)
    {
        const auto r = s.step(1. / hz, {0, 0, k < hz / 10 ? -1050. : 0}, p);
        if (k == 0)
            assert(r.z < 0);
        if (k > hz / 10)
            rebound = std::max(rebound, r.z);
        mx = std::max(mx, std::abs(r.z));
        if (settle && k == hz / 2)
            *settle = std::abs(r.z);
        if (k == 3 * hz - 1)
            assert(std::abs(r.z) < .002);
    }
    assert(rebound > 0.00001);
    return mx;
}
int main()
{
    Model rest;
    Params p;
    for (int i = 0; i < 500; ++i)
        assert(rest.step(1. / 120., {}, p).length() == 0);
    const double small = kick(.18, .50, .31, 120), big = kick(.9, .50, .31, 120), firm = kick(.9, .91, .31, 120),
                 tight = kick(.9, .5, .95, 120);
    assert(big > small && big > firm && big > tight);
    for (int hz : {30, 60, 90, 120, 240})
    {
        auto y = kick(.9, .5, .31, hz);
        std::cout << hz << "Hz max (cm): " << y << "\n";
        assert(std::abs(y - big) < .075 * big);
    }
    std::mt19937 rng(892);
    std::uniform_real_distribution<double> rnd(0, 1);
    double maxExcursion = 0;
    for (int j = 0; j < 100; ++j)
    {
        Model m;
        p.size = rnd(rng);
        p.firmness = rnd(rng);
        p.support = rnd(rng);
        p.damping = rnd(rng);
        p.region = Region(j % 5);
        for (int k = 0; k < 2000; ++k)
        {
            Vec a = {(rnd(rng) - .5) * 7200, (rnd(rng) - .5) * 7200, (rnd(rng) - .5) * 7200};
            Vec result = m.step(.004 + rnd(rng) * .046, a, p);
            assert(std::isfinite(result.length()) && result.length() <= 3.81);
            maxExcursion = std::max(maxExcursion, result.length());
        }
        assert(m.step(.75, {0, 0, 50}, p).length() == 0);
    }
    std::cout << "small, large, firm, supported, max (cm): " << small << ' ' << big << ' ' << firm << ' ' << tight
              << ' ' << maxExcursion
              << "\nPASS: equilibrium, impulse, rebound, damping, response, frame invariance and 200000 irregular "
                 "steps\n";
}
