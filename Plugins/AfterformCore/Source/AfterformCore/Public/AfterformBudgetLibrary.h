#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Components/ActorComponent.h"
#include "AFGovernor.h"
#include "AfterformBudgetLibrary.generated.h"

UENUM(BlueprintType)
enum class EAfterformQuality : uint8
{
    Dormant,
    Lite,
    Balanced,
    Hero
};

USTRUCT(BlueprintType)
struct AFTERFORMCORE_API FAfterformSubject
{
    GENERATED_BODY()
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform")
    float DistanceCm = 0.f;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform")
    int32 Priority = 0;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform")
    EAfterformQuality Ceiling = EAfterformQuality::Hero;
    // Cloth 1, Guides 2, Water 4, Tissue 8, Touch 16. Zero is free and inactive.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform", meta = (ClampMin = "0", ClampMax = "31"))
    int32 Features = 31;
};

USTRUCT(BlueprintType)
struct AFTERFORMCORE_API FAfterformCollider
{
    GENERATED_BODY()
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform")
    FVector Start = FVector::ZeroVector;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform")
    FVector End = FVector::ZeroVector;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform")
    float RadiusCm = 2.f;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform")
    int32 Region = -1;
};

UCLASS()
class AFTERFORMCORE_API UAfterformBudgetLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintPure, Category = "Afterform|Budget")
    static EAfterformQuality ChooseQuality(float DistanceCm, EAfterformQuality Maximum);
    // Relative simulation work units, not wall time. Output remains in input order.
    UFUNCTION(BlueprintCallable, Category = "Afterform|Budget")
    static int32 AssignBudget(const TArray<FAfterformSubject>& Subjects, int32 WorkUnits,
                              TArray<EAfterformQuality>& Assigned);
    UFUNCTION(BlueprintPure, Category = "Afterform|Budget")
    static int32 WorkCost(EAfterformQuality Level, int32 Features);
};

// One stateful governor per group. No tick or global registry: the game owns when it samples cost.
UCLASS(ClassGroup = (Afterform), meta = (BlueprintSpawnableComponent))
class AFTERFORMCORE_API UAfterformBudgetComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UAfterformBudgetComponent();
    // Feed the previous aggregate dynamic cost, in ms, once per frame. A negative cost means unmeasured.
    UFUNCTION(BlueprintCallable, Category = "Afterform|Budget")
    int32 PlanFrame(const TArray<FAfterformSubject>& Subjects, float TargetMs, float PreviousCpuMs,
                    TArray<EAfterformQuality>& Assigned);
    UFUNCTION(BlueprintCallable, Category = "Afterform|Budget")
    void ResetBudget();

private:
    af::Governor Governor;
    std::vector<af::Request> Requests;
};
