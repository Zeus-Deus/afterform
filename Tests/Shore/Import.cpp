#include <cassert>
#include <cstdio>
#include <cstring>
#include <fstream>
#if __has_include("AFPattern.h")
#include "AFPattern.h"
using namespace af;
int main()
{
    for (auto who : {"Mira", "Theo"})
    {
        std::ifstream in(std::string("Content/Motion/") + who + ".afw", std::ios::binary);
        std::vector<unsigned char> bytes((std::istreambuf_iterator<char>(in)), {});
        assert(!bytes.empty());
        Pattern pattern;
        assert(pattern.parse(bytes.data(), bytes.size()));
        Weave w;
        assert(pattern.fit(w, Closure::Knot));
        assert(w.seam.engaged() >= 22 && pattern.bones[3] == "chest");
        assert(!pattern.parse(bytes.data(), bytes.size() - 1));
        auto old = bytes;
        bytes[4] = 255;
        bytes[6] = 255;
        assert(!pattern.parse(bytes.data(), bytes.size()));
        bytes = old;
        std::memset(bytes.data() + 20 + 20 * 32, 255, 4);
        assert(!pattern.parse(bytes.data(), bytes.size()));
        bytes = old;
        std::memset(bytes.data() + 20 + 20 * 32 + 48, 254, 1);
        assert(!pattern.parse(bytes.data(), bytes.size()));
        bytes = old;
        std::memset(bytes.data() + bytes.size() - 4, 254, 4);
        assert(!pattern.parse(bytes.data(), bytes.size()));
        // Parsing failed assets must not mutate a valid running instance.
        assert(pattern.bones[3] == "chest" && pattern.fit(w, Closure::Slider));
        Step s;
        s.dt = 1.f / 120;
        for (int i = 0; i < 120; ++i)
            w.advance(s);
        float change = 0;
        for (size_t i = 0; i < w.p.size(); ++i)
        {
            assert(w.p[i].finite());
            change = std::max(change, (w.p[i] - w.anchor[i].guide).norm());
        }
        printf("PASS %s, %zu particles, %zu links; gravity travel %.2f cm\n", who, w.p.size(), w.links.size(),
               change);
        assert(change < 20 && change > .4f);
    }
}
#else
int main()
{
    puts("FAIL missing UE/standalone import contract");
    return 1;
}
#endif
