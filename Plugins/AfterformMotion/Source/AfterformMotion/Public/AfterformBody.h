#pragma once
#include "CoreMinimal.h"
#include "AFDance.h"
#include "AFHand.h"
#include "BoneIndices.h"
#include "AfterformBody.generated.h"

struct FReferenceSkeleton;

// Leave a name empty to find it: Unreal mannequin, MetaHuman, Mixamo and similar names are known.
USTRUCT(BlueprintType)
struct AFTERFORMMOTION_API FAfterformSide
{
    GENERATED_BODY()
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FName Thigh;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FName Calf;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FName Foot;
    // Optional. With it the shoe bends at the ball of the foot.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FName Ball;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FName UpperArm;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FName LowerArm;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FName Hand;
};
USTRUCT(BlueprintType)
struct AFTERFORMMOTION_API FAfterformBones
{
    GENERATED_BODY()
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FName Pelvis;
    // The lowest spine bone, and the one the shoulders hang from.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FName Spine;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FName Chest;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FName Head;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FAfterformSide Left;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FAfterformSide Right;
};
UENUM(BlueprintType)
enum class EAfterformWalk : uint8
{
    // The solver's own walk, shaped only by the settings on the component.
    Natural,
    Neutral,
    Drunk,
    Old,
    Depressed,
    Proud,
    Angry,
    Zombie,
    Rushed,
    Heavyset,
    Strutting,
    HandsInPockets,
    LimpLeft,
    March,
    Tiptoe,
    Robot,
    Crouched,
    ArmsFolded,
    LeanBack,
    WiggleHips,
    SwingShoulders,
    OnPhoneLeft,
    Stiff,
    Monk,
    Heroic,
    Casual
};
UENUM(BlueprintType)
enum class EAfterformDance : uint8
{
    House,
    Salsa
};

// How much of the solver reaches the skeleton. The rest stays with the animation underneath.
struct FAfterformBlend
{
    float Weight = 1.f;     // everything
    float UpperBody = 1.f;  // spine, neck and head while walking
    float Arms = 1.f;       // arms and fingers while walking
    bool bAnimated = true;  // an animation plays underneath; it gets the upper body back when standing
};

// One character without an actor: bind a skeleton, advance once per step, then pose its bones.
// UAfterformMotionComponent does this for you.
class AFTERFORMMOTION_API FAfterformBody
{
public:
    // Scale is the mesh component's uniform scale. Heel and toe are centimetres behind and in front of
    // the ankle; zero estimates them. On failure Problem says which bone is missing.
    // Hip is how far the body reaches around each hip joint, in centimetres; the arms stay outside it.
    bool Bind(const FReferenceSkeleton& Skeleton, const FAfterformBones& Names, double Scale, float Heel, float Toe,
              FString& Problem, float Hip = 0.f);
    bool IsBound() const { return Order.Num() > 0; }
    void Unbind() { Order.Reset(); }
    // Stand here now, without walking there.
    void Place(const FVector& Floor, double Yaw, TFunctionRef<double(const FVector&)> Ground);
    // Ride along with a lift or a boat.
    void Carry(const FVector& By) { Origin += By; Last += By; }
    // Floor is the point under the character, yaw its heading in radians. Ground returns the floor
    // height at a world position, given the height to start from.
    void Advance(double Dt, const FVector& Floor, double Yaw, TFunctionRef<double(const FVector&)> Ground);
    // Component-space transforms in and out, in skeleton order. Live lists the bones the animation
    // refreshed; empty means all of them.
    void Pose(TArray<FTransform>& Bones, const FTransform& MeshToWorld, const FAfterformBlend& Blend,
              TConstArrayView<FBoneIndexType> Live = {});

    void Wear(EAfterformWalk Walk, float Seconds);
    void Play(EAfterformDance Dance, float BeatsPerMinute, bool bMirror);
    void Stop() { bDancing = false; }
    bool IsDancing() const { return bDancing; }
    // Speed the walk was recorded at, for this character's legs, in cm/s.
    float NaturalSpeed(EAfterformWalk Walk) const;
    // Direction the mesh faces in its own space, in radians.
    double Forward() const { return Front; }
    double LegLength() const { return IsBound() ? Gait.legLength() : 0.; }
    bool IsPlanted(int32 Side) const { return Gait.grounded(Side); }
    FVector Ankle(int32 Side) const;

    af::GaitStyle Style;
    uint32 Seed = 1; // two people with the same settings should not move alike
    af::Gait Gait;

private:
    enum class EPart : uint8
    {
        Other,
        Pelvis,
        Leg,
        Trunk,
        Arm,
        Finger
    };
    struct FBone
    {
        int32 Parent = INDEX_NONE;
        EPart Part = EPart::Other;
        // Trunk bones lie between two solved ones.
        const af::Limb* From = nullptr;
        const af::Limb* To = nullptr;
        float Between = 0.f;
        bool bBody = false; // the pelvis or anything below it
        FTransform Rest;              // bind pose, relative to the parent
        FQuat Turn = FQuat::Identity; // bind pose, in the mesh's own space
        FVector At = FVector::ZeroVector;
    };
    void Copy(const TArray<FTransform>& Bones);
    // Pointers into Gait and Hands, so a bound body stays where it is.
    FAfterformBody(const FAfterformBody&) = delete;
    FAfterformBody& operator=(const FAfterformBody&) = delete;

public:
    FAfterformBody() = default;

private:
    TArray<FBone> Order;
    TArray<FTransform> Clip;
    TArray<FQuat> Walk;
    af::RiggedHand Hands[2];
    bool bFingers[2] = {false, false};
    af::Persona Persona;
    af::Dancer Dancer;
    af::Manner Worn, Danced, Animated;
    FQuat Align = FQuat::Identity;
    FVector Origin = FVector::ZeroVector, Last = FVector::ZeroVector;
    double Front = 0., LastYaw = 0., Size = 1.;
    FVector Sole[2][2]; // heel and ball, relative to the foot bone
    int32 Feet[2] = {0, 0};
    int32 Hips = 0, Chest = 0, Head = 0, Shoulder[2] = {0, 0}, Elbow[2] = {0, 0}, Wrist[2] = {0, 0};
    float Busy = 0.f, Strength = 0.f, StrengthRate = 4.f, BlendRate = 4.f;
    bool bDancing = false, bStyled = false, bHasClip = false;
};
