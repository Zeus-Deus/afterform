#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ProceduralMeshComponent.h"
#include "AfterformBudgetLibrary.h"
#include "AFDrape.h"
#include "AFPattern.h"
#include "AfterformDrapeComponent.generated.h"

class USkeletalMeshComponent;
class USkeletalMesh;

// A capsule between two of the wearer's bones, such as a forearm that brushes past a skirt.
USTRUCT(BlueprintType)
struct AFTERFORMCLOTH_API FAfterformLimb
{
    GENERATED_BODY()
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FName From;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform")
    FName To;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0.1"))
    float RadiusCm = 4.f;
    // Carry on past the second bone by this much, for example to cover a hand beyond the wrist.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform", meta = (ClampMin = "0"))
    float ExtendCm = 0.f;
};

// Free-hanging cloth for any rigged character. Uses the same AFW1 garment files as Afterform
// Garment, but nothing pulls the cloth to its skinned shape: points painted into AF_Pin are
// carried by the rig, and the rest hangs from them and slides over the wearer's own mesh.
UCLASS(ClassGroup = (Afterform), meta = (BlueprintSpawnableComponent))
class AFTERFORMCLOTH_API UAfterformDrapeComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UAfterformDrapeComponent();

    // Filename stem in Content/Motion. Stage that directory as UFS in packaged games.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Drape")
    FString PatternName;
    // UV1 and the first half of UV2 hold how far each vertex moved this frame, in cm. Feed them to
    // Previous Frame Switch and World Position Offset to get clean motion blur. See M_Drape.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Drape")
    TObjectPtr<UMaterialInterface> Material;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Drape")
    bool bAutoBind = true;
    // Use only when calling Advance from your own clock.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Drape")
    bool bManualClock = false;
    // Speed of the cloth's own clock. Zero pauses it, for a pause menu or slow motion.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Drape",
              meta = (ClampMin = "0", ClampMax = "2"))
    float TimeScale = 1.f;
    UPROPERTY(BlueprintReadOnly, EditAnywhere, Category = "Afterform|Drape")
    EAfterformQuality Quality = EAfterformQuality::Hero;

    // Fabric. Weight is in grams per square metre: silk 60, cotton 150, denim 400.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric",
              meta = (ClampMin = "20", ClampMax = "1000"))
    float WeightGsm = 100.f;
    // 0 is limp silk, 1 is stiff canvas. Read when the garment is fitted.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric",
              meta = (ClampMin = "0", ClampMax = "1"))
    float Stiffness = .25f;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric",
              meta = (ClampMin = "0", ClampMax = "2"))
    float Friction = .5f;
    // Rubbing between threads, per second. Higher values settle ripples sooner and soften buckling
    // when the wearer lands or drops.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric",
              meta = (ClampMin = "0", ClampMax = "300"))
    float Damping = 60.f;
    // How strongly air holds the cloth back when it moves flat side first.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric",
              meta = (ClampMin = "0", ClampMax = "40"))
    float Billow = 12.f;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric",
              meta = (ClampMin = "0.05", ClampMax = "2"))
    float ThicknessCm = .3f;
    // How far folds stay from each other. Zero picks a distance that suits the garment's mesh.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric",
              meta = (ClampMin = "0", ClampMax = "5"))
    float FoldDistanceCm = 0.f;
    // Draw a rounded surface with four times the triangles. It changes nothing in the simulation.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric")
    bool bSmoothSurface = true;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric")
    FVector WindCmS = FVector::ZeroVector;

    // Contact with the wearer. The mesh is thinned to this many triangles when the garment is fitted.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Contact",
              meta = (ClampMin = "500", ClampMax = "60000"))
    int32 BodyTriangles = 8000;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Contact", meta = (ClampMin = "0"))
    int32 BodyLOD = 0;
    // Skin moved mainly by these bones, or anything below them, is left out. Hands are a common choice.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Contact")
    TArray<FName> IgnoreBones;
    // Limbs that hang beside the garment. List the same bones in IgnoreBones. They push the cloth
    // from outside, once it has settled, so an arm can never start out caught under a skirt.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Contact")
    TArray<FAfterformLimb> Limbs;
    // Steps run at once when the garment is fitted or reset, so it starts out hanging.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Contact",
              meta = (ClampMin = "0", ClampMax = "120"))
    int32 SettleSteps = 30;
    // Extra world-space capsules, such as a hand, a chair or another character. At most 32.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Contact")
    TArray<FAfterformCollider> Contacts;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Contact")
    bool bFloor = false;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Contact", meta = (EditCondition = "bFloor"))
    float FloorCm = 0.f;
    // The wearer moving farther than this in one frame counts as a teleport and resets the cloth.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Contact", meta = (ClampMin = "10"))
    float TeleportCm = 150.f;

    UPROPERTY(BlueprintReadOnly, Transient, Category = "Afterform|Drape")
    TObjectPtr<UProceduralMeshComponent> Surface;
    // Time spent on the last step, including reading the wearer's pose, in milliseconds.
    UPROPERTY(BlueprintReadOnly, Transient, Category = "Afterform|Drape")
    float SolveMs = 0.f;

    // Fails without changing the current garment. The reason is written to the log.
    UFUNCTION(BlueprintCallable, Category = "Afterform|Drape")
    bool Fit(USkeletalMeshComponent* Wearer, const FString& Name, UMaterialInterface* SurfaceMaterial);
    UFUNCTION(BlueprintCallable, Category = "Afterform|Drape")
    void EnableMotion(bool bEnabled);
    // Dormant freezes the simulation and carries the cloth with the rig.
    UFUNCTION(BlueprintCallable, Category = "Afterform|Drape")
    void SetQualityLevel(EAfterformQuality Level);
    UFUNCTION(BlueprintCallable, Category = "Afterform|Drape")
    void ResetCloth();
    // One step of up to 0.05 s to the wearer's current pose, then redraw.
    UFUNCTION(BlueprintCallable, Category = "Afterform|Drape")
    void Advance(float Seconds);

    // Nearest cloth point under a world-space ray, or -1.
    UFUNCTION(BlueprintCallable, Category = "Afterform|Drape")
    int32 PickFabric(FVector Eye, FVector Ray) const;
    // Pinch the cloth around a point and carry it to Target until ReleaseVertex.
    UFUNCTION(BlueprintCallable, Category = "Afterform|Drape")
    bool HoldVertex(int32 Vertex, FVector WorldTarget, float RadiusCm = 2.5f);
    UFUNCTION(BlueprintCallable, Category = "Afterform|Drape")
    void ReleaseVertex();
    UFUNCTION(BlueprintPure, Category = "Afterform|Drape")
    FVector VertexLocation(int32 Vertex) const;

    const af::Drape& Solver() const { return Cloth; }
    int32 ContactTriangles() const { return int32(Body.faces.size() / 3); }

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void TickComponent(float Dt, ELevelTick TickType, FActorComponentTickFunction* TickFn) override;

