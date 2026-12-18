#include <cassert>
#include <cstdio>
#if __has_include("AFBudget.h")
#include "AFBudget.h"
using namespace af;
int main()
{
    // Quality may only decrease away from the viewer. No simulation for dormant actors.
    assert(distanceTier(Tier::Hero, 110) == Tier::Hero);
    assert(distanceTier(Tier::Hero, 950) == Tier::Balanced);
    assert(distanceTier(Tier::Hero, 2400) == Tier::Lite);
    assert(distanceTier(Tier::Hero, 5400) == Tier::Dormant);
    assert(distanceTier(Tier::Lite, 12) == Tier::Lite);
    auto hi = profile(Tier::Hero), mid = profile(Tier::Balanced), low = profile(Tier::Lite),
         none = profile(Tier::Dormant);
    assert(hi.iterations > mid.iterations && mid.iterations > low.iterations && low.iterations > 0
           && !none.iterations);
    assert(!hi.due(0, 0) && hi.due(0, 1) && hi.due(1, 1) && !low.due(1, 1) && low.due(4, 1) && !none.due(0, 1));
    Request r[] = {
        {3000, 1, Tier::Hero, 7}, {210, 10, Tier::Hero, 7}, {240, 3, Tier::Hero, 1}, {20, 9, Tier::Hero, 0}};
    auto used = distribute(r, 4, estimate(Tier::Hero, 7));
    assert(used <= estimate(Tier::Hero, 7));
    assert(r[1].assigned == Tier::Hero && r[0].assigned == Tier::Dormant && r[3].assigned == Tier::Dormant);
    assert(!distribute(r, 4, 0));
    for (auto& x : r)
        assert(x.assigned == Tier::Dormant);
    assert(estimate(Tier::Hero, 1) < estimate(Tier::Hero, 7));
    puts("PASS tier caps, no-work ticks, cost by active feature, priority and zero budget");
}
#else
int main()
{
    puts("FAIL no per-character or global budget policy");
    return 1;
}
#endif
