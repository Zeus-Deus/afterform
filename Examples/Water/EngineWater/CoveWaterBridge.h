#pragma once
#include "CoreMinimal.h"
#include "AfterformFlowComponent.h"
#include "CoveWaterBridge.generated.h"

class UWaterBodyComponent;

/** Optional example, compiled by YOUR game. Replace the rectangle with the project's coverage mask. */
UCLASS(ClassGroup = (Water), meta = (BlueprintSpawnableComponent))
class UCoveWaterBridge : public UActorComponent, public IAfterformWaterSource
{
    GENERATED_BODY()
public:
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Water")
    TObjectPtr<UWaterBodyComponent> Body;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Water")
    FVector2D CentreXY = FVector2D::ZeroVector;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Water")
    FVector2D HalfExtentCm = FVector2D::ZeroVector;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Water")
    bool bIncludeEngineWaves = true;

    virtual FAfterformWaterSample ReadAfterformWater_Implementation(FVector WorldPoint,
                                                                    double Seconds) const override;
};
