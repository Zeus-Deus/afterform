#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "AFWater.h"
#include "AfterformWaterComponent.generated.h"

UENUM(BlueprintType)
enum class EAfterformSurface : uint8
{
    Cotton,
    Shell,
    Hair,
    Skin
};

// Explicit-clock component: use the same time source as your animation or physics. No idle tick.
UCLASS(ClassGroup = (Afterform), meta = (BlueprintSpawnableComponent))
class AFTERFORMENVIRONMENT_API UAfterformWaterComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Water")
    float WaterlineCm = 0;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Water")
    FVector WindCmS = FVector::ZeroVector;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Water")
    FVector2D WakeCenter = FVector2D::ZeroVector;
    UFUNCTION(BlueprintCallable, Category = "Afterform|Water")
    void Impact(FVector WorldPoint, float Strength);
    // Pass previous and current world positions once per physics step and then AdvanceWaves once.
    UFUNCTION(BlueprintCallable, Category = "Afterform|Water")
    bool DisturbSurface(FVector Previous, FVector Current, FVector2D RadiiCm, float Seconds);
    UFUNCTION(BlueprintPure, Category = "Afterform|Water")
    float FoamAt(FVector WorldPoint) const;
    UFUNCTION(BlueprintCallable, Category = "Afterform|Water")
    void AdvanceWaves(float Seconds);
    UFUNCTION(BlueprintPure, Category = "Afterform|Water")
    float SurfaceAt(FVector WorldPoint) const;
    UFUNCTION(BlueprintPure, Category = "Afterform|Water")
    float UpdateMoisture(float Previous, FVector WorldPoint, EAfterformSurface Surface, float Seconds) const;
    UFUNCTION(BlueprintCallable, Category = "Afterform|Water")
    void ClearWaves() { Patch.Reset(); }

private:
    TUniquePtr<af::Wake> Patch;
};
