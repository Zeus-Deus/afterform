#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "AfterformExtension.h"
#include "DockExposure.h"
#include "DockExposureComponent.generated.h"

/** A game reaction, not calibrated textile measurements. Loads are ratios, not kilograms. */
USTRUCT(BlueprintType)
struct DOCKGEAR_API FDockGearReading
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Dock Gear")
    int64 LastStep = -1;
    UPROPERTY(BlueprintReadOnly, Category = "Dock Gear")
    float Cotton = 0;
    UPROPERTY(BlueprintReadOnly, Category = "Dock Gear")
    float Shell = 0;
    UPROPERTY(BlueprintReadOnly, Category = "Dock Gear")
    float CottonLoad = 1;
    UPROPERTY(BlueprintReadOnly, Category = "Dock Gear")
    float ShellLoad = 1;
};

/** Register one rack per world. Supply one observation before each registry step. */
UCLASS(ClassGroup = (Harbour), meta = (BlueprintSpawnableComponent))
class DOCKGEAR_API UDockExposureComponent final : public UActorComponent, public IAfterformExtensionProvider
{
    GENERATED_BODY()

public:
    UDockExposureComponent();

    /** Refuses duplicates and never overwrites a queued observation. */
    UFUNCTION(BlueprintCallable, Category = "Dock Gear")
    bool StageExposure(int64 StepId, float WetFraction, float AirSpeedCmS);

    /** Abandon pending input without changing the last committed output. */
    UFUNCTION(BlueprintCallable, Category = "Dock Gear")
    void DiscardExposure();

    UFUNCTION(BlueprintPure, Category = "Dock Gear")
    FDockGearReading ReadGear() const;

    virtual FAfterformExtensionDescriptor DescribeAfterformExtension_Implementation() const override;
    virtual bool CanAdvanceAfterformExtension_Implementation(float Seconds) const override;
    virtual void AdvanceAfterformExtension_Implementation(float Seconds) override;
    virtual void ResetAfterformExtension_Implementation() override;

private:
    dock::Exposure State;
};
