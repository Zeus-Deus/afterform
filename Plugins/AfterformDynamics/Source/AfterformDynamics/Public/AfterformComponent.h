#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "AfterformNeural.h"
#include "AfterformLoad.h"
#include "AfterformComponent.generated.h"

class USkeletalMeshComponent;
UENUM(BlueprintType)
enum class EAfterformRegion : uint8
{
    Chest,
    Hip,
    Leg,
    Arm,
    Belly
};

// Bone-local offset is in cm. The three morphs are unit displacements along the bind mesh axes.
USTRUCT(BlueprintType)
struct AFTERFORMDYNAMICS_API FAfterformBinding
{
    GENERATED_BODY()
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    EAfterformRegion Region = EAfterformRegion::Chest;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FName Bone;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FVector Offset = FVector::ZeroVector;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FName MorphPrefix;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0.01"))
    float MorphSpanCm = 4.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0", ClampMax = "1"))
    float Size = .5f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0", ClampMax = "1"))
    float Firmness = .5f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0", ClampMax = "1"))
    float Support = .22f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0", ClampMax = "1"))
    float Damping = .42f;
};

struct FAfterformSample
{
    FVector Position = FVector::ZeroVector;
    FQuat RestToWorld = FQuat::Identity;
    // Optional external drive in bind axes (cm/s^2).
    FVector ExternalAcceleration = FVector::ZeroVector;
};

UCLASS(ClassGroup = (Animation), meta = (BlueprintSpawnableComponent))
class AFTERFORMDYNAMICS_API UAfterformComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UAfterformComponent();
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    TArray<FAfterformBinding> Bindings;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    bool bSimulate = true;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    bool bNeural = true;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    bool bReadBones = true;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0.0", ClampMax = "1.5"))
    float Weight = 1.f;
    UFUNCTION(BlueprintCallable, Category = "Afterform")
    void BindMesh(USkeletalMeshComponent* Target);
    UFUNCTION(BlueprintCallable, Category = "Afterform")
    void ResetMotion();
    UFUNCTION(BlueprintPure, Category = "Afterform")
    FVector GetOffset(int32 RegionIndex) const;
    // Check an adapted mesh before play. The solver needs a bone and three painted morphs per binding.
    UFUNCTION(BlueprintPure, Category = "Afterform")
    bool ValidateBindings() const;
    // World-space change in animation velocity in cm/s, not a physical injury estimate.
    UFUNCTION(BlueprintCallable, Category = "Afterform|Contact")
    bool AddRegionImpulse(int32 RegionIndex, FVector DeltaVelocity);
    // Persistent world-space load in cm/s^2. Pass zero to release.
    UFUNCTION(BlueprintCallable, Category = "Afterform|Contact")
    bool SetRegionPressure(int32 RegionIndex, FVector Acceleration);
    UFUNCTION(BlueprintCallable, Category = "Afterform|Contact")
    void ClearRegionLoads();
    // For custom sampling or deterministic fixed-step animation. Input and output have the same ordering as
    // Bindings.
    void Advance(double Seconds, TConstArrayView<FAfterformSample> Inputs);
    void Apply();

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void TickComponent(float Delta, ELevelTick TickType, FActorComponentTickFunction* TickFn) override;

private:
    struct FState
    {
        afterform::Model Model;
        afterform::NeuralModel Learned;
        bool bLastNeural = true;
        FVector Previous = FVector::ZeroVector, Velocity = FVector::ZeroVector, Accel = FVector::ZeroVector,
                Delta = FVector::ZeroVector;
        double LastDt = 0.;
        int32 Frames = 0;
        FName Prefix, Axes[3];
    };
    UPROPERTY(Transient)
    TObjectPtr<USkeletalMeshComponent> Mesh;
    TArray<FState> State;
    TArray<afterform::RegionLoad> Loads;
};
