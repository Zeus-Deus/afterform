#pragma once
#include <cstdint>

// Presentation policy for this sample's first switch from the coast to the movement studio.
// This is an admission estimate, not a reservation or part of any Afterform physics plugin.
namespace afterform::room
{
struct Headroom
{
    std::uint64_t budgetMiB = 0, usedMiB = 0, ceilingMiB = 0;
};
enum class Entry
{
    Full,
    Light,
    Wait
};

inline Entry choose(Headroom gpu, bool preferLight, unsigned width = 1440, unsigned height = 810)
{
    if (!gpu.budgetMiB && !gpu.ceilingMiB)
        return preferLight ? Entry::Light : Entry::Full;
    auto freeMiB = gpu.budgetMiB > gpu.usedMiB ? gpu.budgetMiB - gpu.usedMiB : 0;
    if (gpu.ceilingMiB && (!gpu.budgetMiB || gpu.ceilingMiB < freeMiB))
        freeMiB = gpu.ceilingMiB;
    // Measured incremental peaks at 1440x810: ~500 MiB fitted/HDR and ~1.3 GiB with
    // Lumen + strands. Leave margin for transient buffers and larger render targets.
    const auto pixels = std::uint64_t(width) * height;
    constexpr std::uint64_t reference = 1440 * 810;
    const auto extra = pixels > reference ? pixels - reference : 0;
    if (freeMiB < 768 + extra / 16384)
        return Entry::Wait;
    if (preferLight || freeMiB < 1920 + extra / 5461)
        return Entry::Light;
    return Entry::Full;
}
} // namespace afterform::room
