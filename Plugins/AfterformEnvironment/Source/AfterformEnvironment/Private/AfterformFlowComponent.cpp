#include "AfterformFlowComponent.h"
#include "AFHydroForces.h"
#include "AFRingWake.h"
#include "AFSea.h"
#include "AFWakePatch.h"
#include "AFWaterStep.h"

namespace AfterformFlow
{
af::Point Local(FVector V)
{
    return {float(V.X), float(V.Y), float(V.Z)};
}
FVector Vector(af::Point P)
{
    return FVector(P.x, P.y, P.z);
}

// No history or lattice. Use the same input and clock validation when just sampling a sea.
struct FNoWake
{
    bool canAdvance(float Dt, af::Point Current) const { return Dt > 0 && Dt <= .125f && Current.sq() <= 1.e14f; }
    bool follow(af::Point) const { return true; }
    void impact(af::Point, float, float) const {}
    void disturb(const af::hydro::Contact&, float) const {}
    void advance(float, af::Point) const {}
};
} // namespace AfterformFlow

struct FAfterformFlowState
{
    af::hydro::Fluid Fluid;
    af::hydro::StepOwner Clock;
    TUniquePtr<af::hydro::Sea> Swell;
    TUniquePtr<af::hydro::RingWake> Rings;
    TUniquePtr<af::hydro::WakePatch> Grid;
    FVector Origin;
    af::Point Transport;
    float TeleportCm = 96;

    af::hydro::Sample SampleAt(UObject* Source, af::Point P, double Time) const
    {
        using namespace AfterformFlow;
        using af::hydro::Sample;
        if (!P.finite())
            return {};
        if (Swell)
            return af::hydro::query(*Swell, P, Time);
        if (!IsValid(Source))
            return {};
        const auto S = IAfterformWaterSource::Execute_ReadAfterformWater(Source, Origin + Vector(P), Time);
        switch (S.Domain)
        {
        case EAfterformWaterDomain::Dry:
            return Sample::dry();
        case EAfterformWaterDomain::Volume:
            return Sample::volume(Local(S.VelocityCmS), S.ImmersionCm);
        case EAfterformWaterDomain::Column:
            return Sample::column(Local(S.Point - Origin), Local(S.Normal), Local(S.VelocityCmS), S.ImmersionCm,
                                  S.DepthCm, S.Aeration);
        default:
            return {};
        }
    }

    af::hydro::Sample Read(UObject* Source, FVector Position, bool bInclude) const
    {
        const auto Base = SampleAt(Source, AfterformFlow::Local(Position - Origin), Clock.time());
        if (bInclude && Grid)
            return af::hydro::overlay(Base, *Grid, Fluid);
        if (bInclude && Rings)
            return af::hydro::overlay(Base, *Rings, Fluid);
        return Base;
    }
};

UAfterformFlowComponent::UAfterformFlowComponent()
{
    PrimaryComponentTick.bCanEverTick = false;
}

bool UAfterformFlowComponent::InitializeFlow(const FAfterformFlowSetup& Setup, UObject* Source)
{
    using namespace AfterformFlow;
    if (bReading || !IsInGameThread() || Setup.Origin.ContainsNaN()
        || !(Setup.TeleportCm > 0 && Setup.TeleportCm <= 1.e6f)
        || (Source
            && (!IsValid(Source)
                || !Source->GetClass()->ImplementsInterface(UAfterformWaterSource::StaticClass()))))
        return false;
    auto Next = MakeShared<FAfterformFlowState>();
    Next->Fluid = {Local(Setup.GravityCmS2), Setup.DensityKgM3, Setup.KinematicViscosityM2S};
    Next->Origin = Setup.Origin;
    Next->Transport = Local(Setup.CurrentCmS);
    Next->TeleportCm = Setup.TeleportCm;
    if (!Next->Fluid.valid() || !(Next->Transport.sq() <= 1.e12f))
        return false;
    if (!Source)
    {
        Next->Swell = MakeUnique<af::hydro::Sea>();
        if (!Next->Swell->configure({}, Next->Fluid, Setup.MeanDepthCm, Next->Transport))
            return false;
    }
    const af::hydro::PatchSettings Config{uint32(Setup.GridSide),   Setup.PatchWidthCm,
                                          Setup.PropagationDepthCm, Setup.DampingPerSecond,
                                          Setup.FoamDecayPerSecond, Setup.MaxWakeCm};
    switch (Setup.Wakes)
    {
    case EAfterformWakes::Off:
        break;
    case EAfterformWakes::Grid:
        Next->Grid = MakeUnique<af::hydro::WakePatch>();
        if (!Next->Grid->configure({}, Next->Fluid, Config))
            return false;
        break;
    case EAfterformWakes::Rings:
        Next->Rings = MakeUnique<af::hydro::RingWake>();
        if (!Next->Rings->configure({}, Next->Fluid, Config))
            return false;
        break;
    default:
        return false;
    }
    Provider = Source;
    State = MoveTemp(Next);
    return true;
}

