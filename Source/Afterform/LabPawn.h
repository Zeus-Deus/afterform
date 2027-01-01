#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/HUD.h"
#include "StudioMotion.h"
#include "AfterformComponent.h"
#include "AfterformContact.h"
#include "ContactMesh.h"
#include "ReturnWindow.h"
#include "LabPawn.generated.h"

UCLASS()
class ALabGameMode : public AGameModeBase
{
    GENERATED_BODY()
public:
    ALabGameMode();
};

struct FShapeSettings
{
    static constexpr int32 Count = 10;
    // Chest, abdomen, hips, arms, legs, shoulder breadth, tissue firmness, damping, support, response.
    float Knob[Count] = {.38f, .16f, .34f, .38f, .35f, .48f, .44f, .38f, .24f, .75f};
    FShapeSettings(bool bSecond = false);
};

// All dials are stored in [0,1]. The centre exactly reproduces the authored room.
struct FRoomLightEdit
{
    static constexpr int32 Count = 7;
    float Dial[Count] = {.5f, .5f, .5f, .5f, .5f, .5f, .5f};
    float Yaw() const { return (Dial[0] - .5f) * 360.f; }
    float Pitch() const { return (Dial[1] - .5f) * 48.f; }
    float Key() const { return 2.f * Dial[2]; }
    float Fill() const { return 2.f * Dial[3]; }
    float Rim() const { return 2.f * Dial[4]; }
    float Warmth() const { return 2.f * Dial[5] - 1.f; }
    float Exposure() const { return 2.4f * (Dial[6] - .5f); }
};

