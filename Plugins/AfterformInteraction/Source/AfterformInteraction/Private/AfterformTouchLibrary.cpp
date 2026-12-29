#include "AfterformTouchLibrary.h"
#include "AFConvert.h"
#include "AFPressure.h"
TArray<FAfterformCollider> UAfterformTouchLibrary::FingerContacts(FVector Centre, FVector Outward, FVector Across,
                                                                  float Spread)
{
    TArray<FAfterformCollider> Points;
    af::PressureHand Hand;
    Hand.fan(af::point(Centre), af::point(Outward), af::point(Across), Spread);
    for (auto& Tip : Hand.tips)
    {
        auto& C = Points.AddDefaulted_GetRef();
        C.Start = af::vector(Tip.a);
        C.End = af::vector(Tip.b);
        C.RadiusCm = Tip.radius;
        C.Region = Tip.region;
    }
    return Points;
}
FVector UAfterformTouchLibrary::PressureOffset(const TArray<FAfterformCollider>& Fingers, FVector Position,
                                               FVector Normal, float DepthCm)
{
    if (Position.ContainsNaN() || Normal.ContainsNaN() || Normal.IsNearlyZero() || !FMath::IsFinite(DepthCm))
        return FVector::ZeroVector;
    for (const auto& Finger : Fingers)
        if (Finger.Start.ContainsNaN() || Finger.End.ContainsNaN() || !FMath::IsFinite(Finger.RadiusCm))
            return FVector::ZeroVector;
    af::PressureHand H;
    H.tips = af::fromWorld(Fingers);
    return af::vector(H.sample(af::point(Position), af::point(Normal.GetSafeNormal()), DepthCm));
}
