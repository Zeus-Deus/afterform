#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "AfterformFlowComponent.h"
#include "MillChannel.h"
#include "MillRaceSourceComponent.generated.h"

/** Read-only flow source between two surveyed cross-sections. No extension registry required. */
UCLASS(ClassGroup = (Harbour), meta = (BlueprintSpawnableComponent))
class MILLRACE_API UMillRaceSourceComponent final : public UActorComponent, public IAfterformWaterSource
{
    GENERATED_BODY()

public:
    UMillRaceSourceComponent();

    /** World positions are centres of the free surface at each section. Update between steps only. */
    UFUNCTION(BlueprintCallable, Category = "Mill Race")
    bool SetSurvey(FVector UpstreamCm, FVector DownstreamCm, float UpstreamHalfWidthCm, float DownstreamHalfWidthCm,
                   float UpstreamDepthCm, float DownstreamDepthCm, float DischargeM3S);

    virtual FAfterformWaterSample ReadAfterformWater_Implementation(FVector WorldPoint,
                                                                    double Seconds) const override;

private:
    mill::Channel Survey;
};
