#include "AfterformWaterComponent.h"
void UAfterformWaterComponent::Impact(FVector P, float Strength)
{
    if (!Patch)
        Patch = MakeUnique<af::Wake>();
    Patch->impulse({float(P.X - WakeCenter.X), float(P.Y - WakeCenter.Y), 0}, Strength);
}
bool UAfterformWaterComponent::DisturbSurface(FVector Previous, FVector Current, FVector2D RadiiCm, float Seconds)
{
    const auto Relative = [&](FVector P) -> af::Point
    { return {float(P.X - WakeCenter.X), float(P.Y - WakeCenter.Y), float(P.Z - WaterlineCm)}; };
    if (!Patch)
        Patch = MakeUnique<af::Wake>();
    return Patch->displace(Relative(Previous), Relative(Current), float(RadiiCm.X), float(RadiiCm.Y), 0.f, Seconds);
}
float UAfterformWaterComponent::FoamAt(FVector P) const
{
    return Patch ? Patch->foamAt(float(P.X - WakeCenter.X), float(P.Y - WakeCenter.Y)) : 0.f;
}
void UAfterformWaterComponent::AdvanceWaves(float Seconds)
{
    if (Patch)
        Patch->advance(Seconds);
}
float UAfterformWaterComponent::SurfaceAt(FVector P) const
{
    return WaterlineCm + (Patch ? Patch->sample(float(P.X - WakeCenter.X), float(P.Y - WakeCenter.Y)) : 0);
}
float UAfterformWaterComponent::UpdateMoisture(float Previous, FVector P, EAfterformSurface Surface,
                                               float Seconds) const
{
    af::WaterState State{af::sat(Previous)};
    af::WaterField F;
    F.level = SurfaceAt(P);
    State.advance(Seconds, F.submerged(float(P.Z)), af::Material(Surface), float(WindCmS.Size()));
    return State.moisture;
}
