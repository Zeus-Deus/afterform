#include "CoreMinimal.h"
#include "Engine/World.h"
#include "Modules/ModuleManager.h"
#include "UObject/UObjectGlobals.h"
#include "UObject/Package.h"
#include "AfterformComponent.h"

class FTideModule : public FDefaultGameModuleImpl
{
public:
    virtual void StartupModule() override
    {
        if (!IsRunningCommandlet())
            FCoreUObjectDelegates::PostLoadMapWithWorld.AddStatic(&Check);
    }
    static void Check(UWorld* World)
    {
        if (!World || !World->IsGameWorld())
            return;
#define VERIFY_LAYER(Expr)                                                                                         \
    do                                                                                                             \
    {                                                                                                              \
        if (!(Expr))                                                                                               \
        {                                                                                                          \
            UE_LOG(LogTemp, Error, TEXT("DYNAMICS FAIL line %d: %s"), __LINE__, TEXT(#Expr));                      \
            return;                                                                                                \
        }                                                                                                          \
    } while (false)
        auto* Component = NewObject<UAfterformComponent>();
        Component->Bindings.AddDefaulted();
        Component->Bindings[0].MorphPrefix = FName(TEXT("AF_Response_"));
        TArray<FAfterformSample> Inputs;
        Inputs.AddDefaulted();
        Component->bReadBones = false;
        VERIFY_LAYER(!Component->ValidateBindings());
        VERIFY_LAYER(!Component->AddSeat() && Component->Bindings.Num() == 1); // no mesh: refuse, change nothing
        VERIFY_LAYER(!Component->SetRegionPressure(1, FVector::ZeroVector));
        VERIFY_LAYER(Component->FindFunction(TEXT("SetRegionPressure"))
                     && Component->FindFunction(TEXT("AddRegionImpulse")));
        double Peak[2] = {0., 0.};
        for (int32 Mode = 0; Mode < 2; ++Mode)
        {
            Component->bNeural = Mode == 0;
            Component->ResetMotion();
            for (int32 I = 0; I < 6; ++I)
                Component->Advance(1. / 120., Inputs);
            VERIFY_LAYER(Component->AddRegionImpulse(0, FVector(0, 0, 30)));
            VERIFY_LAYER(Component->SetRegionPressure(0, FVector(410, 0, 0)));
            for (int32 I = 0; I < 42; ++I)
            {
                Component->Advance(1. / 120., Inputs);
                const FVector V = Component->GetOffset(0);
                VERIFY_LAYER(!V.ContainsNaN());
                Peak[Mode] = FMath::Max(Peak[Mode], V.Size());
            }
            VERIFY_LAYER(Peak[Mode] > .01 && Peak[Mode] <= 4.001);
            Component->ClearRegionLoads();
            for (int32 I = 0; I < 480; ++I)
                Component->Advance(1. / 120., Inputs);
            VERIFY_LAYER(Component->GetOffset(0).Size() < .1);
        }
        Component->bSimulate = false;
        VERIFY_LAYER(Component->GetOffset(0).IsNearlyZero() && !Component->AddRegionImpulse(0, FVector(4, 5, 6)));
        UE_LOG(LogTemp, Display, TEXT("DYNAMICS PASS %s neural=%.4fcm spring=%.4fcm"),
               *World->GetPackage()->GetName(), Peak[0], Peak[1]);
#undef VERIFY_LAYER
    }
};
IMPLEMENT_PRIMARY_GAME_MODULE(FTideModule, Tide, "Tide");
