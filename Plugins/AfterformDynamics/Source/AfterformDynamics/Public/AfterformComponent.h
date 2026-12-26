#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "AfterformNeural.h"
#include "AfterformFold.h"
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
    // Slow swing of heavy tissue, on top of the normal response. Zero keeps the original behaviour.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0", ClampMax = "1.5"))
    float Heavy = 0.f;
    // Second bone the tissue hangs on, e.g. the thigh for a seat bound to the pelvis. Optional.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Joint")
    FName LimbBone;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Joint",
              meta = (ClampMin = "0", ClampMax = "1"))
    float LimbShare = .35f;
    // Optional morphs: crease runs from -0.3 (opened out) to 1 (deep), stretch from 0 to 1 (limb raised).
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Joint")
    FName CreaseMorph;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Joint")
    FName StretchMorph;
};

struct FAfterformSample
{
    FVector Position = FVector::ZeroVector;
    FQuat RestToWorld = FQuat::Identity;
    // Optional external drive in bind axes (cm/s^2).
    FVector ExternalAcceleration = FVector::ZeroVector;
    // Limb direction in the anchor's bind axes; (0, 0, -1) is standing, zero means no limb.
    FVector Limb = FVector::ZeroVector;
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
    // Soft seat and upper thighs in one call, for a mesh prepared with Tools/Tissue/add_seat.py. Size and Heavy
    // are the settings to play with. Call it after BindMesh. False if a bone or morph is missing.
    UFUNCTION(BlueprintCallable, Category = "Afterform")
    bool AddSeat(float Size = .7f, float Heavy = .6f, FName Pelvis = TEXT("pelvis"), FName LeftThigh = TEXT("thigh_l"),
                 FName RightThigh = TEXT("thigh_r"));
    // Clothing that carries the same morph names moves with the skin.
    UFUNCTION(BlueprintCallable, Category = "Afterform")
    void AddFollower(USkeletalMeshComponent* Garment);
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
        afterform::Sway Sway;
        afterform::Fold Fold;
        bool bLastNeural = true;
        FVector Previous = FVector::ZeroVector, Velocity = FVector::ZeroVector, Accel = FVector::ZeroVector,
                Delta = FVector::ZeroVector;
        double LastDt = 0.;
        int32 Frames = 0;
        FName Prefix, Axes[3], Crease, Stretch;
    };
    void SetMorph(FName Name, float Value);
    void ClearMorphs(const FState& S);
    UPROPERTY(Transient)
    TArray<TObjectPtr<USkeletalMeshComponent>> Followers;
    UPROPERTY(Transient)
    TObjectPtr<USkeletalMeshComponent> Mesh;
    TArray<FState> State;
    TArray<afterform::RegionLoad> Loads;
};
