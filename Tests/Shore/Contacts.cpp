#include <cstdio>
#include <cassert>
#if __has_include("AFContactFrame.h")
#include "AFContactFrame.h"
using namespace af;
int main()
{
    Collider body{{0, 0, 0}, {0, 0, 16}, 4, 0};
    Point p{0, 3, 6};
    auto depth = body.expell(p, 0.5f);
    assert(depth == 1.5f && p.y == 4.5f);
    Point edge{0, 0, 0};
    body.expell(edge);
    assert(edge.norm() >= 3.999f);
    Collider sphere{{0, 0, 0}, {0, 0, 0}, 2, 1};
    p = {0, -1, 0};
    assert(sphere.expell(p) > 0 && p.y == -2);
    ContactFrame frame;
    assert(!frame.add({{}, {}, -1}));
    assert(!frame.add({{NAN, 0, 0}, {}, 2}));
    for (int i = 0; i < 32; ++i)
        assert(frame.add(body));
    assert(!frame.add(body));
    frame.clear();
    assert(!frame.count);
    assert(frame.add(body));
    assert(frame.add(sphere));
    assert(frame[0].region == 0 && frame[1].region == 1);
    puts("PASS capsule, zero-length probe, finite bounded contact palette");
}
#else
int main()
{
    puts("FAIL missing shared collider palette");
    return 1;
}
#endif
