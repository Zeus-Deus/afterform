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

    static void CheckWater(UWorld* World)
    {
        if (!World || !World->IsGameWorld())
            return;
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
