#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Engine/EngineTypes.h"
#include "AfterformBody.h"
#include "AfterformMotionComponent.generated.h"

class USkeletalMeshComponent;

// Add this to a character that already moves. It plants the feet and carries the body, on top of
// whatever animation is playing. The game keeps deciding where the character goes.
UCLASS(ClassGroup = (Animation), meta = (BlueprintSpawnableComponent, DisplayName = "Afterform Motion"))
class AFTERFORMMOTION_API UAfterformMotionComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UAfterformMotionComponent();

    // 0 leaves the animation alone. Changes take effect at once, so blend it yourself if you animate it.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0", ClampMax = "1"))
    float Weight = 1.f;
    // Lower this when the animation should keep the arms, e.g. to carry something, or when the sleeves
    // and the coat are one piece.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0", ClampMax = "1"))
    float Arms = 1.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0", ClampMax = "1"))
    float UpperBody = 1.f;
    // Faster than this in cm/s is a run, and the animation takes over.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "1"))
    float MaxWalkSpeed = 200.f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Afterform|Walk")
    EAfterformWalk Walk = EAfterformWalk::Natural;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Walk", meta = (ClampMin = "0", ClampMax = "2"))
    float ArmSwing = 1.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Walk", meta = (ClampMin = "0", ClampMax = "2"))
    float HipSway = 1.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Walk", meta = (ClampMin = "0", ClampMax = "2"))
    float Bounce = 1.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Walk", meta = (ClampMin = "0.6", ClampMax = "1.3"))
    float StepLength = 1.f;
    // Distance between the feet. 1 is as wide as the hip joints.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Walk", meta = (ClampMin = "0.2", ClampMax = "1.8"))
    float StepWidth = .72f;

    // Trace for the floor under each step, so feet meet stairs and slopes.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Ground")
    bool bFindGround = true;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Ground")
    TEnumAsByte<ECollisionChannel> GroundChannel = ECC_Visibility;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Ground", meta = (ClampMin = "0"))
    float StepHeight = 45.f;

    // Only needed when the names are unusual. Empty names are found automatically.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Body")
    FAfterformBones Bones;
    // Shoe length in cm behind and in front of the ankle. Zero estimates it from the skeleton.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Body", meta = (ClampMin = "0"))
    float HeelCm = 0.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Body", meta = (ClampMin = "0"))
    float ToeCm = 0.f;
    // How far the body reaches around each hip joint in cm, so the hands swing past wide hips instead of
    // through them. Zero reads it from the thighs in the physics asset. Negative leaves the arms alone.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Body")
    float HipCm = 0.f;

    // Done for you at BeginPlay with the owner's first skeletal mesh. False if a bone is missing.
    UFUNCTION(BlueprintCallable, Category = "Afterform")
    bool BindMesh(USkeletalMeshComponent* Target);
    UFUNCTION(BlueprintPure, Category = "Afterform")
    bool IsBound() const { return Body.IsBound(); }
    // Why BindMesh failed, in words. Empty when all is well.
    UFUNCTION(BlueprintPure, Category = "Afterform")
    FString GetProblem() const { return Problem; }
    UFUNCTION(BlueprintCallable, Category = "Afterform")
    void SetWalk(EAfterformWalk NewWalk, float BlendSeconds = .6f);
    // A good Max Walk Speed for this walk and these legs, in cm/s.
    UFUNCTION(BlueprintPure, Category = "Afterform")
    float GetNaturalSpeed(EAfterformWalk Which) const { return Body.NaturalSpeed(Which); }
    // Zero beats per minute keeps the speed the dance was learned at.
    UFUNCTION(BlueprintCallable, Category = "Afterform")
    void Dance(EAfterformDance Which, float BeatsPerMinute = 0.f, bool bMirror = false);
    UFUNCTION(BlueprintCallable, Category = "Afterform")
    void StopDancing() { Body.Stop(); }
    // For footstep sounds and prints.
    UFUNCTION(BlueprintPure, Category = "Afterform")
    bool IsFootDown(bool bRight) const { return Body.IsBound() && Body.IsPlanted(bRight ? 1 : 0); }
    UFUNCTION(BlueprintPure, Category = "Afterform")
    FVector GetFootLocation(bool bRight) const { return Body.IsBound() ? Body.Ankle(bRight ? 1 : 0) : FVector::ZeroVector; }
    // How much of the solver shows right now: 0 while falling, running or switched off.
    UFUNCTION(BlueprintPure, Category = "Afterform")
    float GetActiveWeight() const { return Fade * FMath::Clamp(Weight, 0.f, 1.f); }

    virtual void TickComponent(float Delta, ELevelTick TickType, FActorComponentTickFunction* TickFn) override;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
    void Release();
    void OnPose();
    double Ground(const FVector& From) const;
    FAfterformBody Body;
    UPROPERTY(Transient)
    TObjectPtr<USkeletalMeshComponent> Mesh;
    TWeakObjectPtr<UObject> BoundAsset;
    TWeakObjectPtr<UPrimitiveComponent> Base;
    FTransform BaseWas;
    FDelegateHandle Finalized;
    FString Problem;
    double BoundScale = 0.;
    FVector Was = FVector::ZeroVector;
    float Speed = 0.f, Fade = 0.f;
    bool bFresh = true;
};
