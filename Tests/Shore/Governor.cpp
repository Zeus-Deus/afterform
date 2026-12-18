#include <cassert>
#include <cstdio>
#if __has_include("AFGovernor.h")
#include "AFGovernor.h"
using namespace af;
int main()
{
    Governor g;
    Request actors[] = {{110, 30, Tier::Hero, All},
                        {300, 3, Tier::Hero, All},
                        {600, 0, Tier::Hero, All},
                        {1999, 0, Tier::Hero, All}};
    int initial = g.plan(actors, 4, 2.f, -1.f);
    assert(initial > 0);
    int next = g.plan(actors, 4, 2.f, 8.f);
    assert(next < initial && actors[0].assigned > actors[2].assigned);
    for (int i = 0; i < 90; ++i)
        next = g.plan(actors, 4, 2.f, .31f);
    assert(next >= initial && actors[0].assigned == Tier::Hero && actors[3].assigned <= Tier::Lite);
    int last = next;
    for (int i = 0; i < 10; ++i)
        assert(g.plan(actors, 4, 2.f, (i % 2) ? 2.001f : 1.999f) == unsigned(last));
    assert(!g.plan(actors, 4, 0, 1.9f));
    for (const auto& a : actors)
        assert(a.assigned == Tier::Dormant);
    assert(g.plan(actors, 4, 2.f, NAN) > 0);
    assert(g.plan(actors, 4, NAN, 4) == 0);
    printf("PASS overload back-off, prioritized recovery, stable band and disabled actors (%d to %d units)\n",
           initial, last);
}
#else
int main()
{
    puts("FAIL no feedback from measured CPU time");
    return 1;
}
#endif
