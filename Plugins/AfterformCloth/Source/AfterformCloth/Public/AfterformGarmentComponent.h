#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ProceduralMeshComponent.h"
#include "AfterformBudgetLibrary.h"
#include "AFPattern.h"
#include "AFFabric.h"
#include "AFDrawcord.h"
#include "AfterformTrimMesh.h"
#include "AfterformGarmentComponent.generated.h"

UENUM(BlueprintType)
enum class EAfterformClosure : uint8
{
    Zipper,
    Tie,
    Tear
};

UENUM(BlueprintType)
enum class EAfterformTextile : uint8
{
    Cotton,
    Shell
};

// A loose surface is distinct from its wearer. Accepts an AFW1 mesh, never depends
// on a particular rig or on the sample game. A caller may instead drive explicit
// world-space matrices and the fixed clock via Pose() / Cloth.advance() / Present().
UCLASS(ClassGroup = (Afterform), meta = (BlueprintSpawnableComponent))
class AFTERFORMCLOTH_API UAfterformGarmentComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UAfterformGarmentComponent();
    // Filename stem in Content/Motion. Stage that directory as UFS in packaged games.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric")
    FString PatternName;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric")
    TObjectPtr<UMaterialInterface> Material;
    // Optional second section with the same UVs and vertex moisture, for layered material passes.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric")
    TObjectPtr<UMaterialInterface> Overlay;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric")
    EAfterformClosure Closure = EAfterformClosure::Zipper;
    // Use SetQualityLevel at runtime. Dormant still skins the surface; EnableMotion(false) hides it.
    UPROPERTY(BlueprintReadOnly, EditAnywhere, Category = "Afterform|Fabric")
    EAfterformQuality Quality = EAfterformQuality::Hero;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric")
    bool bAutoBind = true;
    // Use only when driving Pose, Cloth.advance and Present from a custom C++ clock.
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Afterform|Fabric")
    bool bManualClock = false;
    // Optional procedural trim. Leave FastenerMaterial empty for custom meshes/visuals.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Fasteners")
    TObjectPtr<UMaterialInterface> FastenerMaterial;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Fasteners")
    TObjectPtr<UMaterialInterface> CordMaterial;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Fasteners")
    TObjectPtr<UMaterialInterface> TapeMaterial;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Fasteners", meta = (ClampMin = "0"))
    int32 TieRow = 4;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Fasteners",
              meta = (ClampMin = "0.5", ClampMax = "40.0"))
    float ReleaseTravelCm = 12.f;
    // Optional tailoring tension. Zero gives pure drape; not a prescribed opening distance.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Afterform|Fasteners",
              meta = (ClampMin = "0", ClampMax = "30"))
    float OpeningAllowanceCm = 4.5f;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric")
    EAfterformTextile Textile = EAfterformTextile::Cotton;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric",
              meta = (ClampMin = "0.0", ClampMax = "1.0"))
    float Moisture = 0;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric")
    bool bUseWaterline = false;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric")
    float WaterlineCm = 0;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric")
    float AirSpeedCmS = 0;
    UPROPERTY(BlueprintReadOnly, Transient, Category = "Afterform|Fabric")
    float MeanMoisture = 0;
    // One-sided contacts for tools/fingers. Do not duplicate these in Contacts.
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric")
    TArray<FAfterformCollider> PressurePads;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric")
    FVector PadOutward = FVector::ForwardVector;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric",
              meta = (ClampMin = "0.0", ClampMax = "20.0"))
    float PadDepthCm = 4.75f;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric")
    float BreakDistanceCm = 4.5f;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric")
    FVector WindAcceleration = FVector::ZeroVector;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category = "Afterform|Fabric")
    TArray<FAfterformCollider> Contacts;
    UPROPERTY(BlueprintReadOnly, Transient, Category = "Afterform|Fabric")
    TObjectPtr<UProceduralMeshComponent> Surface;
    UFUNCTION(BlueprintCallable, Category = "Afterform|Fabric")
    bool Fit(USkeletalMeshComponent* Wearer, const FString& Name, UMaterialInterface* SurfaceMaterial);
    UFUNCTION(BlueprintCallable, Category = "Afterform|Fabric")
    void EnableMotion(bool Enabled);
    // In waterline mode each point has its own film; lifted cloth continues to drain above the surface.
    UFUNCTION(BlueprintCallable, Category = "Afterform|Fabric")
    void SetWaterline(float WorldHeightCm);
    UFUNCTION(BlueprintCallable, Category = "Afterform|Fabric")
    void SetUniformMoisture(float Amount);
    UFUNCTION(BlueprintCallable, Category = "Afterform|Fabric")
    void SetQualityLevel(EAfterformQuality Level);
    UFUNCTION(BlueprintCallable, Category = "Afterform|Fabric")
    void ResetSeam(EAfterformClosure Type);
    UFUNCTION(BlueprintCallable, Category = "Afterform|Fabric")
    void SetZipOpen(float Fraction);
    UFUNCTION(BlueprintCallable, Category = "Afterform|Fabric")
    void PullTie(float ExtensionCm);
    // Move along a curved path; world-space closest point on the live seam.
    UFUNCTION(BlueprintCallable, Category = "Afterform|Fasteners")
    bool MoveZipTo(FVector WorldPoint);
    UFUNCTION(BlueprintPure, Category = "Afterform|Fasteners")
    bool ZipLocation(FVector& WorldPoint) const;
    UFUNCTION(BlueprintPure, Category = "Afterform|Fasteners")
    bool GetCordPoints(bool SideB, TArray<FVector>& PositionsCm) const;
    UFUNCTION(BlueprintCallable, Category = "Afterform|Fasteners")
    bool HoldCordEnd(bool SideB, FVector WorldTarget);
    UFUNCTION(BlueprintCallable, Category = "Afterform|Fasteners")
    void ReleaseCordEnd();
    // Point on either side of the cloth in world centimetres, for artist-supplied tabs or eyelets.
    UFUNCTION(BlueprintPure, Category = "Afterform|Fabric")
    bool SeamPoint(int32 Row, bool SideB, FVector& Position, bool& Closed) const;
    // Tension the first intact seam pair at or after StartRow. Keep holding until ReleaseVertex.
    UFUNCTION(BlueprintCallable, Category = "Afterform|Fabric")
    bool PullSeam(int32 StartRow, FVector WorldAxis, float SpanCm);
    UFUNCTION(BlueprintPure, Category = "Afterform|Fabric")
    int32 ClosedStitches() const;
    UFUNCTION(BlueprintPure, Category = "Afterform|Fabric")
    FVector RegionResponse(int32 Region) const;
    UFUNCTION(BlueprintCallable, Category = "Afterform|Fabric")
    int32 PickFabric(FVector Eye, FVector Ray) const;
    UFUNCTION(BlueprintCallable, Category = "Afterform|Fabric")
    bool HoldVertex(int32 Vertex, FVector WorldTarget, float Strength = 1.f);
    UFUNCTION(BlueprintCallable, Category = "Afterform|Fabric")
    void ReleaseVertex();
    const af::Pattern& Source() const { return Pattern; }
    af::Weave Cloth;
    af::Placket Placket;
    af::Drawcord Cords;
    void RebaseCords();
    void AdvanceCords(const af::Step& Step, const af::Point* BothTargets = nullptr);
    af::Point FastenerPoint() const;
    // Optional manual-clock test grip marker. It never writes solver results.
    int32 MarkedStitch = -1;
    float LoopTravel = 0;
    af::Grab Grip;
    void Pose(TConstArrayView<FTransform3f> RestToWorld);
    void Present();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void TickComponent(float Dt, ELevelTick TickType, FActorComponentTickFunction* TickFn) override;

private:
    UPROPERTY(Transient)
    TObjectPtr<USkeletalMeshComponent> Driver;
    UPROPERTY(Transient)
    TObjectPtr<USkeletalMesh> BoundMesh;
    af::Pattern Pattern;
    std::vector<af::WaterState> Film;
    TArray<int32> JointIds, Triangles, Owners;
    TArray<FVector> SmoothNormals;
    TArray<FTransform3f> InverseReference, Palette;
    TArray<FVector> Positions, Normals;
    TArray<FVector2D> Coordinates;
    TArray<FProcMeshTangent> Tangents;
    TArray<FColor> Colors;
    int32 TearRow = -1;
    float TearSpan = 0;
    af::Point TearAxis{};
    double Remainder = 0;
    bool bRebuild = true, bOverlayDirty = true;
    FAfterformTrimMesh Trim;
    bool bHadTrim = false;
    // Preserve the last fixed sample while picking, trim and rendering use the display pose.
    std::vector<af::Point> SolvedPoints;
    std::array<af::Point, af::Cord::Count> SolvedTails[2];
    void PresentTrim();
    void Follow();
    void SnapToWearer();
    void PresentBetweenSteps();
};
