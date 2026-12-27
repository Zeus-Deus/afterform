#include "CoreMinimal.h"
#include "Engine/World.h"
#include "HAL/PlatformTime.h"
#include "Modules/ModuleManager.h"
#include "UObject/Package.h"
#include "UObject/UObjectGlobals.h"
#include "AFPerformance.h"
#include "AfterformFaceComponent.h"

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
            UE_LOG(LogTemp, Error, TEXT("FACE FAIL line %d: %s"), __LINE__, TEXT(#Expr));                          \
            return;                                                                                                \
        }                                                                                                          \
    } while (false)
        auto* Component = NewObject<UAfterformFaceComponent>();
        for (const TCHAR* Call :
             {TEXT("Speak"), TEXT("SpeakSamples"), TEXT("Hear"), TEXT("Glance"), TEXT("Flinch")})
            VERIFY_LAYER(Component->FindFunction(Call));
        // Without a face every call is harmless and the reason is given in words.
        VERIFY_LAYER(!Component->BindMesh(nullptr) && !Component->GetProblem().IsEmpty());
        Component->Hear({0.f, .1f, 0.f}, 48000);
        Component->Glance(FVector(100., 0., 0.));
        Component->Speak(nullptr);
        Component->StopSpeaking();
        VERIFY_LAYER(!Component->IsSpeaking());

        // Ten minutes of one face, for its price and its limits.
        af::Performer Performer(5);
        af::Heard Quiet;
        int32 Blinks = 0;
        bool bShut = false;
        const double Start = FPlatformTime::Seconds();
        for (int32 Frame = 0; Frame < 36000; ++Frame)
        {
            Performer.advance(Quiet, 1.f / 60.f);
            for (float X : Performer.out.shape)
                VERIFY_LAYER(FMath::IsFinite(X) && X >= 0.f && X <= 1.f);
            const bool bNow = Performer.out[af::Shape::EyeBlinkL] > .8f;
            Blinks += bNow && !bShut;
            bShut = bNow;
        }
        const double Micro = (FPlatformTime::Seconds() - Start) * 1.e6 / 36000.;
        VERIFY_LAYER(Blinks > 80 && Blinks < 360);
        UE_LOG(LogTemp, Display, TEXT("FACE PASS %s blinks=%d cost=%.2fus"), *World->GetPackage()->GetName(),
               Blinks, Micro);
#undef VERIFY_LAYER
    }
};
IMPLEMENT_PRIMARY_GAME_MODULE(FTideModule, Tide, "Tide");
