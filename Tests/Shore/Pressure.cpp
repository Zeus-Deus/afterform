#include <cassert>
#include <cstdio>
#if __has_include("AFPressure.h")
#include "AFPressure.h"
using namespace af;
int main()
{
    Hand h;
    h.fan({2, 3, 7}, {0, 0, 1}, {1, 0, 0}, .68f);
    assert(h.tips.count == 5);
    const auto first = h.tips[0].a;
    auto force = h.sample(first, {0, 0, 1}, 1.6f);
    assert(force.z < -.9f && force.z >= -1.6f);
    assert(h.sample({30, 35, 3}, {0, 0, 1}, 1.f).norm() == 0);
    // The compensation ring should preserve local volume on a planar patch.
    double loss = 0, total = 0;
    for (int y = -100; y <= 100; y++)
        for (int x = -100; x <= 100; x++)
        {
            float v = pressureKernel((x * x + y * y) * .01f, 4);
            loss += v;
            total += std::abs(v);
        }
    printf("PASS total residual %.5f, finger compression %.2f\n", std::abs(loss) / total, -force.z);
    assert(std::abs(loss) / total < .005);
    Hand close;
    close.fan({0, 0, 6}, {0, 0, 1}, {1, 0, 0}, 0);
    assert((close.tips[1].a - close.tips[4].a).norm() < (h.tips[1].a - h.tips[4].a).norm());
}
#else
int main()
{
    puts("FAIL no fingertip manifold");
    return 1;
}
#endif
