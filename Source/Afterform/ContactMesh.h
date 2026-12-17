#pragma once
#include "CoreMinimal.h"
#include "StudioMotion.h"

class USkeletalMeshComponent;
struct FSurfaceHit
{
    int32 Tri = -1, Region = -1;
    FVector Bary = FVector::ZeroVector, Normal = FVector::ZeroVector, Point = FVector::ZeroVector;
    float Mobility = 0;
    bool Valid() const { return Tri >= 0; }
};

// A decimated, independently skinned contact mesh. The player touches the closest displayed surface,
// not an invisible hit sphere on a bone. Barycentric attachment follows both locomotion and slider changes.
struct FContactMesh
{
    struct FInfluences
    {
        uint8 Bone[4];
        float Weight[4];
    };
    struct FShape
    {
        FName Name;
        TArray<int32> Id;
        TArray<FVector3f> Offset;
    };
    struct FInfluence
    {
        float Weights[9] = {};
    };
    TArray<FVector3f> Ref, Posed, Buffer;
    TArray<FInfluences> Skin;
    TArray<FInfluence> Activity;
    TArray<FShape> Shapes;
    TArray<int32> Triangles;
    float SoleCm = 0.f;
    bool Load(const FString& Name);
    void Update(const FStudioMotion& Rig, const TArray<FVector>& Position, const TArray<FQuat>& Rotations,
                USkeletalMeshComponent* Mesh);
    FSurfaceHit Pick(const FVector& Origin, const FVector& Direction) const;
    void Follow(FSurfaceHit& Hit) const;
    FQuat SurfaceFrame(const FSurfaceHit& Hit) const;
};
