#pragma once
#include "CoreMinimal.h"
#include "AFDrape.h"
#include "AFWeave.h"
#include "AfterformLoad.h"
#include "AfterformModal.h"
#include "AfterformModel.h"
#include "UObject/WeakObjectPtr.h"

class ALabPawn;
class APlayerController;
class UPrimitiveComponent;
class UProceduralMeshComponent;
struct FMinimalViewInfo;

// A cowl dress on a plain mannequin. The player leans the body and pulls the skirt; the same
// dress runs on either cloth solver. It belongs to the sample, not to a plugin.
struct FCowlStudy
{
    explicit FCowlStudy(ALabPawn& InLab) : Lab(InLab) {}
    ~FCowlStudy();
    bool Start();
    bool Command(const FString& Name, const FString& Target);
    void Action(int32 Id);
    void Input(APlayerController* PC);
    void Tick(float RealDt);
    void Camera(FMinimalViewInfo& V, float Aspect) const;
    FString Status() const;
    FString Readout() const;
    ALabPawn& Lab;
    bool bFree = true, bLoad = false, bPaused = false, bMoving = true, bHud = true, bExit = false;
    int32 View = 0;

private:
    using Mat = std::array<double, 9>;
    struct FJoint
    {
        int32 Parent = -1;
        FString Name;
        FVector3d Head;
    };
    struct FWeight
    {
        int32 Bone[4];
        float Amount[4];
    };
    struct FGrip
    {
        unsigned Point;
        int32 Face;
        std::array<float, 3> Weight;
    };
    struct FTie
    {
        af::Point Local, Rest;
        af::Skin::Hit Hit;
    };
    bool Load();
    bool Dress();
    void Pose(float Seconds);
    void SkinBody();
    void Hold();
    void Step();
    void StepOld();
    void Pull(int32 Id, const FVector& Target);
    void LetGo();
    void Draw();
    void Cords();
    void Smoothing(bool bOn);
    int32 OldMethod = -1;
    float OldScale = 100;
    int32 Bone(const TCHAR* Name) const;
    static af::Point Along(const Mat& R, af::Point P, bool Inverse = false);
    TArray<FJoint> Joints;
    TArray<FVector3f> Rest;
    TArray<FWeight> Weights;
    TArray<int32> BodyFaces, SkinIds;
    std::vector<unsigned> SkinFaces, ClothFaces;
    std::vector<af::Point> Cloth, SkinPoints, Offset;
    std::vector<float> Mass, Pin, Fade;
    std::vector<af::Drape::Link> Links;
    TArray<float> Tight;
    TArray<FGrip> Seams[2];
    TArray<int32> Neck, Side;
    afterform::ModalBasis Basis;
    afterform::ModalBody Tissue;
    FVector3d Pivot;
    int32 Chest = 0, Apex[2] = {};
    TArray<Mat> Turn;
    TArray<FVector3d> Place;
    Mat LastTurn[2];
    FVector3d LastPlace[2];
    int32 History = 0;
    af::Skin Skin;
    af::Drape Free;
    af::Weave Old;
    TArray<FTie> Ties;
    afterform::Model Lumps[2];
    afterform::RegionLoad LumpLoad[2];
    af::Point Smooth[2];
    FVector Want = FVector::ZeroVector, At = FVector::ZeroVector, Rate = FVector::ZeroVector; // lean, side, twist
    double Clock = -2., Bank = 0.;
    int32 Steps = 0, Held = -1, Tug = 0;
    FVector HeldFrom = FVector::ZeroVector, HeldTo = FVector::ZeroVector;
    double HeldDepth = 0;
    float SolveMs = 0, SideMm = 0, NeckMm = 0, Orbit = 0, Rise = 0, LastX = 0, LastY = 0;
    float ShowOrbit = 0, ShowSpan = 142, ShowAim = 100;
    bool bDown = false, bRight = false, bDragBody = false;
    TWeakObjectPtr<UProceduralMeshComponent> BodyMesh, DressMesh, Set;
    TArray<TWeakObjectPtr<UPrimitiveComponent>> Props;
    TArray<TWeakObjectPtr<class USceneComponent>> Lamps;
    TArray<FVector> BodyV, BodyN, DressV, DressN, CordV, CordN;
    TArray<int32> CordFaces;
    TArray<FColor> Paint;
};
