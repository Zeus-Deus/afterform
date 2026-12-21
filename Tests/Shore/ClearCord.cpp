#include "AFPattern.h"
#include "AFDrawcord.h"
#include <cassert>
#include <cstdio>
#include <fstream>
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
    assert(tie.reset(w, path, 4));
    s.follow = 106;
    s.drag = 9.55f;
    constexpr int steps = 690, warmup = 60;
    unsigned checked = 0, pierced = 0, examined = 0, piercedFrames = 0;
    for (int i = 0; i < steps; ++i)
    {
        float t = std::max(0.f, i * s.dt - 1.6f);
        float extension = 20.f * ease((t - .58f) / 1.31f) * ease((2.38f - t) / .52f);
        w.seam.pullCord(extension);
        path.relax(w, s, 6.35f);
        w.advance(s);
        Point targets[2];
        auto f = path.frame(w, tie.row);
        for (int side = 0; side < 2; ++side)
            targets[side] = tie.eyelet(w, f, side) + f.normal * 2.1f + f.across * ((side ? 1.f : -1.f) * extension)
                            + f.along * std::max(0.f, 13.f - extension * .76f);
        tie.advance(w, path, s, extension > .15f ? targets : nullptr);
        if (i < warmup)
            continue;
        ++examined;
        bool through = false;
        for (const auto& cord : tie.tails)
            for (int j = 1; j < Cord::Count; ++j)
            {
                Point a = cord.p[j - 1], v = cord.p[j] - a;
                const auto hit = w.pick(a, v);
                ++checked;
                if (hit.vertex >= 0 && hit.distance < 1.f)
                {
                    ++pierced;
                    through = true;
                }
            }
        if (through)
            ++piercedFrames;
    }
    assert(examined == steps - warmup && checked == examined * 2 * (Cord::Count - 1));
    std::printf("%u frames checked; %u segments tested; %u piercings in %u frames\n", examined, checked, pierced,
                piercedFrames);
    return piercedFrames != 0;
}
