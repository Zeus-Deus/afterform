#include <cassert>
#include <cstdio>
#if __has_include("AFSeamTool.h")
#include "AFSeamTool.h"
using namespace af;
int main()
{
    Weave w;
    std::vector<Node> verts;
    std::vector<unsigned> tris;
    std::vector<Pair> seam;
    for (int s = 0; s < 2; ++s)
        for (int j = 0; j < 7; ++j)
            for (int i = 0; i < 5; ++i)
            {
                Node v;
                v.guide = {0, float((s ? 1 : -1) * i * 2), 100.f - j * 2};
                v.normal = {1, 0, 0};
                v.skin = v.guide - v.normal * 2;
                v.pin = (j == 0 && i > 1) ? 1 : 0;
                unsigned k = verts.size();
                verts.push_back(v);
                if (i && j)
                    tris.insert(tris.end(), {k - 6, k - 1, k, k, k - 5, k - 6});
                if (!s && !i)
                    seam.push_back({k, k + 35});
            }
    assert(w.build(verts, tris) && w.sew(seam, Closure::Rip));
    Step s;
    s.gravity = {};
    assert(pullApart(w, 0, {0, 0, 0}, 8, s) < 0 && pullApart(w, 7, {0, 1, 0}, 9, s) < 0);
    assert(pullApart(w, 0, {0, 1, 0}, NAN, s) < 0);
    auto pull = [&](float d)
    {
        s.grab = s.secondary = {};
        const int row = pullApart(w, 0, {0, 1, 0}, d, s);
        w.advance(s);
        return row;
    };
    for (int i = 0; i < 35; i++)
        pull(2);
    assert(w.seam.engaged() == 7);
    for (int i = 0; i < 12; i++)
        pull(9);
    assert(w.seam.engaged() > 0 && w.seam.engaged() < 7);
    auto held = w.seam.engaged();
    w.snap();
    assert(held == w.seam.engaged());
    for (int i = 0; i < 120; i++)
        pull(9);
    assert(w.seam.engaged() == 0 && pull(8) < 0);
    w.reset();
    assert(w.seam.engaged() == 7);
    assert(w.sew(seam, Closure::Slider));
    w.seam.setSlider(.5f);
    w.snap();
    assert(w.seam.engaged() == 3 && pull(9) < 0);
    w.seam.setSlider(0);
    assert(w.seam.engaged() == 7);
    puts("PASS external garment: sub-threshold tug, progressive rupture, persists across LOD, explicit repair, zip "
         "stays reversible");
}
#else
int main()
{
    puts("FAIL no reusable tear tool");
    return 1;
}
#endif
