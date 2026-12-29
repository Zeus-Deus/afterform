// An engine integrating movement and touch in one translation unit needs both hand types.
#ifdef AF_REVERSE_INCLUDES
#include "AFPressure.h"
#include "AFHand.h"
#else
#include "AFHand.h"
#include "AFPressure.h"
#endif
#include <cstdio>
#include <type_traits>

int main()
{
    static_assert(!std::is_same_v<af::RiggedHand, af::PressureHand>);
    af::RiggedHand fingers{};
    af::PressureHand tool;
    tool.fan({}, {0, 0, 1}, {1, 0, 0}, .5f);
    if (fingers.bind({}, 1) || tool.tips.count != 5)
        return 1;
    std::puts("PASS motion and pressure hands in one game module");
}