UCLASS()
class ALabPawn : public APawn
{
    GENERATED_BODY()
public:
    ALabPawn();
    virtual void BeginPlay() override;
    virtual void Tick(float Dt) override;
    virtual void CalcCamera(float Dt, FMinimalViewInfo& Out) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    UPROPERTY(VisibleAnywhere)
    TObjectPtr<USkeletalMeshComponent> Body;
    UPROPERTY(VisibleAnywhere)
    TObjectPtr<USkeletalMeshComponent> Control;
    // Interactive visual aid only. No collision, force source, or attachment to an athlete skeleton.
    UPROPERTY(VisibleAnywhere)
    TObjectPtr<USkeletalMeshComponent> Glove;
    bool bDisplayGlove = false, bGloveVisible = false;
    bool bClearSight = false;
    bool bClothDetail = true;
    int32 GloveFrames = 0;
    uint32 GloveTools = 0;
    void DrawGlove();
    bool GloveReady() const;
    UPROPERTY(VisibleAnywhere)
    TObjectPtr<UAfterformComponent> Tissue;
    UPROPERTY()
    TArray<TObjectPtr<USkeletalMesh>> Athletes;
    UPROPERTY()
    TArray<TObjectPtr<UMaterialInterface>> Outfits;
    UPROPERTY()
    TObjectPtr<UMaterialInstanceDynamic> ActiveCloth;
    UPROPERTY()
    TObjectPtr<UMaterialInstanceDynamic> ReferenceCloth;
    // One choice per athlete and kit. This never changes the movement inputs.
    int32 Moisture = 0;
    // Append new slots after both athletes' legacy fours. Preserve saved bit indices.
    static int32 KitCount(int32 Who) { return Who == 0 ? 5 : 4; }
    static int32 KitSlot(int32 Who, int32 Look) { return Who == 0 && Look == 4 ? 8 : Who * 4 + Look; }
    int32 FinishBit() const { return 1 << KitSlot(Athlete, Kits[Athlete]); }
    bool IsWet() const { return (Moisture & FinishBit()) != 0; }
    void ApplyFinish();
    UPROPERTY()
    TArray<TObjectPtr<UStaticMesh>> RoomArt;
    UPROPERTY()
    TArray<TObjectPtr<UTextureCube>> Probes;
    UPROPERTY()
    TArray<TObjectPtr<AActor>> Track;
    UPROPERTY()
    TObjectPtr<UStaticMeshComponent> StageMesh;
    UPROPERTY()
    TObjectPtr<UMaterialInstanceDynamic> PoolSurface;
    UPROPERTY()
    TObjectPtr<class USkyLightComponent> Sky;
    UPROPERTY()
    TObjectPtr<class UDirectionalLightComponent> KeyLight;
    UPROPERTY()
    TArray<TObjectPtr<class URectLightComponent>> Reflectors;
    UPROPERTY()
    TArray<TObjectPtr<UStaticMeshComponent>> Patches;
    UPROPERTY()
    TArray<TObjectPtr<UMaterialInstanceDynamic>> Densities;
    UPROPERTY()
    TArray<TObjectPtr<UMaterialInstanceDynamic>> EyeLights;
    UPROPERTY()
    TArray<TObjectPtr<UStaticMesh>> CapMeshes;
    UPROPERTY()
    TArray<TObjectPtr<UStaticMeshComponent>> Caps;
    UPROPERTY()
    TArray<TObjectPtr<class UGroomComponent>> HairLayers;
    UPROPERTY()
    TArray<TObjectPtr<class UGroomAsset>> Styles;
    UPROPERTY()
    TArray<TObjectPtr<UMaterialInterface>> FibreMaterials;
    bool bFibreDetail = true, bStrandSupport = false;
    int32 StrandFrames = 0;
    uint32 CurveCounts[2] = {};
    // The optional demonstration owns no persistent player settings.
    TSharedPtr<struct FShoreLab> Shore;
    TSharedPtr<struct FShoalStudy> Shoal;
    // Free-hanging garment: 0 none, 1 skirt, 2 cape. Never saved with the profile.
    UPROPERTY(Transient) TObjectPtr<class UAfterformDrapeComponent> Drape;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> DrapeLook;
    int32 DrapeChoice = 0, DrapeWorn = 0, DrapeStage = 0;
    bool bDrapeWind = false, bDrapeGrid = false;
    double DrapeClock = 0;
    float DrapeWipe = 0;
    void ChooseDrape(int32 Which);
    void SyncDrape(float RealDt);
    // Scripted shots of the garments for fixed-step takes: -AFDrape=spin, run, wind or grid.
    FString DrapeShot;
    bool bDrapeShotReady = false;
    void FilmDrape();
    TSharedPtr<struct FCowlStudy> Cowl;
    UPROPERTY(Transient) TArray<TObjectPtr<UObject>> CowlObjects;
    bool OpenCowl();
    void CloseCowl(bool bReturnToLab = true);
    UPROPERTY(Transient) TArray<TObjectPtr<UObject>> ShoalObjects;
    bool OpenShoal(int32 View);
    bool CloseShoal(bool bReturnToLab = true);
    // Direct coast launches need no rigs, wardrobes, room probes or movement clips.
    bool PrepareLabAssets();
    void StartMovementLab();
    int32 LabAssets() const;
    bool bDeferredLab = false, bLightRoom = false; // Runtime only, never persisted.
    UPROPERTY(Transient) TArray<TObjectPtr<UObject>> ShoreObjects;
    bool OpenShore(int32 Mode);
    void CloseShore();
    void InitFibreLayer();
    void UpdateFibreLayer();
    int32 CapMask = 5; // racing on, practice off, independently per athlete
    int32 CapBit() const
    {
        const int32 Look = Kits[Athlete];
        if (Look < 2)
            return 0;
        return Look == 4 ? 16 : (1 << (Athlete * 2 + Look - 2));
    }
    bool HasCap() const
    {
        return (CapMask & CapBit()) != 0 && CapMeshes.IsValidIndex(Athlete) && CapMeshes[Athlete];
    }
    void UpdateCap();
    void InitSurfaceLight();
    void UpdateSurfaceLight(float Dt);
    bool bStaticPupil = false;
    bool bLensReference = false; // Matched optical control for offscreen captures only.
    bool bEffort = true, bEffortReady = false;
    bool bBrowMotion = true, bBrowReady = false;
    float BrowPeak = 0.f, BrowSplit = 0.f;
    float ExpressionPeak = 0.f;
    float PupilScale = 1.f;
    void BindOptics();
    int32 SoleSamples = 0;
    float SolePeak = 0, SoleFlight = 1;
    bool bGlint = true;
    int32 Stage = 0, LightingMask = 1;
    bool UseLumen() const { return !bLightRoom && (LightingMask & (1 << Stage)) != 0; }
    void CutView();
    static constexpr int32 LookCount = 4;
    int32 PhotoLook[4] = {};
    FRoomLightEdit LookBank[4][LookCount];
    FRoomLightEdit& CurrentLighting() { return LookBank[Stage][PhotoLook[Stage]]; }
    const FRoomLightEdit& CurrentLighting() const { return LookBank[Stage][PhotoLook[Stage]]; }
    FRoomLightEdit DefaultLighting(int32 Room, int32 Look) const;
    void SelectLook(int32 Index, bool User = true);
    const TCHAR* LookName() const;
    bool bLightPanel = false, bRelightDemo = false;
    void TrialRelight();
    void UpdateLights();
    void SetLightDial(int Index, float Value);
    void SaveStill();
    FString StillPath;
    double StillRequestedAt = 0.;
    uint32 StageSeen = 0;
    float MaxSupportError = 0;
    bool bMeasurePerformance = false;
    double LastMark = 0;
    TArray<double> Intervals;
    struct FObservation
    {
        double Time = 0, WalkPhase = 0;
        FVector Head = FVector::ZeroVector;
        int32 Who = 0, Kit = 0, Scene = 0, Motion = 0, Engine = 0, Tool = 0, Hit = -1;
        float PlaySpeed = 0, Surface = 0, Force = 0, Distance = 0, Shear = 0;
        int32 ContactId = 0, RepeatOf = 0, Triangle = -1;
        float DragSize = 0;
        float Grip = 0, Lid = 0, Breath = 0;
        bool Holding = false, Cap = false, Lumen = false;
        FRoomLightEdit Lighting;
        FShapeSettings Params;
        FVector3f Delta[9];
    };
    int32 ProfileChecks = 0, SweepErrors = 0;
    bool bProbe = false, bPair = false, TrialCorrect = false;
    float TrialPeak = 0, HandHistory = 0;
    FVector2D SweepPoint = FVector2D::ZeroVector;
    TArray<FObservation> History;
    int32 HistoryCount = 0, HistoryWrite = 0;
    void SampleHistory();
    bool SaveHistory(const FString& Path) const;
    void ExportTrace();
    void TrialPair(float PhaseTime);
    void TrialSweep();
    void TrialObservation();
    void TrialDepth();
    bool bDepth = false;
    bool bInspect = false, bFocused = false;
    bool bHeadshot = false;
    float PortraitBlend = 0.f, SavedPan = 0.f;
    void ToggleHeadshot();
    FVector EyePosition(double Side) const;
    int32 FocusCount = 0, PeakReadouts = 0, ViewBits = 0, LastRegion = INDEX_NONE;
    float LastPeak = 0, PeakByTool[5] = {}, FocusBlend = 0, RememberZoom = 1;
    FReturnWindow Rebound;
    int32 LastReturnMs = INDEX_NONE, RepeatOfMs = INDEX_NONE;
    TArray<int32> CapturedReturns;
    FVector FocusLocal = FVector::ZeroVector;
    void FocusSurface(bool Enable);
    void SetAngle(int32 NewView);
    bool bBindingsVerified = true;
    bool bLightDemo = false;
    void DisableGalleryLights();
    void InitRooms();
    void ChangeStage(int32 Index, bool User = true);
    FVector ClampCourse(FVector Point) const;
    FStudioMotion Library[2];
    FContactMesh Contact[2];
    TArray<FQuat> JointRotation;
    int32 Kits[2] = {0, 0};
    int32 HandMode = 0;
    float Force = .64f;
    FSurfaceHit Hovered, Held;
    FVector LoadVector = FVector::ZeroVector, Pressure = FVector::ZeroVector, VelocityLocal = FVector::ZeroVector,
            Gesture = FVector::ZeroVector;
    FVector2D OriginMouse = FVector2D::ZeroVector, ContactScreen = FVector2D::ZeroVector;
    FVector DragAtCameraMove = FVector::ZeroVector;
    bool bGrabCamera = false, bCalloutRight = false;
    bool bHolding = false, bShowHand = false, bPalmOver = false, bTouchDemo = false, bKitsDemo = false,
         bShapesTest = false;
    double ContactAge = 1000;
    bool bMeasureNormal = false;
    afterform::LocalContact SurfaceState;
    FVector Balance = FVector::ZeroVector, BalanceRate = FVector::ZeroVector;
    void BalancePose(FStudioFrame& Pose, double Dt);
    void SelectHand(int32 Tool);
    float PeakBalance = 0;
    int32 ContactCount = 0;
    uint32 ContactTypes = 0, ContactRegions = 0, ClothingSeen = 0;
    float MaxIndent = 0, MaxReleased = 0;
    float CurrentIndent = 0;
    float CurrentDrag = 0;
    float GripDepth = 0;
    void AdjustGrip(float Steps);
    void ChooseKit(int32 I, bool Fit = true);
    void ReleaseContact(bool Clear);
    void RefreshProxy();
    void UpdateHand(float Dt);
    void StartContact(bool FromTake = false);
    // One bounded input trace per athlete. Local vectors survive camera and pose changes;
    // no pixel coordinates are stored, and the original is not overwritten by repeating it.
    struct FContactInput
    {
        FVector Drag, Right;
        float Depth;
        bool Holding;
    };
    struct FContactTake
    {
        FSurfaceHit Anchor;
        int32 Id = 0, Tool = 0;
        float OriginalPeak = 0, Facing = 1;
        int32 OriginalReturnMs = INDEX_NONE;
        TArray<FContactInput> Samples;
        bool bTooLong = false;
        bool Ready() const { return Anchor.Valid() && !Samples.IsEmpty() && !bTooLong; }
    };
    FContactTake LastTake[2];
    bool bReplaying = false, bRetestDemo = false;
    int32 ReplayFrame = 0;
    void ReplayContact();
    void UpdateTrace(FVector& ScreenRight);
    void TrialRepeat();
    void TickContact(float Dt);
    void ApplySurface();
    void DrawTrial(float T);
    FVector2D ProjectPoint(const FVector& Point);
    bool bPanHeld = false;
    FString RegionTitle() const;
    bool HasHand() const { return HandMode != 0 && Tissue && Tissue->bSimulate; }

