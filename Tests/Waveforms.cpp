#include "AfterformNeural.h"
#include <iostream>
#include <vector>
using namespace afterform;
int main()
{
    int n, m;
    if (!(std::cin >> n >> m) || n < 1 || m < 1 || m > 10240 || n > 65536)
        return 2;
    std::vector<Vec> drive(m);
    for (auto& x : drive)
        std::cin >> x.x >> x.y >> x.z;
    for (int k = 0; k < n; ++k)
    {
        int region;
        Params p;
        if (!(std::cin >> region >> p.size >> p.firmness >> p.support >> p.damping))
            return 3;
        p.region = Region(region);
        NeuralModel s;
        for (Vec a : drive)
        {
            Vec v = s.step(1. / 120., a, p);
            const double out[] = {v.x, v.y, v.z};
            std::cout.write(reinterpret_cast<const char*>(out), sizeof(out));
        }
    }
}
