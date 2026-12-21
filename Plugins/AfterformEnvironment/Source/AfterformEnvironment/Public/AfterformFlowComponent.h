#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "UObject/Interface.h"
#include "AfterformFlowComponent.generated.h"

UENUM(BlueprintType)
enum class EAfterformWaterDomain : uint8
{
    Unknown, // data not available; defer step
    Dry,     // known bank
    Column,  // surface and bed
    Volume   // flooded, no free surface
};

UENUM(BlueprintType)
enum class EAfterformWakes : uint8
{
    Off,
    Rings,
    Grid
};

/** World cm. Signed immersion is positive below the surface, and head in a sealed Volume. */
USTRUCT(BlueprintType)
struct AFTERFORMENVIRONMENT_API FAfterformWaterSample
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    EAfterformWaterDomain Domain = EAfterformWaterDomain::Unknown;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    FVector Point = FVector::ZeroVector;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    FVector Normal = FVector::UpVector;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    FVector VelocityCmS = FVector::ZeroVector;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    float ImmersionCm = 0;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    float DepthCm = 0;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    float Aeration = 0;
};

/** Game-owned source. Reads must not advance, mutate or recursively query the flow. */
UINTERFACE(BlueprintType, Blueprintable)
class AFTERFORMENVIRONMENT_API UAfterformWaterSource : public UInterface
{
    GENERATED_BODY()
};

class AFTERFORMENVIRONMENT_API IAfterformWaterSource
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, BlueprintNativeEvent, Category = "Afterform|Water")
    FAfterformWaterSample ReadAfterformWater(FVector WorldPoint, double Seconds) const;
};

/** Rebase close to the play area. CurrentCmS drives the built-in sea and transports wake history.
 * For an external source, set this to a representative transport velocity. It is not added to the sample. */
USTRUCT(BlueprintType)
struct AFTERFORMENVIRONMENT_API FAfterformFlowSetup
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    FVector Origin = FVector::ZeroVector;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    FVector GravityCmS2 = FVector(0, 0, -980.665);
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    FVector CurrentCmS = FVector::ZeroVector;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    float DensityKgM3 = 1000;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    float KinematicViscosityM2S = .000001f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    float MeanDepthCm = 800;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    EAfterformWakes Wakes = EAfterformWakes::Grid;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    int32 GridSide = 81;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    float PatchWidthCm = 480;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    float PropagationDepthCm = 32;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    float DampingPerSecond = 1.65f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    float FoamDecayPerSecond = 3.4f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    float MaxWakeCm = 8;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    float TeleportCm = 96;
};

USTRUCT(BlueprintType)
struct AFTERFORMENVIRONMENT_API FAfterformWaterMotion
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    FVector PreviousCm = FVector::ZeroVector;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    FVector CurrentCm = FVector::ZeroVector;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    FVector2D RadiiCm = FVector2D(10, 10);
};

USTRUCT(BlueprintType)
struct AFTERFORMENVIRONMENT_API FAfterformWaterImpact
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    FVector Point = FVector::ZeroVector;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    float Strength = 1;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Water")
    float RadiusCm = 12;
};

USTRUCT(BlueprintType)
struct AFTERFORMENVIRONMENT_API FAfterformWaterLoad
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Afterform|Water")
    FVector ForceN = FVector::ZeroVector;
    UPROPERTY(BlueprintReadOnly, Category = "Afterform|Water")
    FVector TorqueNm = FVector::ZeroVector;
    UPROPERTY(BlueprintReadOnly, Category = "Afterform|Water")
    float DisplacedM3 = 0;
    UPROPERTY(BlueprintReadOnly, Category = "Afterform|Water")
    float ImmersedFraction = 0;
    UPROPERTY(BlueprintReadOnly, Category = "Afterform|Water")
    float GaugePressurePa = 0;
    UPROPERTY(BlueprintReadOnly, Category = "Afterform|Water")
    bool bKnown = false;
};

/** Explicit-clock source + optional local wakes. No actor search, rendering or automatic force application. */
UCLASS(ClassGroup = (Afterform), meta = (BlueprintSpawnableComponent))
class AFTERFORMENVIRONMENT_API UAfterformFlowComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UAfterformFlowComponent();

    /** Null Source selects the built-in sea. An unsuccessful initialization preserves the previous state. */
    UFUNCTION(BlueprintCallable, Category = "Afterform|Water")
    bool InitializeFlow(const FAfterformFlowSetup& Setup, UObject* Source = nullptr);

    /** Built-in sea only. Amplitude, not crest-to-trough height. */
    UFUNCTION(BlueprintCallable, Category = "Afterform|Water")
    bool AddSwell(FVector Direction, float AmplitudeCm, float WavelengthCm, float PhaseRadians = 0);

    /** One increasing ID per fixed step, never one call per object. False means no step was committed. */
    UFUNCTION(BlueprintCallable, Category = "Afterform|Water", meta = (AutoCreateRefTerm = "Motions,Impacts"))
    bool AdvanceFlow(int64 StepId, float Seconds, FVector FocusCm,
                     const TArray<FAfterformWaterMotion>& Motions, const TArray<FAfterformWaterImpact>& Impacts);

    UFUNCTION(BlueprintPure, Category = "Afterform|Water")
    FAfterformWaterSample ReadWater(FVector WorldPoint, bool bIncludeWakes = true) const;

    /** Newtons, N m. Use point velocity including angular motion. Do not apply torque twice. */
    UFUNCTION(BlueprintPure, Category = "Afterform|Water")
    FAfterformWaterLoad Pontoon(FVector WorldPoint, float RadiusCm, FVector VelocityCmS, FVector CentreOfMassCm,
                                bool bIncludeWakes = false) const;

    UFUNCTION(BlueprintCallable, Category = "Afterform|Water")
    void ClearFlow();
    UFUNCTION(BlueprintPure, Category = "Afterform|Water")
    bool WakeActive() const;
    UFUNCTION(BlueprintPure, Category = "Afterform|Water")
    double SimulationSeconds() const;

private:
    UPROPERTY(Transient)
    TObjectPtr<UObject> Provider;
    TSharedPtr<struct FAfterformFlowState> State;
    mutable bool bReading = false;
};
