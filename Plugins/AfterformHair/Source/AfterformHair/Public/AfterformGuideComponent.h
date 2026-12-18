#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "AfterformBudgetLibrary.h"
#include "AFGuides.h"
#include "AfterformGuideComponent.generated.h"

// Feed authored world-space rest curves, read back a much denser render path.
// This component never ticks by itself and has no Groom/renderer dependency.
UCLASS(ClassGroup = (Afterform), meta = (BlueprintSpawnableComponent))
class AFTERFORMHAIR_API UAfterformGuideComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Hair")
    EAfterformQuality Quality = EAfterformQuality::Hero;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Hair")
    float Wetness = 0.f;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Hair")
    float Immersion = 0.f;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Hair")
    float Stiffness = 59.f;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Hair")
    FVector WindAcceleration = FVector::ZeroVector;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Hair")
    int32 GuidesPerClump = 0;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Hair")
    TArray<FAfterformCollider> Contacts;
    UFUNCTION(BlueprintCallable, Category = "Afterform|Hair")
    bool SetGuides(const TArray<FVector>& WorldCurves, int32 PointsPerGuide);
    UFUNCTION(BlueprintCallable, Category = "Afterform|Hair")
    bool AdvanceGuides(const TArray<FVector>& RestCurves, float Seconds);
    UFUNCTION(BlueprintPure, Category = "Afterform|Hair")
    FVector SampleGuide(int32 Guide, float Fraction) const;
    UFUNCTION(BlueprintCallable, Category = "Afterform|Hair")
    void ResetGuides();
    af::Bundle Bundle;

private:
    double Remainder = 0;
};
