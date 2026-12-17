#pragma once
#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "StudioMotion.generated.h"

struct FStudioFrame
{
    FVector Translation = FVector::ZeroVector;
    float Flight = 0.f;
    TArray<FQuat> Rotation;
    void Mix(const FStudioFrame& Other, double Alpha);
};
struct FStudioClip
{
    float Seconds = 1, StrideCm = 0;
    TArray<FStudioFrame> Frames;
    FStudioFrame Sample(double Phase, bool bLoop = true) const;
};
struct FBodyJoint
{
    FName Name;
    int32 Parent = INDEX_NONE;
    FVector Rest = FVector::ZeroVector;
    int32 MeshIndex = INDEX_NONE;
    FQuat RestOrientation = FQuat::Identity;
};
struct FStudioMotion
{
    TArray<FBodyJoint> Joints;
    FStudioClip Clips[4];
    struct FSupport
    {
        int32 Joint = -1;
        TArray<FVector3f> Points;
    };
    FSupport Ground[2][2];
    bool LoadGround(const FString& Name);
    float PlacementError(const FStudioFrame& Pose, bool Barefoot) const;
    bool Load(const FString& Name, USkeletalMesh* Mesh);
    int32 Index(FName Name) const
    {
        return Joints.IndexOfByPredicate([Name](const FBodyJoint& X) { return X.Name == Name; });
    }
    void Evaluate(const FStudioFrame& Pose, TArray<FTransform>& Local, TArray<FVector>& Position) const;
};

// Snapshot the current local-space pose in PreUpdate; no game object reads on the worker.
UCLASS(Transient)
class UStudioAnim : public UAnimInstance
{
    GENERATED_BODY()
public:
    TArray<FTransform> Transforms;

protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* P) override;
};
