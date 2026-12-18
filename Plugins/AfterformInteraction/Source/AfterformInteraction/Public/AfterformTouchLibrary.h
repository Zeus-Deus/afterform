#pragma once
#include "CoreMinimal.h"
#include "AfterformBudgetLibrary.h"
#include "AfterformTouchLibrary.generated.h"

UCLASS()
class AFTERFORMINTERACTION_API UAfterformTouchLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    // The returned capsules can also be replaced with tracked finger joints.
    UFUNCTION(BlueprintPure, Category = "Afterform|Touch")
    static TArray<FAfterformCollider> FingerContacts(FVector Centre, FVector Outward, FVector Across, float Spread);
    UFUNCTION(BlueprintPure, Category = "Afterform|Touch")
    static FVector PressureOffset(const TArray<FAfterformCollider>& Fingers, FVector Position, FVector Normal,
                                  float DepthCm);
};