bool UAfterformFlowComponent::AddSwell(FVector Direction, float AmplitudeCm, float WavelengthCm, float PhaseRadians)
{
    return !bReading && State && State->Swell
           && State->Swell->addWave(AfterformFlow::Local(Direction), AmplitudeCm, WavelengthCm, PhaseRadians);
}

bool UAfterformFlowComponent::AdvanceFlow(int64 StepId, float Seconds, FVector FocusCm,
                                          const TArray<FAfterformWaterMotion>& Motions,
                                          const TArray<FAfterformWaterImpact>& Impacts)
{
    using namespace AfterformFlow;
    using af::hydro::StepOwner;
    if (!IsInGameThread() || !State || bReading || StepId < 0 || Motions.Num() > int32(StepOwner::MaxInputs)
        || Impacts.Num() > int32(StepOwner::MaxInputs) || (!State->Swell && !IsValid(Provider.Get())))
        return false;
    TGuardValue<bool> Guard(bReading, true);
    std::array<af::hydro::Motion, StepOwner::MaxInputs> Bodies;
    std::array<af::hydro::Impact, StepOwner::MaxInputs> Hits;
    for (int32 I = 0; I < Motions.Num(); ++I)
    {
        const auto& M = Motions[I];
        Bodies[I] = {Local(M.PreviousCm - State->Origin), Local(M.CurrentCm - State->Origin), float(M.RadiiCm.X),
                     float(M.RadiiCm.Y)};
    }
    for (int32 I = 0; I < Impacts.Num(); ++I)
    {
        const auto& M = Impacts[I];
        Hits[I] = {Local(M.Point - State->Origin), M.Strength, M.RadiusCm};
    }
    const af::hydro::WaterStep Batch{
        uint64(StepId),        Seconds,     Local(FocusCm - State->Origin), State->Transport, Bodies.data(),
        uint32(Motions.Num()), Hits.data(), uint32(Impacts.Num()),          State->TeleportCm};
    const auto Read = [this](af::Point P, double T) { return State->SampleAt(Provider.Get(), P, T); };
    if (State->Grid)
        return State->Clock.advance(*State->Grid, Read, Batch);
    if (State->Rings)
        return State->Clock.advance(*State->Rings, Read, Batch);
    FNoWake Disabled;
    return State->Clock.advance(Disabled, Read, Batch);
}

FAfterformWaterSample UAfterformFlowComponent::ReadWater(FVector WorldPoint, bool bIncludeWakes) const
{
    using namespace AfterformFlow;
    FAfterformWaterSample Out;
    if (!IsInGameThread() || !State || bReading)
        return Out;
    TGuardValue<bool> Guard(bReading, true);
    const auto S = State->Read(Provider.Get(), WorldPoint, bIncludeWakes);
    if (!S.valid())
        return Out;
    if (S.hasSurface())
    {
        Out.Domain = EAfterformWaterDomain::Column;
        Out.Point = State->Origin + Vector(S.surface);
        Out.Normal = Vector(S.normal);
        Out.Aeration = S.aeration;
        Out.DepthCm = S.depthCm;
    }
    else
        Out.Domain = S.inside() ? EAfterformWaterDomain::Volume : EAfterformWaterDomain::Dry;
    Out.VelocityCmS = Vector(S.velocity);
    Out.ImmersionCm = S.immersionCm;
    return Out;
}

FAfterformWaterLoad UAfterformFlowComponent::Pontoon(FVector WorldPoint, float RadiusCm, FVector VelocityCmS,
                                                     FVector CentreOfMassCm, bool bIncludeWakes) const
{
    using namespace AfterformFlow;
    FAfterformWaterLoad Out;
    if (!IsInGameThread() || !State || bReading)
        return Out;
    TGuardValue<bool> Guard(bReading, true);
    const auto S = State->Read(Provider.Get(), WorldPoint, bIncludeWakes);
    const auto Load =
        af::hydro::sphereLoad(S, State->Fluid, RadiusCm, Local(VelocityCmS), Local(WorldPoint - CentreOfMassCm));
    Out.ForceN = Vector(Load.forceN);
    Out.TorqueNm = Vector(Load.torqueNm);
    Out.DisplacedM3 = Load.displacedM3;
    Out.ImmersedFraction = Load.immersed;
    Out.GaugePressurePa = af::hydro::gaugePa(S, State->Fluid);
    Out.bKnown = S.valid();
    return Out;
}

void UAfterformFlowComponent::ClearFlow()
{
    if (!State || bReading)
        return;
    State->Clock = {};
    if (State->Grid)
        State->Grid->reset();
    if (State->Rings)
        State->Rings->reset();
}

bool UAfterformFlowComponent::WakeActive() const
{
    return State && ((State->Grid && State->Grid->active()) || (State->Rings && State->Rings->active()));
}

double UAfterformFlowComponent::SimulationSeconds() const
{
    return State ? State->Clock.time() : 0.;
}
