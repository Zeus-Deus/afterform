#include <cassert>
#include <cstdio>
#include <fstream>
#if __has_include("AFPlacket.h")
#include "AFPlacket.h"
#include "AFPattern.h"
using namespace af;
int main(int argc, char** argv)
{
    const char* asset = argc > 1 ? argv[1] : "Content/Motion/TideCape.afw";
    std::ifstream in(asset, std::ios::binary);
    std::vector<unsigned char> data((std::istreambuf_iterator<char>(in)), {});
    Pattern pattern;
    Weave w;
    assert(pattern.parse(data.data(), data.size()) && pattern.fit(w, Closure::Slider));
    Placket path;
    path.bind(w);
    Step step;
    step.follow = 106.f;
    auto tick = [&](int n)
    {
        for (int i = 0; i < n; ++i)
        {
            path.relax(w, step, 4.5f);
            w.advance(step);
        }
    };
    auto gap = [&]()
    {
        auto pair = w.stitches.back();
        return (w.p[pair.b] - w.p[pair.a]).norm();
    };
    tick(80);
    assert(gap() < .35f);
    const auto mid = path.frame(w, 9);
    assert(mid.normal.finite() && mid.across.finite());
    assert(std::abs(path.fraction(w, mid.at) - .5f) < .015f);
    w.seam.setSlider(path.fraction(w, mid.at));
    tick(150);
    assert(w.seam.engaged() == 9 && gap() < .35f);
    auto end = path.frame(w, 18);
    w.seam.setSlider(path.fraction(w, end.at));
    tick(160);
    const float open = gap();
    printf("gap %.3f\n", open);
    fflush(stdout);
    assert(open > 2.6f && open < 16.f);
    w.seam.setSlider(0);
    tick(160);
    assert(gap() < .35f && w.seam.engaged() == 19);
    // Rotating the rig must rotate the seam frame, not swap which panel opens left.
    auto a = path.frame(w, 8);
    auto turn = [](Point p) { return Point{p.z, p.y, -p.x}; };
    for (auto& q : w.anchor)
    {
        q.normal = turn(q.normal);
        q.guide = turn(q.guide);
        q.skin = turn(q.skin);
    }
    w.snap();
    auto b = path.frame(w, 8);
    assert(turn(a.across).dot(b.across) > .99f);
    assert(w.sew({}, Closure::Knot));
    path.bind(w);
    tick(5);
    assert(w.seam.engaged() == 0);
    puts("PASS real exported cape: reversible slider, curved seam mapping, placket recovery and rig-relative bias");
}
#else
int main()
{
    puts("FAIL consumer lacks a rig-relative opening response for third-party patterns");
    return 1;
}
#endif
