#pragma once
#include "CoreMinimal.h"
#include "AfterformFlowComponent.h"
#include "Tide.generated.h"

// Deliberately game-owned. No component inheritance, Engine Water, assets or extension registry.
UCLASS()
class UTideProvider : public UObject, public IAfterformWaterSource
{
    GENERATED_BODY()
public:
    float SpeedCmS = 90.f;
    virtual FAfterformWaterSample ReadAfterformWater_Implementation(FVector At, double Seconds) const override;
};
