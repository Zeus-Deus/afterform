#pragma once
#include "LabPawn.h"
#include "ShoreMesh.h"
#include "AfterformGarmentComponent.h"
#include "AfterformGuideComponent.h"
#include "AFConvert.h"
#include "AFPressure.h"
#include "AFWater.h"

struct FShoreLab
{
    enum Scene
    {
        Exit,
        Fitting,
        Swing,
        Pressure,
        Run
    };
    enum Control
    {
        Replay = 100,
        Pool,
        Vest,
        Hair,
        Press,
        Stride,
        Slider,
        Knot,
        Rip,
        Pull,
        Mend,
        Cloth,
        Guides,
        Water,
        Feedback,
        Tissue,
        Shell,
        Quality,
        Reference,
        Camera,
        Wind,
        Motion,
        Actor,
        Slow,
        Pause,
        Optics,
        StepFrame,
        Hud,
        Back,
        DrawDebug,
        Drip,
        CycleLight,
        PatternStudy
    };
    ALabPawn& Lab;
    struct FRestore
    {
        int32 Kit[2], Cap, Moisture, Mask, Actor, Stage, Tool, Preview;
        int32 Looks[4];
        bool Glove, Panel, Slow, Paused, Simulate, Fibre, Compare;
        float Heading, Orbit, Pitch, Pan, Zoom;
        FVector At;
        FShapeSettings Profile[2];
    } Restore;
    explicit FShoreLab(ALabPawn& Owner);
    bool Init(int32 Mode);
    void Cleanup();
    void Restart(bool ResetTime = true);
    bool LoadAthlete();
    bool FitPattern(bool Artist);
    bool bArtist = false;
    FString PatternStem = TEXT("TideCape");
    TArray<int32> PatternBones;
    TArray<FTransform3f> ClothPose;
    float HemThreshold = 0;
    void PrePose(FStudioFrame& Pose, float Dt);
    void Simulate(float Dt);
    void Dress(af::Quality Q, float Dt, bool Active);
    void Comb(af::Quality Q, float Dt, bool Active);
    void Presentation();
    void FrameCamera(FMinimalViewInfo& V, float Aspect) const;
    void Trim();
    void Ribbons();
    void Gaze();
    void Input(APlayerController* PC);
    bool Action(int32 Id);
    bool Relay(const FString& Name, const FString& Target);
    FString Status() const;
    void Report(FString& Out);
    void Record();
    void ResetHair();
    void MotionCue();
    void SetLayers();
    UMaterialInstanceDynamic* Mat(const TCHAR* Name);
    UProceduralMeshComponent* Part();
    TSharedPtr<struct FShorePool> Hall;
    bool Location();
    bool SwitchStudy(int32 NextMode, int32 NextAthlete);
    void Wear(int32 Who);
    FShoreMesh Mesh;
    UAfterformGarmentComponent* Garment = nullptr;
    UAfterformGuideComponent* Tail = nullptr;
    UProceduralMeshComponent *Locks = nullptr, *Hand = nullptr;
    UMaterialInstanceDynamic *Jersey = nullptr, *Cape = nullptr, *Veil = nullptr, *Scalp = nullptr,
                             *Fibre = nullptr, *Gold = nullptr, *Line = nullptr, *Tape = nullptr, *Mint = nullptr,
                             *Marker = nullptr;
    UMaterialInterface* SavedHair = nullptr;
    TArray<FTransform3f> Bones;
    FVector AtJoint(int Id) const;
    af::ContactFrame BodyShapes;
    af::PressureHand Fingers;
    int Crack = -1;
    af::Point LatchPoint{}, Thumb{}, SlideFrom{}, Goal{};
    af::WaterState HairFilm, BodyFilm;
    std::vector<af::WaterState> Film;
    TArray<float> EaseOpen;
    TArray<af::Point> Styled;
    static constexpr float GatherHeight = 161.12f;
    static constexpr float GatherBack = -7.87f;
    TArray<FVector> Loads;
    int Mode = Fitting, Fastening = 0, Level = 3, Lens = 0, Driver = 0;
    unsigned Mask = af::All;
    int32 Budget = 1000;
    bool bWet = false, bTechnical = false, bWind = false, bFeedback = true, bBaseline = false, bDebug = false,
         bDemo = false, bReset = true, bReady = false;
    bool bBackRequested = false, bTransmit = true, bSmooth = true, bLong = false, bPreviousActive = false,
         bDrag = false, bOrbiting = false, bWetStart = false, bShowFingers = false;
    float PadDepth = 0, PressAt = 0, Seconds = 0, Animation = 0, Zipper = 0, Extension = 0, Grip = 0,
          PressureDepth = 0, WaterZ = -8;
    float Damp = 0, Immersion = 0, HairLag = 0, Width = 0, Hem = 0, Opening = 0, Force = 0, Depth = 0,
          TipTravel = 0;
    float Angle = 0, Elevation = 0, CameraZoom = 1, ActionTime = -1, ActionStart = 0, LastWet = -1,
          MotionFactor = 1;
    float CameraSpan = 118, CpuMs = 0, DrawMs = 0;
    struct FCostSample
    {
        float SolverMs, DrawMs, GpuMs, ResidentMiB;
        uint64 Cloth, Guides;
        int32 Wake;
    };
    TArray<FCostSample> Samples;
    TArray<double> Intervals;
    float LastResident = 0, MeasureSeconds = 0;
    int32 MeshUploads = 0;
    uint64 Presented = ~uint64(0);
    double PhysicsCost = 0;
    uint64 StepIndex = 0, Passes = 0;
    int32 SphereTests = 0, FeedCount = 0, Blocked = 0;
    bool bCheckCords = false;
    int32 CheckedLinks = 0, Crossings = 0;
    FVector2D DragBegin = FVector2D::ZeroVector, PrevMouse = FVector2D::ZeroVector;
    FVector DragStart = FVector::ZeroVector, DragNormal = FVector::ZeroVector;
    FString Trace;
    static constexpr int32 HistorySize = 600;
    TArray<FString> History;
    uint64 SavedSamples = 0;
    int32 TailSide = -1;
    float LastSampleTime = -1.f;
    void SampleLive(bool bForce = false);
    bool WriteLive();
    af::Tier Tier() const;
    bool Enabled(unsigned Flag) const { return !bBaseline && (Mask & Flag) != 0 && Tier() != af::Tier::Dormant; }
    void FixedCue(float Dt);
    float Progress() const;
};