private:
    struct FSkinPoint
    {
        FVector3f Rest;
        int32 Bone[4];
        float Weight[4];
    };
    // One morph target, reduced to the contact points it moves.
    struct FShape
    {
        FName Name;
        float Weight = 0;
        TArray<TPair<int32, FVector3f>> Moves;
    };
    struct FBodyMesh
    {
        TArray<FSkinPoint> Points;
        TArray<FShape> Shapes;
        std::vector<unsigned> Faces;
    };
    UPROPERTY(Transient)
    TObjectPtr<USkeletalMeshComponent> Driver;
    UPROPERTY(Transient)
    TObjectPtr<USkeletalMesh> BoundMesh;

    af::Drape Cloth;
    float Spacing = 0;
    af::Skin Body;
    af::ContactFrame Solids, SolidsBefore;
    TArray<FSkinPoint> ClothSkin, BodySkin;
    TArray<int32> Pins, Triangles, Owners;
    // Each drawn point is a blend of up to eight cloth points.
    struct FBlend
    {
        int32 Id[8];
        float Weight[8];
        int32 Count;
    };
    TArray<FBlend> Blends;
    std::vector<af::Point> Drawn;
    void Refine(const std::vector<unsigned>& Faces);
    // The wearer's shape before morph targets, and the contact point each pin sits on.
    TArray<FVector3f> BodyRest;
    TArray<int32> PinSkin;
    TArray<FShape> Shapes;
    TArray<FTransform3f> InverseReference, Palette;
    std::vector<af::Point> BodyNow, Guide;
    // The solver works near zero, in world axes, so large worlds keep their precision.
    FVector Origin = FVector::ZeroVector, LastPlace = FVector::ZeroVector;
    bool bRebuild = true, bCut = true;
    TArray<int32> Held;
    TArray<af::Point> HeldOffset;
    af::Point HeldAt{}, HeldGoal{};
    TArray<FVector> Positions, Earlier, Normals, Smooth;
    TArray<FVector2D> Coordinates, MovedXY, MovedZ;
    TArray<FProcMeshTangent> Tangents;

    bool ReadBody(const USkeletalMesh& Mesh, const FBox3f& Around, FBodyMesh& Out) const;
    void ReadPose();
    void ReadShapes();
    af::Point PinPoint(int32 Pin) const;
    void SkinPoints(const TArray<FSkinPoint>& From, std::vector<af::Point>& To) const;
    void Snap();
    af::DrapeStep Fabric(float Seconds) const;
    void Shift(const FVector& NewOrigin);
    af::ContactFrame ReadSolids() const;
    void Present();
    af::Point Local(const FVector& World) const;
};
