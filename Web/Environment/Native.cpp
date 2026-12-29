#include "Module.cpp"
#include <cstdio>

int main()
{
    const auto init = [](unsigned mode, unsigned wakes, float depth)
    { return setup(mode, wakes, 1000, 9.80665f, .000001f, depth, 81, 4.8f, .32f, 1.65f, 3.4f, .08f); };
    if (!init(Ocean, 2, 3)) return 1;
    const float lift = probe(0, 0, 0, 0, 0, .1f, .47f)[17];
    io[9] = 1;
    io[10] = .12f;
    if (!flow(5, 1.f / 60, 0, 1, .96f)) return 1;
    const float crest = probe(0, 0, 0, owner.time(), 1, 0, 0)[2];
    clear();
    io[3] = .1f;
    if (!init(Ocean, 0, 10)) return 1;
    io[0] = 1;
    if (!swell(.08f, 3, 0)) return 1;
    const float shifted = probe(0, 0, 0, .22, 0, 0, 0)[2];
    float river[] = {0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 2, 6, 0, 0, 1, 1, 2};
    std::copy_n(river, 17, io);
    if (!init(River, 1, 10)) return 1;
    const float speed = probe(3, 0, 0, 0, 0, 0, 0)[10];
    if (!terrain(8, 4, .25, 9.80665, 16, 0, 1000)) return 1;
    for (int j = 0; j < 4; ++j)
        for (int i = 0; i < 8; ++i)
            if (!setCell(i, j, -1, i < 4 ? .1 : 0, 0, 0, i == 7)) return 1;
    if (!(lift > 20 && crest > 0 && speed > 1 && shifted < .07 && volume() > 1)) return 1;
    std::printf(R"({"lift":%.9g,"crest":%.9g,"speed":%.9g,"shifted":%.9g,"volume":%.9g})" "\n", lift,
                crest, speed, shifted, volume());
}
