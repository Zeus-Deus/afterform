// No art or actor ticks. Compile just the selected game plugins and talk to the installed public APIs.
#include "CoreMinimal.h"
#include "Engine/World.h"
#include "Interfaces/IPluginManager.h"
#include "Modules/ModuleManager.h"
#include "UObject/Package.h"
#if WITH_DOCK_PROOF
#include "DockExposureComponent.h"
#endif
#if WITH_CHANNEL_PROOF
#include "MillRaceSourceComponent.h"
#endif

#define REQUIRE_DOCK(Expr)                                                                                         \
    do                                                                                                             \
    {                                                                                                              \
        if (!(Expr))                                                                                               \
        {                                                                                                          \
            UE_LOG(LogTemp, Error, TEXT("HARBOUR FAIL line %d: %s"), __LINE__, TEXT(#Expr));                       \
            return;                                                                                                \
        }                                                                                                          \
    } while (false)

class FHarbourCheck : public FDefaultGameModuleImpl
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
        const auto Core = IPluginManager::Get().FindPlugin(TEXT("AfterformCore"));
        REQUIRE_DOCK(Core && Core->IsEnabled());
        const FString Version = Core->GetDescriptor().VersionName;
#if __has_include("AFHydro.h")
        REQUIRE_DOCK(Version == TEXT("0.9.0"));
#else
        REQUIRE_DOCK(Version == TEXT("0.8.0"));
#endif
        const float Dt = 1.f / 60.f;
#if WITH_CHANNEL_PROOF
        const FVector A(1.e9, -2.e9, 5.e8), B = A + FVector(0., 1000., -10.);
        const FVector Mid = A + FVector(0., 500., -5.);
        auto* Source = NewObject<UMillRaceSourceComponent>();
        auto* Flow = NewObject<UAfterformFlowComponent>();
        FAfterformFlowSetup Setup;
        Setup.Origin = A;
        Setup.Wakes = EAfterformWakes::Rings;
        REQUIRE_DOCK(!Source->PrimaryComponentTick.bCanEverTick && Source->FindFunction(TEXT("SetSurvey")));
        REQUIRE_DOCK(Flow->InitializeFlow(Setup, Source));
        REQUIRE_DOCK(Flow->ReadWater(Mid).Domain == EAfterformWaterDomain::Unknown);
        REQUIRE_DOCK(Source->SetSurvey(A, B, 200, 100, 60, 40, 1.2f));
        const auto Sample = Flow->ReadWater(Mid, false);
        REQUIRE_DOCK(Sample.Domain == EAfterformWaterDomain::Column && Sample.Point.Equals(Mid, .001));
        REQUIRE_DOCK(Sample.DepthCm == 50 && Sample.Normal.Y > 0);
        REQUIRE_DOCK(FMath::IsNearlyEqual(Sample.VelocityCmS.Y, 150., .001));
        REQUIRE_DOCK(!Source->SetSurvey(B, B, 200, 100, 60, 40, 0));
        REQUIRE_DOCK(Flow->ReadWater(Mid).Point.Equals(Mid, .001));
        const auto Dry = Mid + FVector(150., 0., 0.);
        const auto Outside = Mid + FVector(0., 502., 0.);
        REQUIRE_DOCK(Flow->ReadWater(Dry).Domain == EAfterformWaterDomain::Dry);
        REQUIRE_DOCK(Flow->ReadWater(Outside).Domain == EAfterformWaterDomain::Unknown);
        FAfterformWaterImpact Missing, Contact;
        Missing.Point = Outside;
        Contact.Point = Mid;
        REQUIRE_DOCK(!Flow->AdvanceFlow(0, Dt, Mid, {}, {Contact, Missing}));
        REQUIRE_DOCK(Flow->SimulationSeconds() == 0 && !Flow->WakeActive());
        REQUIRE_DOCK(Flow->AdvanceFlow(0, Dt, Mid, {}, {Contact}) && Flow->WakeActive());
        REQUIRE_DOCK(!Flow->AdvanceFlow(0, Dt, Mid, {}, {Contact}));
        const auto Force = Flow->Pontoon(Mid, 10.f, FVector::ZeroVector, Mid);
        REQUIRE_DOCK(Force.bKnown && Force.ForceN.Y > 0 && Force.ForceN.Z > 19 && Force.ForceN.Z < 22);
        REQUIRE_DOCK(FMath::IsNearlyEqual(Force.ImmersedFraction, .5f));
        REQUIRE_DOCK(Source->SetSurvey(A, B, 200, 100, 60, 40, -1.2f));
        const auto Reverse = Flow->Pontoon(Mid, 10.f, FVector::ZeroVector, Mid);
        REQUIRE_DOCK(Reverse.bKnown && Reverse.ForceN.Y < 0 && Flow->SimulationSeconds() == double(Dt));
        REQUIRE_DOCK(Flow->WakeActive());
        UE_LOG(LogTemp, Display, TEXT("CHANNEL PASS cm/s=%.3f dragN=%.4f reversedN=%.4f h=%.3f"),
               Sample.VelocityCmS.Y, Force.ForceN.Y, Reverse.ForceN.Y, Force.ImmersedFraction);
        Flow->ClearFlow();
#endif
#if WITH_DOCK_PROOF
        auto* Registry = World->GetSubsystem<UAfterformExtensionSubsystem>();
        auto* Gear = NewObject<UDockExposureComponent>();
        REQUIRE_DOCK(Registry && !Gear->PrimaryComponentTick.bCanEverTick);
        REQUIRE_DOCK(Gear->FindFunction(TEXT("StageExposure")) && Gear->FindFunction(TEXT("ReadGear")));
        REQUIRE_DOCK(Registry->RegisterProvider(Gear) && Registry->HasExtension(TEXT("dock_gear")));
        REQUIRE_DOCK(!Registry->RegisterProvider(NewObject<UDockExposureComponent>()));
        REQUIRE_DOCK(Registry->GetRegisteredExtensions().Num() == 1);
        const auto D = Registry->GetRegisteredExtensions()[0];
        REQUIRE_DOCK(D.Version == 1 && D.Capabilities.Num() == 1 && D.Capabilities[0] == TEXT("materials"));
        REQUIRE_DOCK(D.Providers.Num() == 1 && D.Providers[0] == TEXT("dock.weathering"));
        REQUIRE_DOCK(!Registry->AdvanceExtensions(Dt));
        REQUIRE_DOCK(Gear->StageExposure(0, .1f, 0));
        Gear->DiscardExposure();
        REQUIRE_DOCK(!Registry->AdvanceExtensions(Dt));
        REQUIRE_DOCK(Gear->ReadGear().LastStep == -1);
        for (int32 I = 0; I < 300; ++I)
        {
            float Wet = I < 120 ? 1.f : 0.f;
#if WITH_CHANNEL_PROOF
            const auto Probe = I < 120 ? Mid - FVector(0., 0., 15.) : Dry;
            const auto Load = Flow->Pontoon(Probe, 10, FVector::ZeroVector, Probe);
            REQUIRE_DOCK(Load.bKnown && FMath::IsNearlyEqual(Load.ImmersedFraction, Wet));
            Wet = Load.ImmersedFraction;
            REQUIRE_DOCK(Flow->AdvanceFlow(I, Dt, Mid, {}, {}));
#endif
            REQUIRE_DOCK(Gear->StageExposure(I, Wet, 200.f));
            REQUIRE_DOCK(!Gear->StageExposure(I + 1, 0.f, 0.f));
            REQUIRE_DOCK(!Registry->AdvanceExtensions(.25f) && Gear->ReadGear().LastStep == I - 1);
            REQUIRE_DOCK(Registry->AdvanceExtensions(Dt));
            REQUIRE_DOCK(!Gear->StageExposure(I, Wet, 0.f) && !Registry->AdvanceExtensions(Dt));
            const auto Now = Gear->ReadGear();
            REQUIRE_DOCK(Now.LastStep == I);
            if (I % 30 == 29)
                UE_LOG(LogTemp, Display, TEXT("RACK SAMPLE %d %.7f %.7f %.7f %.7f"), I + 1, Now.Cotton, Now.Shell,
                       Now.CottonLoad, Now.ShellLoad);
        }
        const auto Drying = Gear->ReadGear();
        REQUIRE_DOCK(FMath::IsNearlyEqual(Drying.Cotton, .770268f, .00002f));
        REQUIRE_DOCK(FMath::IsNearlyEqual(Drying.Shell, .046864f, .00002f));
        REQUIRE_DOCK(Drying.CottonLoad > 1.59f && Drying.ShellLoad < 1.01f);
        Registry->ResetExtensions();
        REQUIRE_DOCK(Gear->ReadGear().LastStep == -1 && Gear->ReadGear().CottonLoad == 1);
        REQUIRE_DOCK(Gear->StageExposure(0, 1, 0) && Registry->AdvanceExtensions(Dt));
        REQUIRE_DOCK(Gear->ReadGear().Cotton > 0 && Registry->UnregisterProvider(Gear));
        REQUIRE_DOCK(!Registry->HasExtension(D.Id) && Gear->ReadGear().LastStep == -1);
        UE_LOG(LogTemp, Display, TEXT("GEAR PASS 300 steps, explicit registry, dry-down, reset"));
#endif
        UE_LOG(LogTemp, Display, TEXT("HARBOUR PASS %s stock=%s"), *World->GetPackage()->GetName(), *Version);
    }
};

#undef REQUIRE_DOCK
IMPLEMENT_PRIMARY_GAME_MODULE(FHarbourCheck, Tide, "Tide");
