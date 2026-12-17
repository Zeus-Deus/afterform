#include "AfterformPoseFit.h"
#include <iostream>
int main()
{
    int who = 0;
    double running = 0;
    while (std::cin >> who >> running)
    {
        float shape[6]{};
        for (auto& k : shape)
            if (!(std::cin >> k))
                return 2;
        const auto p = afterform::armFit(who, shape, running);
        std::cout << p.width << ' ' << p.steer << '\n';
    }
}
