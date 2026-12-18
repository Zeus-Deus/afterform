#pragma once
#include "AFBudget.h"
namespace af
{
// A soft budget for one group (not an FPS cap). Feed the previous aggregate
// cost of this group's dynamic work once per frame. Never include a GPU readback.
struct Governor
{
    float capacity = 0, previousTarget = 0;
    unsigned previousWork = 0, spareFrames = 0;
    unsigned plan(Request* requests, size_t count, float targetMs, float lastCpuMs)
    {
        constexpr float Largest = 10000000.f;
        if (!(targetMs > 0) || !std::isfinite(targetMs))
        {
            *this = {};
            return distribute(requests, count, 0);
        }
        if (previousTarget <= 0)
        {
            capacity = std::min(Largest, targetMs * 180);
        }
        else if (previousTarget != targetMs)
        {
            capacity = std::min(Largest, capacity * (targetMs / previousTarget));
            spareFrames = 0;
        }
        else if (previousWork > 0 && lastCpuMs > 0 && std::isfinite(lastCpuMs))
        {
            if (lastCpuMs > 1.085f * targetMs)
            {
                capacity = std::max(1.f, std::min(capacity, float(previousWork))
                                             * std::clamp(targetMs / lastCpuMs, .25f, .89f));
                spareFrames = 0;
            }
            else if (lastCpuMs < .79f * targetMs)
            {
                if (++spareFrames >= 8)
                {
                    capacity = std::min(Largest, capacity * 1.28f + 4.f);
                    spareFrames = 0;
                }
            }
            else
                spareFrames = 0;
        }
        else if (previousWork == 0 && ++spareFrames >= 12)
        {
            // Probe the cheapest eligible job after a fully dormant interval.
            capacity = std::min(Largest, std::max(24.f, capacity * 1.15f));
            spareFrames = 0;
        }
        previousTarget = targetMs;
        previousWork = distribute(requests, count, unsigned(capacity));
        return previousWork;
    }
};
} // namespace af
