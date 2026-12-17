// Recover from a real held sample, not the first signed zero crossing. All distances in cm.
#include "ReturnWindow.h"
#include <cassert>
#include <cstdio>

int main()
{
    FReturnWindow S;
    auto Steps = [&](int n, float distance, bool down = false)
    {
        for (int i = 0; i < n; ++i)
            S.Sample(down, distance);
    };
    assert(S.Milliseconds() < 0);
    Steps(18, 0.f);
    assert(S.Milliseconds() < 0); // no preceding hold
    S = {};
    Steps(2815, 1.27f, true);
    Steps(5, .82f);
    Steps(14, .04f); // transient crossing at 42 ms
    Steps(1, .10f);  // exactly one mm still counts as an excursion
    Steps(2, .14f);
    Steps(11, .073f);
    assert(S.Milliseconds() < 0);
    Steps(1, .036f);
    assert(S.Milliseconds() == 183); // 22 ticks, not the first five or the end
    Steps(42, .003f);
    assert(S.Milliseconds() == 183);
    S = {};
    Steps(9, .51f, true);
    Steps(15, .41f);
    Steps(12, .02f);
    assert(S.Milliseconds() == 125);
    S = {};
    Steps(4, .44f, true);
    Steps(12, .099f);
    assert(S.Milliseconds() == 0);
    S = {};
    Steps(5, 1.f, true);
    Steps(2, 1.f);
    Steps(1, 1.f, true); // invalid discontinuity
    Steps(24, .01f);
    assert(S.Milliseconds() < 0);
    std::puts(
        "PASS: held window, last excursion, 1 mm equality, truncated and interrupted events, exact tick rounding");
}
