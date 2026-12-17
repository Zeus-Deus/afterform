#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "AfterformAxisCheck.generated.h"

class USkeletalMesh;
UCLASS()
class UAfterformAxisCheck : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintPure, Category="Afterform|Validation")
    static FVector GetPeak(USkeletalMesh* Mesh, FName Prefix, int32 Axis);
};
