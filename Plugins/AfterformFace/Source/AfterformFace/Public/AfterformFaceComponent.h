#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "AfterformFaceComponent.generated.h"

class UAudioComponent;
class USkeletalMeshComponent;
class USoundWave;

// Mix freely. Each runs from 0 to 1.
USTRUCT(BlueprintType)
struct AFTERFORMFACE_API FAfterformMood
{
    GENERATED_BODY()
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0", ClampMax = "1"))
    float Joy = 0.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0", ClampMax = "1"))
    float Anger = 0.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0", ClampMax = "1"))
    float Sadness = 0.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0", ClampMax = "1"))
    float Fear = 0.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0", ClampMax = "1"))
    float Surprise = 0.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0", ClampMax = "1"))
    float Disgust = 0.f;
};

// Add this to a MetaHuman, or to a character whose face has the usual 52 expression shapes (jawOpen,
// eyeBlinkLeft ...).
// It speaks, looks, blinks and feels on top of whatever animation is playing.
UCLASS(ClassGroup = (Animation), meta = (BlueprintSpawnableComponent, DisplayName = "Afterform Face"))
class AFTERFORMFACE_API UAfterformFaceComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UAfterformFaceComponent();
    UAfterformFaceComponent(FVTableHelper& Helper);
    virtual ~UAfterformFaceComponent() override;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0", ClampMax = "1"))
    float Weight = 1.f;
    // Blends over about half a second when it changes.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FAfterformMood Mood;
    // The language of the words given to Speak: en, nl, fr, de, es, it, pt or pl. For any other, leave the
    // words out and the lips follow the sound.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FString Language = TEXT("en");
    // How much the face moves while speaking.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0", ClampMax = "2"))
    float Energy = 1.f;
    // Difference between the left and right side. 0 is a mask.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0", ClampMax = "2"))
    float Unevenness = 1.f;

    // Whom this character is with. Empty means the player's camera.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Eyes")
    TObjectPtr<AActor> Listener;
    // 1 keeps the eyes on the listener, 0 lets them wander.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Eyes",
              meta = (ClampMin = "0", ClampMax = "1"))
    float Attention = 1.f;
    // Farther away than this in cm, nobody is looked at.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Eyes", meta = (ClampMin = "0"))
    float NoticeDistance = 600.f;
    // Turn the head bone too. Switch it off if your animation aims the head.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Eyes")
    bool bMoveHead = true;

    // Beyond Near only the jaw, lips and lids move. Beyond Far the face rests and costs almost nothing.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Cost", meta = (ClampMin = "0"))
    float NearDistance = 800.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Cost", meta = (ClampMin = "0"))
    float FarDistance = 2500.f;

    // Strength of single shapes, for a face whose brows or lids move too little or too much.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Rig")
    TMap<FName, float> Gain;
    // Only for shapes that are named differently: jawOpen -> the name on your mesh.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Rig")
    TMap<FName, FName> Rename;
    // Degrees to turn, for a mesh without eye bones that does not look where the actor's arrow points.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Rig")
    float FrontYaw = 0.f;
    // Found automatically when empty.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Rig")
    FName HeadBone;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Rig")
    FName LeftEyeBone;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Rig")
    FName RightEyeBone;

    // Done for you at BeginPlay with the owner's mesh that has the most of the shapes.
    UFUNCTION(BlueprintCallable, Category = "Afterform")
    bool BindMesh(USkeletalMeshComponent* Target);
    // What is missing, in words. Empty when all is well.
    UFUNCTION(BlueprintPure, Category = "Afterform")
    FString GetProblem() const { return Problem; }

    // Play a recording and speak it. With the words the lips close at the right moment; without them
    // the sound alone decides. The sound starts a moment later, once it has been listened to.
    UFUNCTION(BlueprintCallable, Category = "Afterform")
    void Speak(USoundWave* Sound, const FString& Words = TEXT(""));
    // The same for speech that was made while playing, such as a generated voice. Mono, -1 to 1.
    UFUNCTION(BlueprintCallable, Category = "Afterform")
    void SpeakSamples(const TArray<float>& Samples, int32 SampleRate, const FString& Words = TEXT(""));
    // Live sound that is already playing elsewhere, piece by piece: a microphone or a voice chat.
    UFUNCTION(BlueprintCallable, Category = "Afterform")
    void Hear(const TArray<float>& Samples, int32 SampleRate);
    UFUNCTION(BlueprintCallable, Category = "Afterform")
    void StopSpeaking();
    UFUNCTION(BlueprintPure, Category = "Afterform")
    bool IsSpeaking() const { return bSpeaking; }
    // True once the sound itself has started.
    UFUNCTION(BlueprintPure, Category = "Afterform")
    bool IsLineRunning() const;

    // Look at something for a moment, then back.
    UFUNCTION(BlueprintCallable, Category = "Afterform")
    void Glance(FVector WorldLocation, float Seconds = .8f);
    // Startle, for a bang or a push.
    UFUNCTION(BlueprintCallable, Category = "Afterform")
    void Flinch(float Strength = 1.f);

    // For your own animation blueprint: the current value of a shape, by its usual name.
    UFUNCTION(BlueprintPure, Category = "Afterform")
    float GetShape(FName Shape) const;

    virtual void TickComponent(float Delta, ELevelTick TickType, FActorComponentTickFunction* TickFn) override;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void OnUnregister() override;

private:
    struct FState;
    bool FindFace();
    void Release();
    void Link();
    void Unlink();
    void OnPose(TWeakObjectPtr<USkeletalMeshComponent> Posed);
    void Begin(TArray<float>&& Mono, int32 SampleRate, const FString& Words, USoundWave* Sound);
    FVector2f AimAt(const FVector& World) const;
    FVector EyePoint() const;
    TUniquePtr<FState> State;
    UPROPERTY(Transient)
    TObjectPtr<USkeletalMeshComponent> Mesh;
    UPROPERTY(Transient)
    TObjectPtr<UAudioComponent> Voice;
    TWeakObjectPtr<UObject> BoundAsset;
    FString Problem;
    bool bSpeaking = false;
    float Wait = 0.f;
    int32 Looked = 0;
};
