#pragma once
#include "AfterformBudgetLibrary.h"
#include "AFBudget.h"
#include "AFContactFrame.h"
namespace af
{
inline Point point(const FVector& p)
{
    return {float(p.X), float(p.Y), float(p.Z)};
}
inline FVector vector(Point p)
{
    return FVector(p.x, p.y, p.z);
}
inline Tier tier(EAfterformQuality quality)
{
    return Tier(FMath::Clamp(int(quality), 0, 3));
}
inline ContactFrame fromWorld(const TArray<FAfterformCollider>& source)
{
    ContactFrame result;
    for (auto& c : source)
        if (result.count < 32)
            result.add({point(c.Start), point(c.End), c.RadiusCm, c.Region});
    return result;
}
} // namespace af
