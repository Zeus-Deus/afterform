#include "CoreMinimal.h"
#include "Engine/World.h"
#include "Modules/ModuleManager.h"
#include "UObject/UObjectGlobals.h"
#include "UObject/Package.h"
#include "AfterformGuideComponent.h"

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
            UE_LOG(LogTemp, Error, TEXT("HAIR FAIL line %d: %s"), __LINE__, TEXT(#Expr));                          \
            return;                                                                                                \
        }                                                                                                          \
    } while (false)
        auto* Hair = NewObject<UAfterformGuideComponent>();
        VERIFY_LAYER(Hair && !Hair->PrimaryComponentTick.bCanEverTick);
        TArray<FVector> Pts;
        for (int32 J = 0; J < 3; ++J)
            for (int32 I = 0; I < 9; ++I)
                Pts.Add(FVector(J * 2, 0, 180. - I * 3));
        VERIFY_LAYER(!Hair->SetGuides(Pts, 7) && Hair->SetGuides(Pts, 9));
        VERIFY_LAYER(Hair->FindFunction(TEXT("SampleGuide")) && Hair->FindFunction(TEXT("AdvanceGuides")));
        Hair->Quality = EAfterformQuality::Lite;
        TArray<FVector> Rest = Pts;
        double MaxSlip = 0.;
        for (int32 Frame = 0; Frame < 240; ++Frame)
        {
            for (int32 K = 0; K < Pts.Num(); ++K)
                Rest[K] = Pts[K] + FVector(22. * FMath::Sin((Frame + 1) * .025), 0., 0.);
            VERIFY_LAYER(Hair->AdvanceGuides(Rest, 1.f / 240.f));
            for (int32 J = 0; J < 3; ++J)
                MaxSlip = FMath::Max(MaxSlip, FVector::Dist(Rest[9 * J], Hair->SampleGuide(J, 0.f)));
            VERIFY_LAYER(Hair->Bundle.work == uint64((Frame + 1) / 8));
        }
        UE_LOG(LogTemp, Display, TEXT("HAIR TRACE max attachment slip %.5f cm in 240 ticks"), MaxSlip);
        VERIFY_LAYER(MaxSlip < .001); // roots follow between fixed steps
        const double Lag = FVector::Dist(Hair->SampleGuide(1, 1.f), Rest[17]);
        VERIFY_LAYER(Lag > .1 && Lag < 50.);
        Hair->ResetGuides();
        VERIFY_LAYER(Hair->SampleGuide(1, 1.f).Equals(Rest[17], .001));
        VERIFY_LAYER(Hair->SampleGuide(-1, .5f).IsNearlyZero());
        Hair->WindAcceleration = FVector(NAN, 0, 0);
        VERIFY_LAYER(!Hair->AdvanceGuides(Rest, 1.f / 240.f));
        Hair->WindAcceleration = FVector::ZeroVector;
        // Moving the render root must not disable the solver's teleport detector.
        for (auto& V : Rest)
            V.X += 110.;
        VERIFY_LAYER(Hair->AdvanceGuides(Rest, 1.f / 30.f));
        VERIFY_LAYER(Hair->SampleGuide(1, 0.f).Equals(Rest[9], .001));
        VERIFY_LAYER(Hair->SampleGuide(1, 1.f).Equals(Rest[17], .001));
        VERIFY_LAYER(!Hair->SampleGuide(1, 1.f).ContainsNaN());
        VERIFY_LAYER(Hair->Bundle.work == 31);
        Hair->Quality = EAfterformQuality::Dormant;
        VERIFY_LAYER(!Hair->AdvanceGuides(Rest, .033f) && Hair->Bundle.work == 31);
        UE_LOG(LogTemp, Display, TEXT("HAIR PASS %s slip=%.5fcm lag=%.3fcm steps=%llu"),
               *World->GetPackage()->GetName(), MaxSlip, Lag, Hair->Bundle.work);
#undef VERIFY_LAYER
    }
};
IMPLEMENT_PRIMARY_GAME_MODULE(FTideModule, Tide, "Tide");
