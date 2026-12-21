#include <cassert>
#include <cstdio>
#if __has_include("../../Source/Afterform/RoomBudget.h")
#include "../../Source/Afterform/RoomBudget.h"
using namespace afterform::room;
int main()
{
    // The full room adds about 1.3 GiB over direct coast; the fitted rig with
    // probe lighting added under 0.5 GiB at 1440x810. Keep separate headroom.
    assert(choose({}, false) == Entry::Full); // backend did not report its budget
    assert(choose({}, true) == Entry::Light);
    assert(choose({8192, 1400}, false) == Entry::Full);
    assert(choose({8192, 1400}, true) == Entry::Light);
    assert(choose({2840, 1422}, false) == Entry::Light);
    assert(choose({2048, 1422}, false) == Entry::Wait);
    assert(choose({2048, 2150}, true) == Entry::Wait); // no unsigned wrap
    assert(choose({512, 512}, false) == Entry::Wait);
    assert(choose({4096, 1000, 1024}, false) == Entry::Light);
    assert(choose({0, 0, 128}, false) == Entry::Wait);         // opt-in ceiling even without RHI stats
    assert(choose({2840, 1422, 4096}, false) == Entry::Light); // cannot raise reported room
    assert(choose({4096, 1024}, false) == Entry::Full);        // retry, pressure gone
    assert(choose({4096, 1024}, false, 3840, 2160) != Entry::Full);
    assert(choose({8192, 1024}, false, 3840, 2160) == Entry::Full);
    assert(choose({8192, 1024}, false, 2160, 3840) == Entry::Full);
    std::puts("PASS: room admission checks reported local headroom, viewport area, opt-in ceiling and retry");
}
#else
int main()
{
    std::puts("FAIL: first Shoal return has no GPU headroom check");
    return 1;
}
#endif
