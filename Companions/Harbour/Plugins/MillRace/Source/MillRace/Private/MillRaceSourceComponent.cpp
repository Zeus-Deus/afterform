#include "MillRaceSourceComponent.h"

namespace
{
mill::WorldPoint SurveyPoint(FVector P)
{
    return {P.X, P.Y, P.Z};
}
} // namespace

UMillRaceSourceComponent::UMillRaceSourceComponent()
{
    PrimaryComponentTick.bCanEverTick = false;
}

bool UMillRaceSourceComponent::SetSurvey(FVector UpstreamCm, FVector DownstreamCm, float UpstreamHalfWidthCm,
                                         float DownstreamHalfWidthCm, float UpstreamDepthCm,
                                         float DownstreamDepthCm, float DischargeM3S)
{
    return Survey.configure(SurveyPoint(UpstreamCm), SurveyPoint(DownstreamCm), UpstreamHalfWidthCm,
                            DownstreamHalfWidthCm, UpstreamDepthCm, DownstreamDepthCm, DischargeM3S);
}

FAfterformWaterSample UMillRaceSourceComponent::ReadAfterformWater_Implementation(FVector WorldPoint,
                                                                                  double Seconds) const
{
    const auto Sample = Survey.read(SurveyPoint(WorldPoint), Seconds);
    FAfterformWaterSample Out;
    if (Sample.domain == af::hydro::Domain::Dry)
        Out.Domain = EAfterformWaterDomain::Dry;
    if (Sample.hasSurface())
    {
        const auto A = Survey.origin();
        Out.Domain = EAfterformWaterDomain::Column;
        Out.Point = FVector(A.x + Sample.surface.x, A.y + Sample.surface.y, A.z + Sample.surface.z);
        Out.Normal = FVector(Sample.normal.x, Sample.normal.y, Sample.normal.z);
        Out.VelocityCmS = FVector(Sample.velocity.x, Sample.velocity.y, Sample.velocity.z);
        Out.DepthCm = Sample.depthCm;
        Out.ImmersionCm = Sample.immersionCm;
    }
    return Out; // Beyond either endpoint the survey has no data. Never invent a dry bank.
}
