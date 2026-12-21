#include "Tide.h"
#if __has_include("CoveWaterBridge.h")
#include "CoveWaterBridge.h"
#include "WaterBodyLakeActor.h"
#include "WaterBodyComponent.h"
#endif
#include "CoreMinimal.h"
#include "AfterformBudgetLibrary.h"
#include "AfterformWaterComponent.h"
#include "Engine/World.h"
#include "Modules/ModuleManager.h"
#include "UObject/UObjectGlobals.h"
#include "UObject/Package.h"

class FTideModule : public FDefaultGameModuleImpl
{
public:
    virtual void StartupModule() override
    {
        if (!IsRunningCommandlet())
        {
            FCoreUObjectDelegates::PostLoadMapWithWorld.AddStatic(&CheckWater);
        }
    }

    static bool CheckFlow()
    {
        auto* Flow = NewObject<UAfterformFlowComponent>();
        auto* Custom = NewObject<UTideProvider>();
        auto* Reverse = NewObject<UTideProvider>();
        Reverse->SpeedCmS = -35.f;
        FAfterformFlowSetup Setup;
        Setup.Origin = FVector(1000000000., 0., 18.);
        Setup.CurrentCmS = FVector(60, 0, 0);
        Setup.Wakes = EAfterformWakes::Off;
        if (Flow->PrimaryComponentTick.bCanEverTick || !Flow->InitializeFlow(Setup)
            || !Flow->FindFunction(TEXT("AdvanceFlow")))
            return false;
        auto P = Setup.Origin;
        if (!Flow->AddSwell(FVector(1, 0, 0), 3, 200, 0))
            return false;
        auto Crest = Flow->ReadWater(P, true);
        if (!FMath::IsNearlyEqual(Crest.ImmersionCm, 3.f) || !Flow->AdvanceFlow(0, 1.f / 60, P, {}, {})
            || Flow->WakeActive())
            return false;
        FAfterformWaterMotion Body;
        Body.PreviousCm = Body.CurrentCm = P;
        for (auto Choice : {EAfterformWakes::Rings, EAfterformWakes::Grid})
        {
            Setup.Wakes = Choice;
            if (!Flow->InitializeFlow(Setup, Custom))
                return false;
            FAfterformWaterMotion Missing = Body;
            Missing.CurrentCm.Y = 90;
            if (Flow->AdvanceFlow(1, 1.f / 60, P, {Body, Missing}, {}) || Flow->SimulationSeconds() != 0
                || Flow->WakeActive())
                return false;
            if (!Flow->AdvanceFlow(1, 1.f / 60, P, {Body}, {}) || Flow->AdvanceFlow(1, 1.f / 60, P, {Body}, {})
                || !Flow->WakeActive())
                return false;
            auto Base = Flow->ReadWater(P, false);
            auto Wake = Flow->ReadWater(P + FVector(-8, 0, 0), true);
            auto Load = Flow->Pontoon(P, 15, FVector::ZeroVector, P, false);
            if (Base.VelocityCmS.X != 90 || Base.ImmersionCm != 0 || Wake.Aeration <= 0 || Load.ForceN.Z <= 0
                || Load.ForceN.X <= 0)
                return false;
            // The caller can replace a game provider independently of its backend. A rejected
            // setup must leave the previous source, wake and committed clock intact.
            const double Clock = Flow->SimulationSeconds();
            auto Invalid = Setup;
            Invalid.DensityKgM3 = -1;
            if (Clock <= 0 || Flow->InitializeFlow(Invalid, Reverse) || !Flow->WakeActive()
                || Flow->SimulationSeconds() != Clock || Flow->ReadWater(P, false).VelocityCmS.X != 90
                || Flow->ReadWater(P + FVector(-8, 0, 0), true).Aeration != Wake.Aeration
                || Flow->AdvanceFlow(1, 1.f / 60, P, {Body}, {}))
                return false;
            if (!Flow->InitializeFlow(Setup, Reverse) || Flow->WakeActive() || Flow->SimulationSeconds() != 0
                || Flow->ReadWater(P, false).VelocityCmS.X != -35
                || Flow->Pontoon(P, 15, FVector::ZeroVector, P, false).ForceN.X >= 0
                || !Flow->AdvanceFlow(1, 1.f / 60, P, {Body}, {}) || !Flow->WakeActive())
                return false;
            Flow->ClearFlow();
            if (Flow->WakeActive() || Flow->SimulationSeconds() != 0
                || Flow->ReadWater(P, false).VelocityCmS.X != -35 || !Flow->InitializeFlow(Setup, Custom))
                return false;
            Body.CurrentCm = P + FVector(1.5, 0, 0);
            if (!Flow->AdvanceFlow(1, 1.f / 60, P, {Body}, {}) || Flow->WakeActive())
                return false;
            Body.CurrentCm = P;
        }
        UE_LOG(LogTemp, Display,
               TEXT("FLOW SWAP PASS +90 to -35 cm/s, failed replacement preserves clock and wake"));
        UE_LOG(LogTemp, Display,
               TEXT("FLOW PASS custom source, sea, large origins, off, rings, grid, force, missing tile, single "
                    "owner"));
        return true;
    }
    static void CheckWater(UWorld* World)
    {
        if (!World || !World->IsGameWorld())
            return;
#if __has_include("CoveWaterBridge.h")
        auto* Bridge = NewObject<UCoveWaterBridge>();
        auto* Sink = NewObject<UAfterformFlowComponent>();
        const FVector Centre(0., 0., 130.);
        if (!Sink->InitializeFlow({}, Bridge) || Sink->ReadWater(Centre).Domain != EAfterformWaterDomain::Unknown)
        {
            UE_LOG(LogTemp, Error, TEXT("Engine water: expected unloaded source"));
            return;
        }
        auto* Lake = World->SpawnActor<AWaterBodyLake>(Centre, FRotator::ZeroRotator);
        if (!Lake || !Lake->GetWaterBodyComponent())
        {
            UE_LOG(LogTemp, Error, TEXT("No UE water body"));
            return;
        }
        Bridge->Body = Lake->GetWaterBodyComponent();
        Bridge->CentreXY = FVector2D::ZeroVector;
        Bridge->HalfExtentCm = FVector2D(80., 120.);
        const FVector Below = Centre - FVector(0, 0, 3);
        const auto Live = Sink->ReadWater(Below);
        const auto Bank = Sink->ReadWater(Below + FVector(100, 0, 0));
        if (Live.Domain != EAfterformWaterDomain::Column || Bank.Domain != EAfterformWaterDomain::Dry
            || Live.DepthCm <= 0 || Live.Normal.Z < .95 || !FMath::IsNearlyEqual(Live.ImmersionCm, 3.f, .01f))
        {
            UE_LOG(LogTemp, Error, TEXT("Engine water: sample %d bank %d z %.3f head %.3f depth %.3f"),
                   int32(Live.Domain), int32(Bank.Domain), Live.Point.Z, Live.ImmersionCm, Live.DepthCm);
            return;
        }
        UE_LOG(LogTemp, Display,
               TEXT("ENGINE WATER PASS UE lake sample height %.3f cm, immersion %.3f cm, bed depth %.3f cm, dry "
                    "exterior"),
               Live.Point.Z, Live.ImmersionCm, Live.DepthCm);
        Lake->Destroy();
#endif
        if (!CheckFlow())
        {
            UE_LOG(LogTemp, Error, TEXT("TIDE FAIL extended interface"));
            return;
        }
        auto* Water = NewObject<UAfterformWaterComponent>();
        const auto Quality = UAfterformBudgetLibrary::ChooseQuality(0.f, EAfterformQuality::Hero);
        const float Wet = Water->UpdateMoisture(0.f, FVector(0, 0, -10), EAfterformSurface::Cotton, 1.f);
        const float Dry = Water->UpdateMoisture(Wet, FVector(0, 0, 10), EAfterformSurface::Cotton, 1.f);
        Water->WaterlineCm = -8.f;
        Water->WakeCenter = FVector2D(-125., 422.);
        const FVector Edge(-113, 422, -8);
        const bool Hit =
            Water->DisturbSurface(FVector(-126, 422, -8), FVector(-125, 422, -8), FVector2D(12, 18), 1.f / 60.f);
        Water->AdvanceWaves(1.f / 60.f);
        const float Rim = Water->FoamAt(Edge);
        const float Rise = Water->SurfaceAt(Edge) - Water->WaterlineCm;
        Water->ClearWaves();
        if (Hit && Rim > .2f && Rise > .001f && Water->FoamAt(Edge) == 0 && Water->SurfaceAt(Edge) == -8.f
            && Quality == EAfterformQuality::Hero && Wet > .9f && Wet <= 1.f && Dry > 0.f && Dry < Wet)
        {
            UE_LOG(LogTemp, Display, TEXT("TIDE PASS %s wet=%.4f dry=%.4f rim=%.3f rise=%.3f"),
                   *World->GetPackage()->GetName(), Wet, Dry, Rim, Rise);
        }
        else
        {
            UE_LOG(LogTemp, Error, TEXT("TIDE FAIL quality=%d wet=%f dry=%f"), int32(Quality), Wet, Dry);
        }
    }
};

IMPLEMENT_PRIMARY_GAME_MODULE(FTideModule, Tide, "Tide");

FAfterformWaterSample UTideProvider::ReadAfterformWater_Implementation(FVector At, double Seconds) const
{
    FAfterformWaterSample S;
    if (At.Y > 80)
        return S;
    S.Domain = EAfterformWaterDomain::Column;
    S.Point = FVector(At.X, At.Y, 18);
    S.VelocityCmS = FVector(SpeedCmS, 0, 0);
    S.ImmersionCm = float(18 - At.Z);
    S.DepthCm = 180;
    return S;
}
