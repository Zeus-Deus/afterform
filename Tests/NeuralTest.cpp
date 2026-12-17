#include "AfterformNeural.h"
#include <cassert>
#include <fstream>
#include <iostream>
#include <random>
#include <iomanip>
using namespace afterform;
int main(int argc, char** argv)
{
    const char* file = argc > 1 ? argv[1] : "Saved/Lab/Cache/inference_check.txt";
    std::ifstream input(file);
    assert(input.good());
    double x[8];
    int count = 0;
    double worst = 0;
    while (input >> x[0])
    {
        int region = -1;
        for (int j = 1; j < 8; ++j)
        {
            input >> x[j];
            if (j > 2 && x[j] > .5)
                region = j - 3;
        }
        assert(region >= 0);
        Params p;
        p.size = x[0];
        p.firmness = x[1];
        p.support = x[2];
        p.region = Region(region);
        auto fit = Coefficients::predict(p);
        for (int i = 0; i < 18; ++i)
        {
            double value;
            input >> value;
            assert(input.good());
            double answer = i < 9 ? fit.omega[i] : fit.compliance[i - 9];
            double rel = std::abs(value - answer)
                         / (i < 9 ? std::max(std::abs(value), 1.e-3) : std::max(std::abs(value), 1.e-5));
            worst = std::max(worst, rel);
        }
        count++;
    }
    std::cout << "PyTorch to native: " << count << " rows. Max normalized coefficient error: " << worst << "\n";
    assert(count >= 40 && worst < .00012);
    for (int k = 0; k < 5; ++k)
    {
        Params p;
        p.region = Region(k);
        p.damping = .25;
        NeuralModel s;
        auto co = Coefficients::predict(p);
        Vec v{};
        for (int i = 0; i < 480; ++i)
            v = s.step(1. / 120, {0, 0, -10}, p);
        double expected = -10 * (co.compliance[6] + co.compliance[7] + co.compliance[8]);
        assert(std::abs(v.z - expected) < 1.e-5);
        assert(v.x == 0. && v.y == 0.);
        for (int i = 0; i < 580; ++i)
            v = s.step(1. / 120, {}, p);
        assert(v.length() < .0001);
        double ans[2] = {};
        for (int j = 0; j < 2; ++j)
        {
            s.reset();
            int hz = j ? 120 : 30;
            for (int i = 0; i < hz / 2; ++i)
                v = s.step(1. / hz, {i < hz / 10 ? 134. : 0., 0., 0.}, p);
            ans[j] = v.x;
        }
        assert(std::abs(ans[0] - ans[1]) < 1.e-7);
        std::mt19937 gen(345);
        std::uniform_real_distribution<double> r(0, 1);
        for (int i = 0; i < 5000; ++i)
        {
            p.firmness = r(gen);
            p.size = r(gen);
            p.support = r(gen);
            p.damping = r(gen);
            v = s.step(.002 + .05 * r(gen), {r(gen) * 5000 - 2500, r(gen) * 5000 - 2500, r(gen) * 5000 - 2500}, p);
            assert(std::isfinite(v.length()) && v.length() <= 3.81);
        }
        std::cout << "Region " << k << " native displacement at 10 cm/s^2: " << expected << "cm\n";
    }
    std::cout
        << "PASS: parity, exact fixed-step equivalence, steady-state, recovery and 25,000 varying material steps\n";
}
