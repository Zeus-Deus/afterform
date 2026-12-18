#include "CoreMinimal.h"
#include "Engine/World.h"
#include "Modules/ModuleManager.h"
#include "UObject/UObjectGlobals.h"
#include "UObject/Package.h"
#include "AfterformBudgetLibrary.h"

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
            UE_LOG(LogTemp, Error, TEXT("BUDGET FAIL line %d: %s"), __LINE__, TEXT(#Expr));                        \
            return;                                                                                                \
        }                                                                                                          \
    } while (false)
        auto* Budget = NewObject<UAfterformBudgetComponent>();
        VERIFY_LAYER(Budget && !Budget->PrimaryComponentTick.bCanEverTick
                     && Budget->FindFunction(TEXT("PlanFrame")));
        TArray<FAfterformSubject> Actors;
        Actors.SetNum(5);
        Actors[0].Priority = 8;
        Actors[0].DistanceCm = 300;
        Actors[1].DistanceCm = 150;
        Actors[2].DistanceCm = 2500;
        Actors[3].DistanceCm = 4000;
        Actors[4].Features = 0;
        TArray<EAfterformQuality> Levels;
        using Q = EAfterformQuality;
        const int32 One = UAfterformBudgetLibrary::WorkCost(Q::Hero, 31);
        VERIFY_LAYER(One > 0 && UAfterformBudgetLibrary::AssignBudget(Actors, One, Levels) == One);
        VERIFY_LAYER(Levels.Num() == Actors.Num() && Levels[0] == Q::Hero && Levels[1] == Q::Dormant);
        const int32 Initial = Budget->PlanFrame(Actors, 2, -1, Levels);
        const int32 Reduced = Budget->PlanFrame(Actors, 2, 8, Levels);
        VERIFY_LAYER(Reduced > 0 && Reduced < Initial && Levels[0] > Levels[1]);
        int32 Recovered = 0;
        for (int32 I = 0; I < 112; ++I)
            Recovered = Budget->PlanFrame(Actors, 2, .29f, Levels);
        VERIFY_LAYER(Recovered >= Initial && Levels[0] == Q::Hero && Levels[2] == Q::Lite && Levels[3] == Q::Dormant
                     && Levels[4] == Q::Dormant);
        VERIFY_LAYER(Budget->PlanFrame(Actors, 0, 1.9f, Levels) == 0);
        for (auto L : Levels)
            VERIFY_LAYER(L == Q::Dormant);
        UE_LOG(LogTemp, Display, TEXT("BUDGET PASS %s work units %d -> %d -> %d"), *World->GetPackage()->GetName(),
               Initial, Reduced, Recovered);
#undef VERIFY_LAYER
    }
};
IMPLEMENT_PRIMARY_GAME_MODULE(FTideModule, Tide, "Tide");
