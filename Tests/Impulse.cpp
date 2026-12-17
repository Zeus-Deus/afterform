// Deterministic impulse probe for held-out profiles. Z is upward in UE, centimetres.
#include "AfterformNeural.h"
#include <iostream>
#include <iomanip>
int main()
{
    using namespace afterform;
    int region;
    Params p;
    std::cout << std::setprecision(11);
    while (std::cin >> region >> p.size >> p.firmness >> p.support >> p.damping)
    {
        p.region = Region(region);
        NeuralModel learned;
        Model spring;
        for (int i = 0; i < 180; ++i)
        {
            Vec f{0, 0, i < 10 ? -120. : 0.};
            std::cout << learned.step(1. / 120., f, p).z << ' ' << spring.step(1. / 120., f, p).z << ' ';
        }
        std::cout << '\n';
    }
}
