#include <cassert>
#include <cstdio>
#if __has_include("AFClosures.h")
#include "AFClosures.h"
using namespace af;
int main()
{
    Seam fastener;
    fastener.configure(Closure::Slider, 12);
    assert(fastener.closed(4));
    fastener.setSlider(.5f);
    assert(fastener.engaged() == 6);
    assert(!fastener.closed(0) && fastener.closed(11));
    fastener.setSlider(1.f);
    assert(fastener.engaged() == 0);
    fastener.setSlider(0);
    assert(fastener.engaged() == 12);
    fastener.configure(Closure::Knot, 13);
    fastener.pullCord(1);
    assert(fastener.engaged() == 13);
    fastener.pullCord(23);
    assert(!fastener.engaged());
    fastener.pullCord(0);
    assert(!fastener.engaged());
    fastener.reset();
    assert(fastener.engaged() == 13);
    fastener.configure(Closure::Rip, 14);
    fastener.strength = 4.5f;
    for (int i = 0; i < 60; ++i)
        fastener.strain(4, 4.f, 1.f / 120);
    assert(fastener.engaged() == 14);
    fastener.strain(4, 8.f, 1.f / 120);
    assert(fastener.engaged() == 14);
    for (int i = 0; i < 60; ++i)
        fastener.strain(4, 8.f, 1.f / 120);
    assert(fastener.engaged() == 13 && !fastener.closed(4) && fastener.closed(5));
    fastener.setSlider(0);
    assert(fastener.engaged() == 13);
    fastener.reset();
    assert(fastener.engaged() == 14);
    fastener.configure(Closure::Rip, 0);
    assert(!fastener.closed(4));
    fastener.strain(4, 35, 1.f / 120);
    Cord cord;
    ContactFrame c;
    Point root{0, 0, 120};
    cord.seed(root, 1);
    Point tip = cord.end();
    for (int i = 0; i < 120; ++i)
        cord.advance(1.f / 120, root, c, nullptr);
    assert(cord.end().z < tip.z - 3 && (cord.end() - root).norm() < 24);
    printf("PASS reversible slider, latching knot, fatigue threshold, single stitch rupture; free cord drops %.2f "
           "cm\n",
           tip.z - cord.end().z);
}
#else
int main()
{
    puts("FAIL no toggleable seam constraints or pull cord");
    return 1;
}
#endif
