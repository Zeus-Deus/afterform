// Two independent channels. One section is held, the other is carried by the current.
// Header-only, no engine runtime. The optional diagnostic stream is native-endian, not an asset format.
#include "AFWakePatch.h"
#include <cstdio>
#include <cstring>

using namespace af::hydro;
using af::Point;

struct Channel
{
    float speed = 0;
    Sample operator()(Point p, double) const
    {
        return Sample::column({p.x, p.y, 0}, {0, 0, 1}, {speed, 0, 0}, -p.z, 25);
    }
};

int main(int argc, char** argv)
{
    const bool fields = argc == 2 && !std::strcmp(argv[1], "--fields");
    WakePatch pools[2];
    for (auto& patch : pools)
        if (!patch.configure({}, {}, {161, 640, 25}))
            return 1;
    Channel channel;
    Point freeBody{-192, 0, 0};
    constexpr float dt = 1.f / 60;
    for (int tick = 0; tick < 480; ++tick)
    {
        const float time = (tick + 1) * dt;
        channel.speed = tick >= 30 && tick < 270 ? 96.f : 0.f;
        const Point current{channel.speed, 0, 0};
        const auto old = freeBody;
        freeBody += current * dt;
        pools[0].disturb(contact(channel, {}, {}, 18, 18, time, dt), dt);
        pools[1].disturb(contact(channel, old, freeBody, 18, 18, time, dt), dt);
        for (auto& patch : pools)
        {
            if (tick == 300)
                patch.impact({}, 1.f);
            if (!patch.advance(dt, current))
                return 2;
        }
        if (tick % 2 == 0)
            continue;
        const float row[] = {time,
                             channel.speed,
                             freeBody.x,
                             pools[0].peakCm(),
                             pools[1].peakCm(),
                             pools[0].peakFoam(),
                             pools[1].peakFoam()};
        if (std::fwrite(row, sizeof(float), 7, stdout) != 7)
            return 3;
        if (fields)
            for (auto& patch : pools)
            {
                static_assert(sizeof(WakeCell) == 3 * sizeof(float));
                const unsigned count = patch.side() * patch.side();
                if (std::fwrite(patch.data(), sizeof(WakeCell), count, stdout) != count)
                    return 4;
            }
    }
    return std::fflush(stdout) == 0 ? 0 : 5;
}
