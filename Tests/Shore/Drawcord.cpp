#include <cassert>
#include <cstdio>
#include <fstream>
#if __has_include("AFDrawcord.h")
#include "AFDrawcord.h"
#include "AFPattern.h"
using namespace af;
int main(int argc, char** argv)
{
    const char* asset = argc > 1 ? argv[1] : "Content/Motion/TideCape.afw";
    std::ifstream in(asset, std::ios::binary);
    std::vector<unsigned char> data((std::istreambuf_iterator<char>(in)), {});
    Pattern pattern;
    Weave w;
    assert(pattern.parse(data.data(), data.size()) && pattern.fit(w, Closure::Knot));
    Step s;
    Placket path;
    path.bind(w);
    Drawcord tie;
    assert(tie.reset(w, path, 3));
    // Pinned eyelets have a new pose before Weave::advance updates its positions.
    {
        auto pinned = w;
        auto grip = tie;
        const auto vertex = pinned.stitches[grip.row].a;
        pinned.anchor[vertex].pin = 1.f;
        pinned.seam.releaseCm = 1.f;
        Point target = grip.tails[0].end();
        const bool held = grip.hold(pinned, path, 0, target);
        assert(held);
        Point move{1.5f, 0, 0};
        for (auto& node : pinned.anchor)
        {
            node.guide += move;
            node.skin += move;
        }
        grip.hold(pinned, path, 0, target + move);
        grip.load(pinned, path, s);
        assert(grip.travel < .0001f && grip.tension < .0001f && pinned.seam.engaged() == 19);
        grip.hold(pinned, path, 0, target + move * 2.f);
        grip.load(pinned, path, s);
        assert(grip.travel > 1.f && pinned.seam.engaged() == 0);
    }
    auto tick = [&](int n)
    {
        for (int i = 0; i < n; ++i)
        {
            tie.load(w, path, s);
            path.relax(w, s, 5.f);
            w.advance(s);
            tie.advance(w, path, s);
        }
    };
    tick(120);
    assert(!tie.hold(w, path, 2, {}) && !tie.hold(w, path, 1, {NAN, 0, 0}));
    const auto a = tie.tails[0].end();
    const auto b = tie.tails[1].end();
    assert(tie.hold(w, path, 0, a));
    assert(tie.hold(w, path, 0, a + Point{4, 1, 1}));
    tick(8);
    assert(w.seam.engaged() == 19);
    // Move the entire wearable and the hand together. This cannot count as a tug.
    const Point offset = {-24, 7, 5};
    for (auto& v : w.anchor)
    {
        v.guide += offset;
        v.skin += offset;
    }
    for (auto& p : w.p)
        p += offset;
    for (auto& p : w.previousGuide)
        p += offset;
    assert(tie.hold(w, path, 0, a + offset));
    tick(1);
    assert(w.seam.engaged() == 19);
    Point reach = offset + a + Point{32, 5, 12};
    assert(tie.hold(w, path, 0, reach));
    tick(48);
    assert(!w.seam.engaged() && tie.tension > 0 && tie.held == 0);
    assert((tie.tails[0].end() - tie.tails[1].end()).norm() > 12);
    const auto pull = tie.tails[0].end();
    tie.release();
    tick(100);
    assert(tie.tension == 0 && (tie.tails[0].end() - pull).norm() > 6 && !w.seam.engaged());
    assert(tie.hold(w, path, 1, tie.tails[1].end()));
    assert(tie.hold(w, path, 1, b + offset - Point{20, -2, 3}));
    tick(24);
    assert(tie.held == 1 && tie.tails[1].end().finite());
    tie.release();
    for (auto level : {Tier::Lite, Tier::Balanced, Tier::Hero})
    {
        s.quality = profile(level);
        s.dt = s.quality.stride / 120.f;
        tick(90);
        for (const auto& cord : tie.tails)
            for (int i = 1; i < Cord::Count; ++i)
            {
                assert(cord.p[i].finite() && (cord.p[i] - cord.p.front()).norm() < 21.2f);
                assert((cord.p[i] - cord.p[i - 1]).norm() <= 1.93f);
            }
    }
    w.reset();
    assert(tie.reset(w, path, 3));
    assert(w.seam.engaged() == 19 && tie.held == -1);
    assert(w.sew({}, Closure::Knot));
    assert(!tie.reset(w, path, 0));
    assert(!tie.hold(w, path, 0, a));
    puts("PASS exported cape: two independently held ends, tug in moving frame, fabric tension, irreversible "
         "release, three tiers and reset");
}
#else
int main()
{
    puts("FAIL no reusable interactive paired drawcord");
    return 1;
}
#endif
