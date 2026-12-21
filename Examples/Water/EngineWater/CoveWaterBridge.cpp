#include "CoveWaterBridge.h"
#include "WaterBodyComponent.h"
#include "WaterBodyTypes.h"

FAfterformWaterSample UCoveWaterBridge::ReadAfterformWater_Implementation(FVector WorldPoint, double Seconds) const
{
    // This samples the current engine snapshot, not historical waves at Seconds.
    FAfterformWaterSample Sample;
    if (!IsValid(Body.Get()) || WorldPoint.ContainsNaN() || !FMath::IsFinite(Seconds) || CentreXY.ContainsNaN()
        || HalfExtentCm.ContainsNaN() || HalfExtentCm.X <= 0 || HalfExtentCm.Y <= 0)
        return Sample;
    const FVector2D Offset = FVector2D(WorldPoint) - CentreXY;
    // Closest-spline data alone is NOT proof that this location belongs to this water body.
    if (FMath::Abs(Offset.X) > HalfExtentCm.X || FMath::Abs(Offset.Y) > HalfExtentCm.Y)
    {
        Sample.Domain = EAfterformWaterDomain::Dry;
        return Sample;
    }
    using F = EWaterBodyQueryFlags;
    auto Flags =
        F::ComputeLocation | F::ComputeNormal | F::ComputeVelocity | F::ComputeDepth | F::ComputeImmersionDepth;
    if (bIncludeEngineWaves)
        Flags |= F::IncludeWaves;
    const auto Result = Body->TryQueryWaterInfoClosestToWorldLocation(WorldPoint, Flags);
    if (!Result.HasValue())
        return Sample;
    const auto& Water = Result.GetValue();
    if (Water.IsInExclusionVolume() || Water.GetWaterSurfaceDepth() <= 0)
    {
        Sample.Domain = EAfterformWaterDomain::Dry;
        return Sample;
    }
    Sample.Domain = EAfterformWaterDomain::Column;
    Sample.Point = Water.GetWaterSurfaceLocation();
    Sample.Normal = Water.GetWaterSurfaceNormal();
    Sample.VelocityCmS = Water.GetVelocity();
    Sample.DepthCm = Water.GetWaterSurfaceDepth();
    Sample.ImmersionCm = Water.GetImmersionDepth();
    return Sample;
}
