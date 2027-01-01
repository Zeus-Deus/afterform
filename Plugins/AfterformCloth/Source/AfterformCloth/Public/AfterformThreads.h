#pragma once
#include "CoreMinimal.h"
#include "Async/ParallelFor.h"

namespace af
{
// Hands solver work to the engine's task threads. Results do not depend on how it is split.
struct Threads
{
    template <typename Body> void operator()(size_t Count, Body Work) const
    {
        const int32 Parts = FMath::Clamp(int32(Count / 512), 1, 8);
        ParallelFor(Parts, [&](int32 I) { Work(Count * I / Parts, Count * (I + 1) / Parts); });
    }
};
} // namespace af
