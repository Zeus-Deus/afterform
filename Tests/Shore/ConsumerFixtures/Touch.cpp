#include "CoreMinimal.h"

#include <limits>
#include "Engine/World.h"
#include "Modules/ModuleManager.h"
#include "UObject/UObjectGlobals.h"
#include "UObject/Package.h"
#include "AfterformTouchLibrary.h"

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
            UE_LOG(LogTemp, Error, TEXT("TOUCH FAIL line %d: %s"), __LINE__, TEXT(#Expr));                         \
            return;                                                                                                \
        }                                                                                                          \
    } while (false)
        const FVector Centre(230, 33, 66), Up(0, 0, 1), Side(0, 1, 0);
        const auto Pads = UAfterformTouchLibrary::FingerContacts(Centre, Up, Side, 1.f);
        VERIFY_LAYER(Pads.Num() == 5);
        for (int32 I = 0; I < Pads.Num(); ++I)
            VERIFY_LAYER(Pads[I].Region == I && Pads[I].RadiusCm > 0 && Pads[I].End.Z > Pads[I].Start.Z);
        const FVector Push = UAfterformTouchLibrary::PressureOffset(Pads, Pads[0].Start, Up, 3.f);
        VERIFY_LAYER(Push.Z < -2. && Push.Z >= -3.001 && Push.X == 0. && Push.Y == 0.);
        VERIFY_LAYER(UAfterformTouchLibrary::PressureOffset(Pads, Centre + Side * 50, Up, 3.f).IsNearlyZero());
        VERIFY_LAYER(UAfterformTouchLibrary::PressureOffset(Pads, Centre, Up, 0.f).IsNearlyZero());
        VERIFY_LAYER(UAfterformTouchLibrary::PressureOffset(Pads, FVector(NAN, 0, 0), Up, 3.f).IsNearlyZero());
        VERIFY_LAYER(UAfterformTouchLibrary::PressureOffset(Pads, Centre, FVector(0, NAN, 1), 3.f).IsNearlyZero());
        VERIFY_LAYER(
            UAfterformTouchLibrary::PressureOffset(Pads, Centre, Up, std::numeric_limits<float>::infinity())
                .IsNearlyZero());
        VERIFY_LAYER(UAfterformTouchLibrary::StaticClass()->FindFunctionByName(TEXT("FingerContacts")));
        UE_LOG(LogTemp, Display, TEXT("TOUCH PASS %s pads=%d contact=%.3fcm"), *World->GetPackage()->GetName(),
               Pads.Num(), Push.Z);
#undef VERIFY_LAYER
    }
};
IMPLEMENT_PRIMARY_GAME_MODULE(FTideModule, Tide, "Tide");
