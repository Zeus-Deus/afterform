#include <cassert>
#include <cstdio>
#if __has_include("AFPads.h")
#include "AFPads.h"
using namespace af;
int main()
{
    Weave w;
    std::vector<Node> v;
    std::vector<unsigned> idx;
    for (int i = 0; i < 18; i++)
        for (int j = 0; j < 20; j++)
        {
            Node q;
            q.guide = {12, float(j - 10), float(9 - i)};
            q.skin = q.guide - Point{1.4f, 0, 0};
            q.region = 2;
            q.normal = {1, 0, 0};
            q.pin = i == 0 ? 1 : 0;
            unsigned id = v.size();
            v.push_back(q);
            if (i && j)
                idx.insert(idx.end(), {id - 21, id - 1, id, id, id - 20, id - 21});
        }
    assert(w.build(v, idx));
    Step s;
    s.gravity = {};
    ContactFrame pads;
    pads.add({{22, 0, 0}, {22, 0, 0}, 1.6f});
    PadField field;
    field.paint(w, pads, {1, 0, 0}, 3.65f);
    w.advance(s);
    assert(field.maximum == 0 && w.reaction[2].sq() == 0);
    pads.clear();
    pads.add({{10, 0, 0}, {10, 0, 0}, 1.6f});
    pads.add({{10, 6, 0}, {10, 6, 0}, 1.6f});
    for (int i = 0; i < 11; ++i)
    {
        field.paint(w, pads, {1, 0, 0}, 3.65f);
        w.advance(s);
    }
    assert(field.maximum > 2.9 && w.reaction[2].x < -.001f);
    assert(w.p[190].x < 11.1f && w.p[196].x < 11.1f);
    float pressed = w.p[190].x;
    pads.clear();
    field.paint(w, pads, {1, 0, 0}, 3.65f);
    for (int i = 0; i < 212; ++i)
        w.advance(s);
    printf("PASS release %.3f -> %.3f cm; independent tip constraints and skin reaction\n", pressed, w.p[190].x);
    assert(w.p[190].x > 11.8f);
}
#else
int main()
{
    puts("FAIL no persistent manifold-to-fabric constraints");
    return 1;
}
#endif
