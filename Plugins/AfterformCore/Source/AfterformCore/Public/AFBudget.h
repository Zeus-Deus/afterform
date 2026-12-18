#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

namespace af
{
// Work units are relative costs per second; they are not a promise of milliseconds on a GPU.
enum class Tier : unsigned char
{
    Dormant,
    Lite,
    Balanced,
    Hero
};
enum Features : unsigned
{
    Fabric = 1,
    Guides = 2,
    Water = 4,
    Tissue = 8,
    Touch = 16,
    All = 31
};
struct Quality
{
    unsigned stride, iterations, strands;
    bool selfCollision;
    bool due(uint64_t step, unsigned active) const { return active && stride && (step % stride) == 0; }
};
constexpr Quality profile(Tier level)
{
    switch (level)
    {
    case Tier::Hero:
        return {1, 5, 16, true};
    case Tier::Balanced:
        return {2, 3, 9, true};
    case Tier::Lite:
        return {4, 2, 4, false};
    default:
        return {0, 0, 0, false};
    }
}
inline Tier distanceTier(Tier limit, float cm)
{
    if (!std::isfinite(cm) || cm < 0.f)
        return Tier::Dormant;
    return std::min(limit, cm < 750    ? Tier::Hero
                           : cm < 1600 ? Tier::Balanced
                           : cm < 3600 ? Tier::Lite
                                       : Tier::Dormant);
}
constexpr unsigned estimate(Tier level, unsigned mask)
{
    const auto q = profile(level);
    if (!q.stride)
        return 0;
    return (4 / q.stride)
           * (((mask & Fabric) ? 6 * q.iterations : 0) + ((mask & Guides) ? q.strands : 0)
              + ((mask & Water) ? 3 : 0) + ((mask & Tissue) ? 2 : 0) + ((mask & Touch) ? 1 : 0));
}
struct Request
{
    float distance;
    int priority;
    Tier ceiling;
    unsigned mask;
    Tier assigned = Tier::Dormant;
};
// Priority is explicit; ties go to the closest then the earliest request. No per-actor timers.
inline unsigned distribute(Request* actors, size_t count, unsigned limit)
{
    std::vector<size_t> order;
    order.reserve(count);
    for (size_t i = 0; i < count; ++i)
    {
        actors[i].assigned = Tier::Dormant;
        if (limit && (actors[i].mask & All) && distanceTier(actors[i].ceiling, actors[i].distance) != Tier::Dormant)
            order.push_back(i);
    }
    std::sort(order.begin(), order.end(),
              [&](size_t l, size_t r)
              {
                  const auto& a = actors[l];
                  const auto& b = actors[r];
                  if (a.priority != b.priority)
                      return a.priority > b.priority;
                  return a.distance == b.distance ? l < r : a.distance < b.distance;
              });
    unsigned left = limit;
    for (size_t i : order)
    {
        Request& a = actors[i];
        for (int k = int(distanceTier(a.ceiling, a.distance)); k > 0; --k)
        {
            auto cost = estimate(Tier(k), a.mask);
            if (cost <= left)
            {
                left -= cost;
                a.assigned = Tier(k);
                break;
            }
        }
    }
    return limit - left;
}
} // namespace af