    FShapeSettings Profiles[2] = {FShapeSettings(false), FShapeSettings(true)};
    FShapeSettings Shape;
    int32 Athlete = 0, Preview = 0, FocusRegion = 0;
    bool bStepRequested = false;
    bool bPanel = true, bSlow = false, bReady = false, bPaused = false, bFollow = false, bCompare = false,
         bLoading = true, bStudy = false;
    int32 LoadingFrames = 0, SettleFrames = 0;
    double StartTime = 0;
    float LoadFade = 1.f;
    int32 Style = -1;
    void UpdateComparison();
    void ProfilePreset(int32 Slot);
    float Speed = 0, MotionSpeed = 0, RunFrac = 0, WalkFrac = 0, JumpPhase = -1, Heading = 0;
    float Orbit = 21, Pitch = 5.5f, Zoom = 1, TargetZoom = 1, Pan = 0, CamLift = 0, PanelShift = 1;
    float Signals[125] = {};
    int32 Cursor = 0;
    double Clock = 0, Phase = 0, Accumulator = 0;
    FVector At = FVector::ZeroVector, Travel = FVector::ZeroVector;
    FVector2D Mouse = {-100, -100};
    int32 Drag = INDEX_NONE;
    float ControlScale = 1, ScreenWidth = 1600, ScreenHeight = 900;
    int32 ViewFrame = -1;
    bool bDemo = false, bTest = false, bNoPanel = false, bCapture = false;
    int32 ShotCount = 0, RecordFrames = 510, WarmUp = 80, FPS = 30;
    FString Take, Note;
    float MessageTTL = 0;
    float MaxDisplacement = 0, PeakJump = 0, PeakSpeed = 0;
    uint32 SeenModes = 0, SeenAthletes = 0;
    const FShapeSettings& Settings() const { return Profiles[Athlete]; }
    void ChangeAvatar(int32 Which);
    void Act(int32 Code);
    void SetKnob(int32 Slot, float Value);
    void Move(float Dt, FVector Direction, bool bFast);
    void Simulate(float Dt);
    void UpdateMapping();
    void RecordStep();
    void Input(APlayerController* PC);
    void Pointer(FVector2D Pt, bool Pressed, bool Down, bool Right);
    void ProfileIO(bool Save);
    void ShowNote(const FString& Text);
    float PanelTop() const { return (ScreenHeight / ControlScale - 864.f) * .5f; }
    float PanelLeft() const { return 22.f; }
    float Readout() const;
    float CameraSpan = 220.f;
    struct FHit
    {
        int32 Id;
        float X, Y, W, H;
    };
    TArray<FHit> Hits;

private:
    bool bLastDown = false, bLastRight = false, bDirty = false;
    FVector2D LastMouse = {0, 0};
    TArray<int32> AnchorIndices;
    friend struct FShoreLab;
    TArray<FVector> JointPositions;
    float LastShape[7] = {};
    float Blink = 0, Flinch = 0;
    // Smoothed, head-local fixation. Updated only at the 120 Hz simulation step.
    FVector2D PortraitAim = FVector2D::ZeroVector;
    float AimWeight = 0.f;
    void AimAtPortraitLens(float Dt);
    double BreathPhase = 0, FlinchAt = -10;
    double GraphTime = 0;
    FVector Wanted = FVector::ZeroVector;
    bool bSprint = false;
};

UCLASS()
class ALabHUD : public AHUD
{
    GENERATED_BODY()
public:
    ALabHUD();
    UPROPERTY()
    TObjectPtr<UTexture2D> Atlas;
    virtual void DrawHUD() override;
};
