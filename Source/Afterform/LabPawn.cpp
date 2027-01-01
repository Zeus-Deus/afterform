#include "LabPawn.h"
#include "ShoreLab.h"
#include "ShoalStudy.h"
#include "CowlStudy.h"
#include "AfterformPoseFit.h"
#include "Camera/CameraTypes.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"
#include "PipelineStateCache.h"
#include "ShaderPipelineCache.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
constexpr float Step = 1.f / FReturnWindow::Hz;
float Smooth(float V)
{
    V = FMath::Clamp(V, 0.f, 1.f);
    return V * V * (3 - 2 * V);
}
float Gain(float Target, float Value, float Speed, float Dt)
{
    return FMath::Lerp(Value, Target, 1.f - FMath::Exp(-Speed * Dt));
}
const TCHAR* Fields[] = {TEXT("Chest"), TEXT("Abdomen"),   TEXT("Hips"),  TEXT("Arms"),
                         TEXT("Legs"),  TEXT("Shoulders"), TEXT("Breath")};
} // namespace
FShapeSettings::FShapeSettings(bool Second)
{
    if (Second)
    {
        Knob[0] = .27f;
        Knob[1] = .17f;
        Knob[2] = .27f;
        Knob[3] = .49f;
        Knob[4] = .39f;
        Knob[5] = .54f;
        Knob[6] = .69f;
        Knob[7] = .46f;
        Knob[8] = .14f;
    }
}
ALabGameMode::ALabGameMode()
{
    DefaultPawnClass = ALabPawn::StaticClass();
    HUDClass = ALabHUD::StaticClass();
}
ALabPawn::ALabPawn()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickGroup = TG_PrePhysics;
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Ground")));
    Body = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Athlete"));
    Body->SetupAttachment(GetRootComponent());
    Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Control = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("MotionReference"));
    Control->SetupAttachment(GetRootComponent());
    Control->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Control->SetVisibility(false);
    Control->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Glove = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("StudioGlove"));
    Glove->SetupAttachment(GetRootComponent());
    Glove->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Glove->SetGenerateOverlapEvents(false);
    Glove->SetCanEverAffectNavigation(false);
    Glove->SetCastShadow(true);
    Glove->SetVisibility(false);
    Glove->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Tissue = CreateDefaultSubobject<UAfterformComponent>(TEXT("Afterform"));
    Tissue->bReadBones = false;
}
void ALabPawn::BeginPlay()
{
    Super::BeginPlay();
    DisableGalleryLights();
    SetActorLocation(FVector::ZeroVector);
    SetActorRotation(FRotator::ZeroRotator);
    StartTime = FPlatformTime::Seconds();
    Tissue->SetComponentTickEnabled(false);
    if (auto* PC = Cast<APlayerController>(GetController()))
    {
        PC->bShowMouseCursor = true;
        PC->SetInputMode(FInputModeGameAndUI().SetHideCursorDuringCapture(false).SetLockMouseToViewportBehavior(
            EMouseLockMode::DoNotLock));
        PC->SetViewTarget(this);
    }
    const TCHAR* Cmd = FCommandLine::Get();
    bTest = FParse::Param(Cmd, TEXT("AFTest"));
    bDemo = FParse::Param(Cmd, TEXT("AFDemo"));
    bNoPanel = FParse::Param(Cmd, TEXT("AFClean"));
    bCapture = FParse::Value(Cmd, TEXT("AFTake="), Take);

    if (bCapture)
        FParse::Value(Cmd, TEXT("AFDrape="), DrapeShot);
    bMeasurePerformance = bCapture && FParse::Param(Cmd, TEXT("AFPerf"));
    bClothDetail = !(bCapture && FParse::Param(Cmd, TEXT("AFPlainField")));
    if (bCapture)
    {
        if (FParse::Param(Cmd, TEXT("AFNoCap")))
            CapMask = 0;
        if (FParse::Param(Cmd, TEXT("AFCap")))
            CapMask = 31;
        Moisture = FParse::Param(Cmd, TEXT("AFWet")) && !FParse::Param(Cmd, TEXT("AFDry")) ? 511 : 0;
        if (Take.IsEmpty() || Take.Len() > 55
            || !Take.GetCharArray().ContainsByPredicate([](TCHAR C) { return FChar::IsAlnum(C); }))
            Take = TEXT("Session");
        for (int I = 0; I < Take.Len(); ++I)
            if (!FChar::IsAlnum(Take[I]))
                Take[I] = TEXT('_');
        FParse::Value(Cmd, TEXT("AFFrames="), RecordFrames);
        FParse::Value(Cmd, TEXT("AFWarm="), WarmUp);
        FParse::Value(Cmd, TEXT("AFRate="), FPS);
        RecordFrames = FMath::Clamp(RecordFrames, 1, 36000);
        WarmUp = FMath::Clamp(WarmUp, 1, 2000);
        FPS = FMath::Clamp(FPS, 15, 120);
        ViewFrame = -WarmUp;
        IFileManager::Get().MakeDirectory(*(FPaths::ProjectSavedDir() / TEXT("Takes") / Take), true);
        if (auto* PC = Cast<APlayerController>(GetController()))
            PC->bShowMouseCursor = false;
    }
    else
        ViewFrame = 0;
    int32 WaterLens = 0;
    if (FParse::Value(Cmd, TEXT("AFShoal="), WaterLens) || FParse::Param(Cmd, TEXT("AFShoal")))
    {
        bDeferredLab = true;
        bReady = true;
        if (OpenShoal(WaterLens))
            return;
        UE_LOG(LogTemp, Error, TEXT("Afterform: Shoal could not start"));
        if (bCapture)
        {
            bReady = false;
            FPlatformMisc::RequestExitWithStatus(false, 1);
            return;
        }
    }
    if (!bCapture && FParse::Param(Cmd, TEXT("AFCowl")))
    {
        bDeferredLab = bReady = true;
        if (OpenCowl())
            return;
        bDeferredLab = false;
        UE_LOG(LogTemp, Error, TEXT("Afterform: the cowl study could not start"));
    }
    if (!PrepareLabAssets())
    {
        bReady = false;
        UE_LOG(LogTemp, Error, TEXT("AF Missing motion data or rig mismatch"));
        // A failed rig cannot reach the end-of-take handler in Tick(). Never leave an
        // unattended recorder waiting on a condition that cannot become true.
        if (bCapture || bTest)
            FPlatformMisc::RequestExitWithStatus(false, 1);
        return;
    }
    StartMovementLab();
}

int32 ALabPawn::LabAssets() const
{
    // Counts the sample's asset slots, not the engine's shared asset cache.
    return Athletes.Num() + Outfits.Num() + RoomArt.Num() + Probes.Num() + Styles.Num() + int32(GloveReady())
           + int32(!Library[0].Joints.IsEmpty()) + int32(!Library[1].Joints.IsEmpty());
}

bool ALabPawn::PrepareLabAssets()
{
    // No character, profile or room side effects until all compulsory data have
    // loaded. A refused switch must leave a live, retryable water study.
    Athletes.Add(LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Lab/SK_Mira.SK_Mira")));
    Athletes.Add(LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Lab/SK_Theo.SK_Theo")));
    for (auto Who : {TEXT("Mira"), TEXT("Theo")})
        for (auto Look : {TEXT("Base"), TEXT("ShortBase"), TEXT("RaceBase"), TEXT("SwimBase")})
        {
            FString Asset = FString::Printf(TEXT("M_%s_Field%s"), Who, Look);
            Outfits.Add(LoadObject<UMaterialInterface>(
                nullptr, *(TEXT("/Game/Lab/Materials/") + Asset + TEXT(".") + Asset)));
        }
    Outfits.Add(LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Lab/Materials/M_Mira_FieldHalterBase.M_Mira_FieldHalterBase")));
    bool Valid = Athletes.Num() == 2 && Athletes[0] && Athletes[1] && Library[0].Load(TEXT("Mira"), Athletes[0])
             && Library[1].Load(TEXT("Theo"), Athletes[1]);
    Valid = Valid && Contact[0].Load(TEXT("Mira")) && Contact[1].Load(TEXT("Theo")) && Outfits.Num() == 9;
    for (const auto& Material : Outfits)
        Valid = Valid && (Material != nullptr);
    if (!Valid)
    {
        Athletes.Reset();
        Outfits.Reset();
        for (auto& Motion : Library)
            Motion = FStudioMotion{};
        for (auto& Mesh : Contact)
            Mesh = FContactMesh{};
    }
    return Valid;
}

void ALabPawn::StartMovementLab()
{
    bReady = true;
    const TCHAR* Cmd = FCommandLine::Get();
    if (bDeferredLab)
    {
        bDeferredLab = false;
        bLoading = true;
        LoadFade = 1.f;
        SettleFrames = LoadingFrames = 0;
        StartTime = FPlatformTime::Seconds();
    }
    // Direct Shoal stays light even when the editor creates the class default object.
    // These content directories are explicitly cooked in DefaultGame.ini.
    Control->AddTickPrerequisiteActor(this);
    Body->AddTickPrerequisiteActor(this);
    Tissue->BindMesh(Body);
    Glove->SetSkeletalMeshAsset(LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Lab/Touch/SK_StudioGlove.SK_StudioGlove")));
    bInspect = bCapture && FParse::Param(Cmd, TEXT("AFInspect"));
    bRetestDemo = bCapture && FParse::Param(Cmd, TEXT("AFRetest"));
    bRelightDemo = bCapture && FParse::Param(Cmd, TEXT("AFRelight"));
    bDepth = bCapture && FParse::Param(Cmd, TEXT("AFDepth"));
    bProbe = bCapture && FParse::Param(Cmd, TEXT("AFProbe"));
    bPair = bCapture && FParse::Param(Cmd, TEXT("AFPair"));
    bTouchDemo = FParse::Param(Cmd, TEXT("AFTouch"));
    bKitsDemo = FParse::Param(Cmd, TEXT("AFKits"));
    bShapesTest = FParse::Param(Cmd, TEXT("AFShapes"));
    bCompare = FParse::Param(Cmd, TEXT("AFCompare"));
    bStudy = FParse::Param(Cmd, TEXT("AFStudy"));
    if (FParse::Param(Cmd, TEXT("AFSpring")))
        Tissue->bNeural = false;
    for (USkeletalMesh* Asset : Athletes)
        for (const auto& Slot : Asset->GetMaterials())
        {
            if (Slot.MaterialInterface)
                Slot.MaterialInterface->SetForceMipLevelsToBeResident(false, true, 90.f, 0, true);
        }
    for (int32 Room = 0; Room < 4; ++Room)
        for (int32 Look = 0; Look < LookCount; ++Look)
            LookBank[Room][Look] = DefaultLighting(Room, Look);
    if (!bTest && !bDemo && !bCapture)
    {
        // A new player should be able to grab immediately. Keep the chosen tool
        // on subsequent visits, including Orbit for a camera-only session.
        HandMode = afterform::LocalContact::Grab;
        bDisplayGlove = GloveReady();
        ProfileIO(false);
    }
    FParse::Value(Cmd, TEXT("AFHand="), HandMode);
    if (FParse::Param(Cmd, TEXT("AFGlove")))
        bDisplayGlove = true;
    if (!GloveReady() || FParse::Param(Cmd, TEXT("AFCompact")))
        bDisplayGlove = false;
    HandMode = FMath::Clamp(HandMode, 0, 5);
    bMeasureNormal = HandMode > 0;
    if (!bLightRoom)
    {
        if (FParse::Param(Cmd, TEXT("AFLumen")))
            LightingMask = 15;
        if (FParse::Param(Cmd, TEXT("AFHDR")))
            LightingMask = 0;
    }
    InitRooms();
    if (bCapture)
    {
        // A/B optics probes use the same light dials the player can edit.
        int32 RequestedLook = 0;
        if (FParse::Value(Cmd, TEXT("AFPhotoLook="), RequestedLook))
            SelectLook(RequestedLook, false);
        bBrowMotion = !FParse::Param(Cmd, TEXT("AFStillBrow"));
        bStaticPupil = FParse::Param(Cmd, TEXT("AFStaticPupil"));
        bLensReference = FParse::Param(Cmd, TEXT("AFLensReference"));
        bEffort = !FParse::Param(Cmd, TEXT("AFNoEffort"));
        if (FParse::Param(Cmd, TEXT("AFShade")))
            SetLightDial(2, .035f);
        if (FParse::Param(Cmd, TEXT("AFBright")))
            SetLightDial(2, 1.f);
    }
    InitSurfaceLight();
    // Keep saved preferences intact even if this session cannot afford the groom.
    if (!bLightRoom)
        InitFibreLayer();
    bLightDemo = FParse::Param(Cmd, TEXT("AFLights"));
    ChangeAvatar(FParse::Param(Cmd, TEXT("AFTheo")) ? 1 : Athlete);
    bPanel = !bNoPanel;
    PanelShift = bPanel ? 1 : 0;
    FParse::Value(Cmd, TEXT("AFOrbit="), Orbit);
    FParse::Value(Cmd, TEXT("AFZoom="), TargetZoom);
    Zoom = TargetZoom;
    FParse::Value(Cmd, TEXT("AFPan="), Pan);
    FParse::Value(Cmd, TEXT("AFPreview="), Preview);
    Preview = FMath::Clamp(Preview, 0, 2);
    if (FParse::Param(Cmd, TEXT("AFOff")))
        Tissue->bSimulate = false;
    if (FParse::Param(Cmd, TEXT("AFSoft")))
    {
        SetKnob(0, .82);
        SetKnob(1, .54);
        SetKnob(2, .76);
        SetKnob(6, .25);
        SetKnob(7, .29);
        SetKnob(8, .12);
        Shape = Profiles[Athlete];
    }
    int32 Look = 0;
    if (FParse::Value(Cmd, TEXT("AFKit="), Look))
        ChooseKit(Look);
    int32 ShoreMode=0;
    if(FParse::Value(Cmd,TEXT("AFShore="),ShoreMode)||FParse::Param(Cmd,TEXT("AFShore")))OpenShore(ShoreMode);
    Simulate(Step);
    UpdateComparison();
    if (bCapture && FParse::Param(Cmd, TEXT("AFHeadshot")))
        ToggleHeadshot();
    UE_LOG(LogTemp, Display, TEXT("AF READY: two athletes, local pose playback, %d bindings"),
           Tissue->Bindings.Num());
}
void ALabPawn::EndPlay(const EEndPlayReason::Type Reason)
{
    if (bReady && bDirty && !bDeferredLab && !bTest && !bCapture && !bDemo && !Shore)
        ProfileIO(true);
    CloseShoal(false);
    CloseCowl(false);
    Shore.Reset();
    Super::EndPlay(Reason);
}
void ALabPawn::ProfileIO(bool Save)
{
    constexpr const TCHAR* Section = TEXT("Afterform.LabProfile");
    for (int32 Room = 0; Room < 4; ++Room)
    {
        const FString Which = FString::Printf(TEXT("PhotoLook%d"), Room);
        if (Save)
            GConfig->SetInt(Section, *Which, PhotoLook[Room], GGameUserSettingsIni);
        else
        {
            int32 Slot = 0;
            if (GConfig->GetInt(Section, *Which, Slot, GGameUserSettingsIni) && Slot >= 0 && Slot < LookCount)
                PhotoLook[Room] = Slot;
        }
        for (int32 Look = 0; Look < LookCount; ++Look)
            for (int32 K = 0; K < FRoomLightEdit::Count; ++K)
            {
                // The authored Room slot retains previous releases' profile keys.
                float& V = LookBank[Room][Look].Dial[K];
                const FString Name = Look == 0 ? FString::Printf(TEXT("Light%dSetting%d"), Room, K)
                                               : FString::Printf(TEXT("Light%dLook%dSetting%d"), Room, Look, K);
                if (Save)
                    GConfig->SetFloat(Section, *Name, V, GGameUserSettingsIni);
                else
                {
                    float Reading = V;
                    if (GConfig->GetFloat(Section, *Name, Reading, GGameUserSettingsIni)
                        && FMath::IsFinite(Reading))
                        V = FMath::Clamp(Reading, 0.f, 1.f);
                }
            }
    }
    for (int A = 0; A < 2; ++A)
        for (int K = 0; K < FShapeSettings::Count; ++K)
        {
            FString Key = FString::Printf(TEXT("Body%dSetting%d"), A, K);
            float& V = Profiles[A].Knob[K];
            if (Save)
                GConfig->SetFloat(Section, *Key, V, GGameUserSettingsIni);
            else
            {
                float X = V;
                if (GConfig->GetFloat(Section, *Key, X, GGameUserSettingsIni) && FMath::IsFinite(X))
                    V = FMath::Clamp(X, 0.f, 1.f);
            }
        }
    for (int A = 0; A < 2; ++A)
    {
        const FString Key = FString::Printf(TEXT("Kit%d"), A);
        if (Save)
            GConfig->SetInt(Section, *Key, Kits[A], GGameUserSettingsIni);
        else
        {
            GConfig->GetInt(Section, *Key, Kits[A], GGameUserSettingsIni);
            Kits[A] = FMath::Clamp(Kits[A], 0, KitCount(A) - 1);
        }
    }
    if (Save)
    {
        GConfig->SetInt(Section, TEXT("HandTool"), HandMode, GGameUserSettingsIni);
        GConfig->SetBool(Section, TEXT("DisplayGlove"), bDisplayGlove, GGameUserSettingsIni);
        GConfig->SetBool(Section, TEXT("FibreDetail"), bFibreDetail, GGameUserSettingsIni);
        GConfig->SetInt(Section, TEXT("Caps"), CapMask, GGameUserSettingsIni);
        GConfig->SetInt(Section, TEXT("Moisture"), Moisture, GGameUserSettingsIni);
        GConfig->SetInt(Section, TEXT("LightingMask"), LightingMask, GGameUserSettingsIni);
        GConfig->SetInt(Section, TEXT("Location"), Stage, GGameUserSettingsIni);
        GConfig->SetInt(Section, TEXT("Selected"), Athlete, GGameUserSettingsIni);
        GConfig->Flush(false, GGameUserSettingsIni);
        bDirty = false;
    }
    else
    {
        GConfig->GetInt(Section, TEXT("LightingMask"), LightingMask, GGameUserSettingsIni);
        LightingMask &= 15;
        GConfig->GetInt(Section, TEXT("HandTool"), HandMode, GGameUserSettingsIni);
        GConfig->GetBool(Section, TEXT("DisplayGlove"), bDisplayGlove, GGameUserSettingsIni);
        GConfig->GetBool(Section, TEXT("FibreDetail"), bFibreDetail, GGameUserSettingsIni);
        GConfig->GetInt(Section, TEXT("Caps"), CapMask, GGameUserSettingsIni);
        CapMask &= 31;
        GConfig->GetInt(Section, TEXT("Moisture"), Moisture, GGameUserSettingsIni);
        Moisture &= 511;
        GConfig->GetInt(Section, TEXT("Location"), Stage, GGameUserSettingsIni);
        GConfig->GetInt(Section, TEXT("Selected"), Athlete, GGameUserSettingsIni);
        Athlete = FMath::Clamp(Athlete, 0, 1);
    }
}
void ALabPawn::ChangeAvatar(int Which)
{
    if (!bReady || Which < 0 || Which > 1)
        return;
    FocusSurface(false);
    LastPeak = 0;
    FlinchAt = -10;
    Flinch = 0;
    PortraitAim = FVector2D::ZeroVector;
    AimWeight = 0.f;
    Balance = BalanceRate = FVector::ZeroVector;
    ReleaseContact(true);
    Tissue->ResetMotion();
    Body->ClearMorphTargets();
    Athlete = Which;
    SeenAthletes |= (1u << Which);
    Shape = Profiles[Which];
    Body->SetSkeletalMeshAsset(Athletes[Which]);
    bEffortReady =
        Athletes[Which]->FindMorphTarget(TEXT("Exhale")) && Athletes[Which]->FindMorphTarget(TEXT("Brace"));
    bBrowReady = Athletes[Which]->FindMorphTarget(TEXT("BrowL")) && Athletes[Which]->FindMorphTarget(TEXT("BrowR"));
    Body->SetAnimInstanceClass(UStudioAnim::StaticClass());
    Body->PrestreamTextures(90, true);
    Body->SetRelativeRotation(FRotator(0, Heading - 90, 0));
    Control->SetSkeletalMeshAsset(Athletes[Which]);
    Control->SetAnimInstanceClass(UStudioAnim::StaticClass());
    Control->ClearMorphTargets();
    Control->SetVisibility(bCompare);
    Control->SetComponentTickEnabled(bCompare);
    Style = -1;
    AnchorIndices.Reset();
    Tissue->Bindings.Reset();
    auto Add = [&](EAfterformRegion Region, const TCHAR* Bone, const TCHAR* Morph, FVector Offset)
    {
        auto& B = Tissue->Bindings.AddDefaulted_GetRef();
        B.Region = Region;
        B.Bone = Bone;
        B.MorphPrefix = Morph;
        B.Offset = Offset * (Which ? 1.09 : 1.0);
        B.MorphSpanCm = Which ? 3.999 : 4.220;
        AnchorIndices.Add(Library[Which].Index(B.Bone));
    };
    using R = EAfterformRegion;
    Add(R::Chest, TEXT("chest"), TEXT("TissueChestL"), {7, 14, 9});
    Add(R::Chest, TEXT("chest"), TEXT("TissueChestR"), {-7, 14, 9});
    Add(R::Belly, TEXT("spine"), TEXT("TissueBelly"), {0, 14, 4});
    Add(R::Hip, TEXT("pelvis"), TEXT("TissueHipL"), {9, -11, -6});
    Add(R::Hip, TEXT("pelvis"), TEXT("TissueHipR"), {-9, -11, -6});
    Add(R::Leg, TEXT("thigh_l"), TEXT("TissueLegL"), {3, 5, -15});
    Add(R::Leg, TEXT("thigh_r"), TEXT("TissueLegR"), {-3, 5, -15});
    Add(R::Arm, TEXT("upperarm_l"), TEXT("TissueArmL"), {9, 0, -10});
    Add(R::Arm, TEXT("upperarm_r"), TEXT("TissueArmR"), {-9, 0, -10});
    bBindingsVerified = bBindingsVerified && Tissue->ValidateBindings();
    if (!bBindingsVerified)
        UE_LOG(LogTemp, Error, TEXT("AF failed to validate dynamic bindings"));
    BindOptics();
    ChooseKit(Kits[Which], false);
    CutView();
    for (auto& Value : LastShape)
        Value = 1000.f;
    for (auto& Value : Signals)
        Value = 0;
    if (bPaused)
    {
        bPaused = false;
    }
    UE_LOG(LogTemp, Display, TEXT("AF ACTOR %d %s bones=%d"), Athlete, *Body->GetName(), Body->GetNumBones());
}
void ALabPawn::UpdateMapping()
{
    const auto* K = Shape.Knob;
    const float Morph[7] = {(K[0] - (Athlete ? .27f : .38f)) * (Athlete ? 1.22f : 1.52f),
                            (K[1] - .16f) * 1.10f,
                            (K[2] - .34f) * 1.29f,
                            (K[3] - .41f) * 1.28f,
                            (K[4] - .36f) * 1.14f,
                            (K[5] - .5f) * 1.23f,
                            float(.44 * FMath::Sin(BreathPhase))};
    for (int k = 0; k < 7; ++k)
        if (FMath::Abs(Morph[k] - LastShape[k]) > .0001f)
        {
            Body->SetMorphTarget(Fields[k], Morph[k]);
            if (bCompare)
                Control->SetMorphTarget(Fields[k], Morph[k]);
            LastShape[k] = Morph[k];
        }
    const double Cycle = FMath::Fmod(Clock + (Athlete ? .81 : 0.), 7.93);
    const auto Pulse = [&](double Start)
    { return Smooth((Cycle - Start) / .075) * Smooth((Start + .169 - Cycle) / .082); };
    const double ReflexTime = Clock - FlinchAt;
    const float Reflex = Flinch * Smooth((ReflexTime - .036) / .064) * Smooth((.231 - ReflexTime) / .117);
    Blink = FMath::Max(Reflex, float(FMath::Max(Pulse(2.46), FMath::Max(Pulse(5.83), Pulse(6.11) * .72))));
    // Short, conjugate eye shifts separated by stable fixations. Do not swivel the head with the camera.
    const float LookTime = FMath::Fmod(Clock + (Athlete ? .71 : 0.), 9.21);
    auto Fix = [&](float A, float B) { return Smooth((LookTime - A) / .079f) * Smooth((B - LookTime) / .089f); };
    const float SideGaze = .28f * Fix(1.48f, 2.52f) - .39f * Fix(3.71f, 5.07f) + .21f * Fix(6.39f, 8.06f);
    const float RestGaze =
        SideGaze * (1 - .64f * WalkFrac) + .055f * FMath::Sin(Clock * 2.15) - .082f * FMath::Sin(Clock * .79);
    const float RestElevation = .076 * FMath::Sin(Clock * 1.57) - .36f * Fix(3.82f, 5.f) - .22f * RunFrac;
    // A small break in fixation prevents portrait mode from locking the pupils to the viewer.
    const float Attend = AimWeight * (1.f - .39f * Fix(5.24f, 5.94f));
    // Alternate small fixations at the lens, rather than a perfectly still stare.
    const float Drift = .078f * Fix(.13f, 1.26f) - .104f * Fix(2.94f, 3.78f) + .061f * Fix(6.08f, 6.79f);
    const float Gaze = FMath::Clamp(FMath::Lerp(RestGaze, float(PortraitAim.X) + Drift, Attend), -1.f, 1.f);
    const float LookUp =
        FMath::Clamp(FMath::Lerp(RestElevation, float(PortraitAim.Y) - .42f * Drift, Attend), -1.f, 1.f);
    const float Alert = .942f + .024f * FMath::Sin(Clock * 1.4) + .095f * LookUp - RunFrac * .077f;
    const float Lid = (1.f - Blink) * FMath::Clamp(Alert, .69f, 1.f);
    const float Smile = (.26f + .17f * FMath::Sin(Clock * .95) + (1 - WalkFrac) * .25f)
                        * (1.f - .78f * Flinch * Smooth(ReflexTime / .083) * Smooth((.62 - ReflexTime) / .4));
    // Small lower-face shifts, shared by both figures. Shape weights never
    // feed the response solver or grip proxy. The cheek tenses before the
    // mouth relaxes, independently of whether the pointer is still held.
    const float BracePulse = Flinch * Smooth((ReflexTime - .024) / .092) * Smooth((.55 - ReflexTime) / .29);
    const bool Animate = bEffort && bEffortReady;
    const float Air = Smooth(.5 - .5 * FMath::Cos(BreathPhase - .26));
    const float Brace = Animate ? FMath::Clamp(.069f + .21f * RunFrac + .73f * BracePulse
                                                   + .056f * (1.f - Air) * (1.f + float(FMath::Sin(Clock * 3.21))),
                                               0.f, 1.f)
                                : 0.f;
    const float Exhale = Animate ? (.058f + (.456f + .26f * RunFrac) * Air) * (1.f - .84f * Brace) : 0.f;
    ExpressionPeak = FMath::Max(ExpressionPeak, FMath::Max(Brace, Exhale));
    // Small independent changes in brow tension. A short set on contact eases
    // past neutral before resting. Follow the animated gaze, not the mouse.
    const float Attention = FMath::Fmod(Clock + (Athlete ? .23 : 0.), 8.93);
    auto Rise = [&](float Start, float Length)
    {
        const float T = (Attention - Start) / Length;
        return Smooth(T / .24f) * Smooth((1.f - T) / .56f);
    };
    const float Focus = Rise(.32f, 1.15f) + .89f * Rise(3.21f, 1.61f) + .64f * Rise(6.6f, .86f);
    const float Settle = Flinch * Smooth((ReflexTime - .27) / .26) * Smooth((1.06 - ReflexTime) / .42);
    // The shorter, lower arch needs more shared lift and less asymmetry:
    // a glance to the side should not cancel either arch for a whole breath.
    const float Lift = (Athlete ? .52f : .35f) * Focus;
    const float Arch = .053f + .07f * FMath::Sin(Clock * 1.77) + Lift + .12f * LookUp - .19f * RunFrac
                       - .11f * Blink - .48f * BracePulse + .23f * Settle;
    const float Lead = .113f * Focus + .045f * FMath::Sin(Clock * 2.34);
    const float Offset = Athlete ? .52f * (.083f * Gaze - Lead) : Lead + .083f * Gaze;
    const bool MoveBrows = bBrowMotion && bBrowReady;
    const float LeftArch = MoveBrows ? FMath::Clamp(Arch + Offset, -.55f, .87f) : 0.f;
    const float RightArch = MoveBrows ? FMath::Clamp(Arch - Offset, -.55f, .87f) : 0.f;
    BrowPeak = FMath::Max(BrowPeak, FMath::Max(FMath::Abs(LeftArch), FMath::Abs(RightArch)));
    BrowSplit = FMath::Max(BrowSplit, FMath::Abs(LeftArch - RightArch));
    for (USkeletalMeshComponent* M : {Body.Get(), Control.Get()})
    {
        if (M == Control.Get() && !bCompare)
            continue;
        M->SetMorphTarget(TEXT("Blink"), Blink);
        M->SetMorphTarget(TEXT("LidArc"), Lid);
        M->SetMorphTarget(TEXT("Smile"), Smile);
        M->SetMorphTarget(TEXT("Brace"), Brace);
        M->SetMorphTarget(TEXT("Exhale"), Exhale);
        M->SetMorphTarget(TEXT("BrowL"), LeftArch);
        M->SetMorphTarget(TEXT("BrowR"), RightArch);
        M->SetMorphTarget(TEXT("Look"), Gaze);
        M->SetMorphTarget(TEXT("LookUp"), LookUp);
        if (!Athlete)
        {
            M->SetMorphTarget(TEXT("TailX"),
                              .07 * FMath::Sin(Clock * 2.)
                                  + WalkFrac * (.23 + .46 * RunFrac) * FMath::Sin(Phase * 2. * PI + .58));
            M->SetMorphTarget(TEXT("TailZ"),
                              .12 + WalkFrac * (.19 + .23 * RunFrac) * (.59 + .44 * FMath::Sin(Phase * 4. * PI))
                                  + (JumpPhase > 0 ? .31 * FMath::Sin(JumpPhase * PI * 3) : 0));
        }
    }
    Tissue->Weight = K[9] * 1.32f;
    for (auto& B : Tissue->Bindings)
    {
        const int J = int(B.Region);
        const float Size[] = {.09f + .89f * K[0], .22f + .74f * K[2], .16f + .79f * K[4], .15f + .78f * K[3],
                              .09f + .91f * K[1]};
        B.Size = Size[J];
        B.Firmness = K[6];
        B.Damping = K[7];
        B.Support = K[8];
    }
}
void ALabPawn::SetKnob(int32 Slot, float Value)
{
    if (Slot >= 0 && Slot < FShapeSettings::Count)
    {
        Style = -1;
        Profiles[Athlete].Knob[Slot] = FMath::Clamp(Value, 0.f, 1.f);
        bDirty = true;
        if (Slot < 5)
        {
            const int Regions[] = {0, 2, 3, 7, 5};
            if (FocusRegion != Regions[Slot])
            {
                FocusRegion = Regions[Slot];
                for (float& X : Signals)
                    X = 0;
            }
        }
    }
}
void ALabPawn::ShowNote(const FString& Text)
{
    Note = Text;
    MessageTTL = 1.6f;
}
void ALabPawn::Act(int32 Code)
{
    if(Code==70){OpenShore(FShoreLab::Fitting);return;}
    if (Code == 10 || Code == 11)
    {
        if (Code - 10 != Athlete)
        {
            ChangeAvatar(Code - 10);
            bDirty = true;
        }
    }
    else if (Code >= 12 && Code <= 14)
    {
        Preview = Code - 12;
        bPaused = false;
        JumpPhase = -1;
    }
    else if (Code == 15 && JumpPhase < 0)
    {
        JumpPhase = 0;
        bPaused = false;
    }
    else if (Code == 16)
    {
        ReleaseContact(true);
        Tissue->bSimulate = !Tissue->bSimulate;
        Tissue->ResetMotion();
        for (float& Value : Signals)
            Value = 0;
    }
    else if (Code == 17)
        bSlow = !bSlow;
    else if (Code == 18)
    {
        Style = -1;
        Profiles[Athlete] = FShapeSettings(Athlete == 1);
        bDirty = true;
        Tissue->ResetMotion();
        ShowNote(TEXT("Profile reset"));
    }
    else if (Code == 19)
    {
        bPanel = !bPanel;
        if (Drag != -4)
            Drag = -1;
    }
    else if (Code == 20)
    {
        if (bHeadshot)
            ToggleHeadshot();
        FocusSurface(false);
        ReleaseContact(true);
        Orbit = 21;
        Pitch = 5.5;
        TargetZoom = 1;
        Pan = 0;
        bFollow = false;
        At = FVector::ZeroVector;
        Speed = 0;
        Travel = FVector::ZeroVector;
        Heading = 0;
        Tissue->ResetMotion();
    }
    else if (Code == 21)
    {
        bPaused = !bPaused;
        bStepRequested = false;
    }
    else if (Code == 68)
    {
        // Consume once after this frame's pointer and camera input is complete.
        bPaused = true;
        bStepRequested = true;
    }
    else if (Code == 22)
    {
        bFollow = !bFollow;
        Orbit = Heading + (bFollow ? 180 : 15);
    }
    else if (Code == 23)
    {
        ProfileIO(true);
        ShowNote(TEXT("Both profiles saved locally"));
    }
    else if (Code == 24)
    {
        bMeasureNormal = false;
        FocusRegion = (FocusRegion == 0   ? 2
                       : FocusRegion == 2 ? 3
                       : FocusRegion == 3 ? 5
                       : FocusRegion == 5 ? 7
                                          : 0);
        for (float& Value : Signals)
            Value = 0;
    }
    else if (Code == 26)
    {
        if (bHeadshot)
            ToggleHeadshot();
        bCompare = !bCompare;
        Control->SetComponentTickEnabled(bCompare);
        Control->SetVisibility(bCompare);
        for (auto& Value : LastShape)
            Value = 1000.f;
        UpdateMapping();
        UpdateComparison();
    }
    else if (Code == 27)
    {
        Tissue->bNeural = !Tissue->bNeural;
        Tissue->ResetMotion();
        ShowNote(Tissue->bNeural ? TEXT("Neural / FEM approximation") : TEXT("Spring / coupled layers"));
    }
    else if (Code >= 28 && Code <= 30)
        ProfilePreset(Code - 28);
    else if (Code == 71 && Athlete == 0)
        ChooseKit(4);
    else if (Code >= 31 && Code <= 34)
    {
        ChooseKit(Code - 31);
    }
    else if (Code >= 35 && Code <= 38)
        SelectHand(Code - 35);
    else if (Code == 43 || Code == 44)
        SelectHand(Code - 39);
    else if (Code >= 39 && Code <= 42)
        ChangeStage(Code - 39);
    else if (Code == 72)
        ChooseDrape(DrapeChoice == 2 ? 0 : DrapeChoice + 1);
    else if (Code == 73)
    {
        bDrapeWind = !bDrapeWind;
        ShowNote(bDrapeWind ? TEXT("Wind on") : TEXT("Wind off"));
    }
    else if (Code == 45)
        ExportTrace();
    else if (Code >= 46 && Code <= 48)
        SetAngle(Code - 46);
    else if (Code == 57 || (Code == 49 && bHeadshot))
        ToggleHeadshot();
    else if (Code == 49)
        FocusSurface(!bFocused);
    else if (Code == 54)
    {
        bLightPanel = !bLightPanel;
        if (Drag >= 0)
            Drag = -1;
    }
    else if (Code == 69)
        SelectLook((PhotoLook[Stage] + 1) % LookCount);
    else if (Code == 55)
    {
        CurrentLighting() = DefaultLighting(Stage, PhotoLook[Stage]);
        UpdateLights();
        bDirty = true;
        CutView();
        ShowNote(FString::Printf(TEXT("%s lights reset"), LookName()));
    }
    else if (Code == 56)
        SaveStill();
    else if (Code == 59)
    {
        if (!bStrandSupport)
        {
            ShowNote(TEXT("Strands unavailable  /  using fitted hair"));
            return;
        }
        bFibreDetail = !bFibreDetail;
        bDirty = true;
        // If a swim cap already covers the groom, nothing visible changed.
        // Retain the temporal history of the face and fine printed trim.
        if (!HasCap())
            CutView();
        ShowNote(bFibreDetail
                     ? (HasCap() ? TEXT("Remove the cap with 7 to see strands") : TEXT("Individual hair strands"))
                     : TEXT("Fitted hair  /  lower GPU cost"));
    }
    else if (Code == 58)
    {
        if (!GloveReady())
        {
            ShowNote(TEXT("Glove unavailable  /  using cursor"));
            return;
        }
        bDisplayGlove = !bDisplayGlove;
        bDirty = true;
        ShowNote(bDisplayGlove ? (HasHand() ? TEXT("3D glove  /  hover over the athlete")
                                            : TEXT("3D glove  /  select a contact tool"))
                               : TEXT("Compact hand cursor"));
    }
    else if (Code == 53)
        ReplayContact();
    else if (Code == 67)
    {
        Moisture ^= FinishBit();
        ApplyFinish();
        bDirty = true;
        ShowNote(IsWet() ? TEXT("Wet finish  /  skin and fabric") : TEXT("Dry finish  /  skin and fabric"));
    }
    else if (Code == 52)
    {
        if (CapBit() == 0)
        {
            ShowNote(TEXT("Choose a swim kit first"));
            return;
        }
        CapMask ^= CapBit();
        UpdateCap();
        bDirty = true;
        CutView();
    }
    else if (Code == 51)
    {
        if (bLightRoom)
        {
            ShowNote(TEXT("Light session  /  HDR probe only"));
            return;
        }
        LightingMask ^= (1 << Stage);
        bDirty = true;
        CutView();
        ShowNote(UseLumen() ? TEXT("Lumen GI + reflections") : TEXT("HDR probe + studio lights"));
    }
    else if (Code == 25)
    {
        if (!bTest && !bCapture)
            ProfileIO(true);
        if (GetWorld())
            GetWorld()->GetFirstPlayerController()->ConsoleCommand(TEXT("quit"));
    }
}
void ALabPawn::ProfilePreset(int32 Slot)
{
    static constexpr float Values[3][10] = {{.14, .055, .16, .17, .19, .33, .62, .48, .19, .76},
                                            {.62, .21, .56, .89, .76, .81, .82, .39, .22, .78},
                                            {.78, .74, .77, .54, .67, .55, .24, .34, .18, .79}};
    if (Slot < 0 || Slot >= 3)
        return;
    for (int K = 0; K < 10; ++K)
        Profiles[Athlete].Knob[K] = Values[Slot][K];
    Style = Slot;
    bDirty = true;
}
void ALabPawn::UpdateComparison()
{
    const FRotator R(0, Heading - 90, 0);
    const FVector Offset = bCompare ? FRotationMatrix(FRotator(0, Orbit + 180, 0)).GetUnitAxis(EAxis::Y)
                                          * FMath::Clamp(62. * Zoom, 42., 80.)
                                    : FVector::ZeroVector;
    Body->SetRelativeLocationAndRotation(Offset, R);
    if (!bCompare)
        return;
    Control->SetRelativeLocationAndRotation(-Offset, R);
    UStudioAnim* A = Cast<UStudioAnim>(Body->GetAnimInstance());
    UStudioAnim* B = Cast<UStudioAnim>(Control->GetAnimInstance());
    if (A && B)
        B->Transforms = A->Transforms;
}
void ALabPawn::Move(float Dt, FVector Dir, bool Fast)
{
    auto& Lib = Library[Athlete];
    float Ws = Lib.Clips[1].StrideCm / Lib.Clips[1].Seconds;
    float Rs = Lib.Clips[2].StrideCm / Lib.Clips[2].Seconds;
    const bool Walking = !Dir.IsNearlyZero();
    if (Walking)
        Preview = 0;
    if (Walking)
    {
        const double Desired = Dir.Rotation().Yaw;
        Heading = FMath::FixedTurn(Heading, float(Desired), Dt * 390.f);
    }
    FVector Delta = Dir * (Fast ? Rs : Ws);
    Travel = FMath::VInterpConstantTo(Travel, Delta, Dt, Walking ? 830. : 1320.);
    FVector New = ClampCourse(At + Travel * Dt);
    Speed = (New - At).Size() / Dt;
    At = New;
    PeakSpeed = FMath::Max(PeakSpeed, Speed);
    const float Target = Preview == 2 ? Rs : Preview == 1 ? Ws : Speed;
    MotionSpeed = Gain(Target, MotionSpeed, Preview ? 10.f : 16.f, Dt);
    WalkFrac = Smooth(MotionSpeed / (Ws * .93f));
    RunFrac = Smooth((MotionSpeed - Ws) / (Rs - Ws));
    if (WalkFrac > .85f)
        SeenModes |= 1;
    if (RunFrac > .85f)
        SeenModes |= 2;
    if (JumpPhase >= 0)
        SeenModes |= 4;
    if (Speed > 10)
        SeenModes |= 8;
    Phase =
        FMath::Frac(Phase + Dt * MotionSpeed / FMath::Lerp(Lib.Clips[1].StrideCm, Lib.Clips[2].StrideCm, RunFrac));
    if (JumpPhase >= 0)
    {
        JumpPhase += Dt / Lib.Clips[3].Seconds;
        if (JumpPhase >= 1)
            JumpPhase = -1;
    }
}
void ALabPawn::AimAtPortraitLens(float Dt)
{
    // Gaze samples the last completed head pose, never changes the skeleton or picking mesh.
    float Weight = 0.f;
    if (bHeadshot && !bCompare && JointPositions.Num() == 20 && JointRotation.Num() == 20)
    {
        FMinimalViewInfo Lens;
        CalcCamera(0.f, Lens);
        const FVector ViewInMesh = Body->GetComponentTransform().InverseTransformPosition(Lens.Location);
        const FVector Local = JointRotation[5].UnrotateVector(ViewInMesh - EyePosition(0.)).GetSafeNormal();
        // The two eye meshes already converge toward a point ~1.67 m in front of the head.
        // Decline extreme gaze angles; at profile, restore a natural forward fixation.
        const float Facing = Smooth((Local.Y - .797f) / .138f);
        const float Level = Smooth((.328f - FMath::Abs(Local.Z)) / .178f);
        Weight = Facing * Level * PortraitBlend * .965f;
        const float X = FMath::Clamp(float(Local.X / .115), -.968f, .968f);
        const float Y = FMath::Clamp(float((Local.Z - .026) / .085), -.77f, .84f);
        PortraitAim.X = Gain(X, PortraitAim.X, 19.f, Dt);
        PortraitAim.Y = Gain(Y, PortraitAim.Y, 16.f, Dt);
    }
    AimWeight = Gain(Weight, AimWeight, 16.f, Dt);
}
void ALabPawn::Simulate(float Dt)
{
    Clock += Dt;
    if (!Shore || Shore->Mode!=FShoreLab::Exit)Move(Dt, Wanted, bSprint);
    // Integrate frequency, rather than multiplying the entire elapsed time by a changing speed.
    BreathPhase = FMath::Fmod(BreathPhase + Dt * (2.03 + MotionSpeed * .004), 2. * UE_DOUBLE_PI);
    auto& L = Library[Athlete];
    for (int k = 0; k < FShapeSettings::Count; ++k)
        Shape.Knob[k] = Gain(Profiles[Athlete].Knob[k], Shape.Knob[k], 24, Dt);
    AimAtPortraitLens(Dt);
    UpdateMapping();
    auto Pose = L.Clips[0].Sample(Clock / L.Clips[0].Seconds);
    if (WalkFrac > .0001f)
    {
        auto Walk = L.Clips[1].Sample(Phase);
        if (RunFrac > .0001f)
            Walk.Mix(L.Clips[2].Sample(Phase), RunFrac);
        Pose.Mix(Walk, WalkFrac);
    }
    if (JumpPhase >= 0)
    {
        Pose.Mix(L.Clips[3].Sample(JumpPhase, false), Smooth(JumpPhase / .122f) * Smooth((1 - JumpPhase) / .165f));
    }
    // Slight shoulder abduction and wider stance for larger limb/waist presets.
    const float* K = Shape.Knob;
    const double RunArm =
        RunFrac * (JumpPhase < 0 ? 1. : 1. - Smooth(JumpPhase / .122f) * Smooth((1 - JumpPhase) / .165f));
    const auto Fit = afterform::armFit(Athlete, K, RunArm);
    for (int S = 0; S < 2; ++S)
    {
        const double Sign = S ? -1 : 1;
        const FQuat Out(FVector::YAxisVector, -Sign * Fit.width);
        const FQuat Swing = FQuat(FVector::UpVector, -Sign * Fit.steer) * Out;
        int Arm = S ? 14 : 7;
        for (int J = Arm; J <= Arm + 2; ++J)
            Pose.Rotation[J] = (J == Arm ? Out : Swing) * Pose.Rotation[J];
        FQuat Leg(FVector::YAxisVector, -Sign * .042 * FMath::Max(0.f, K[4] - .29f));
        Pose.Rotation[S ? 17 : 10] = Leg * Pose.Rotation[S ? 17 : 10];
    }
    auto* Anim = Cast<UStudioAnim>(Body->GetAnimInstance());
    if (!Anim)
    {
        UE_LOG(LogTemp, Error, TEXT("AF no anim instance"));
        return;
    }
    Pose.Translation.Z -= L.PlacementError(Pose, Kits[Athlete] >= 2);
    if (bCapture)
        MaxSupportError = FMath::Max(MaxSupportError, FMath::Abs(L.PlacementError(Pose, Kits[Athlete] >= 2)));
    const float Ease = (1.f - WalkFrac) * (JumpPhase < 0 ? 1.f : 0.f);
    Pose.Rotation[5] =
        (FQuat(FRotator(.45 * FMath::Sin(Clock * 1.52) * Ease, 2.1 * FMath::Sin(Clock * .76) * Ease, 0))
         * Pose.Rotation[5])
            .GetNormalized();
    TickContact(Dt);
    BalancePose(Pose, Dt);
    if(Shore)Shore->PrePose(Pose,Dt);
    L.Evaluate(Pose, Anim->Transforms, JointPositions);
    JointRotation = Pose.Rotation;
    const FQuat Turn = FRotator(0., Heading - 90., 0.).Quaternion();
    TArray<FAfterformSample, TInlineAllocator<12>> Sample;
    for (int I = 0; I < Tissue->Bindings.Num(); ++I)
    {
        const auto& B = Tissue->Bindings[I];
        const int J = AnchorIndices[I];
        const FVector Centre = JointPositions[J] + Pose.Rotation[J].RotateVector(B.Offset);
        FVector Extra = FVector::ZeroVector;
        if (Held.Valid() && Held.Region >= 0)
        {
            double Mix = I == Held.Region ? 1.
                         : ((I == 0 && Held.Region == 1) || (I == 1 && Held.Region == 0)
                            || (I == 3 && Held.Region == 4) || (I == 4 && Held.Region == 3))
                             ? .14
                             : 0.;
            Extra = (Turn * Pose.Rotation[J]).UnrotateVector(LoadVector) * Mix;
        }
        if(Shore && Shore->Loads.IsValidIndex(I))Extra+=(Turn*Pose.Rotation[J]).UnrotateVector(Shore->Loads[I]);
        Sample.Add(FAfterformSample{At + Turn.RotateVector(Centre), Turn * Pose.Rotation[J], Extra});
    }
    Tissue->Advance(Dt, Sample);
    if(Shore)Shore->Simulate(Dt);
    PeakJump = FMath::Max(PeakJump, float(Pose.Translation.Z));
    CamLift = Gain(FMath::Max(0., .78 * Pose.Translation.Z - 2.), CamLift, 14, Dt);
    for (int I = 0; I < 9; ++I)
        MaxDisplacement = FMath::Max(MaxDisplacement, float(Tissue->GetOffset(I).Size()));
    if (Held.Valid())
        HandHistory = 2.15f;
    else if (bMeasureNormal && (HandHistory -= Dt) <= 0)
    {
        bMeasureNormal = false;
        for (float& X : Signals)
            X = 0;
    }
    if (!bCapture || ViewFrame >= 0)
        SampleHistory();
    GraphTime += Dt;
    if (GraphTime >= 1. / 60.)
    {
        GraphTime -= 1. / 60.;
        Signals[Cursor] = Readout();
        Cursor = (Cursor + 1) % 125;
    }
}
float ALabPawn::Readout() const
{
    if (bMeasureNormal && HasHand())
        return Held.Valid() ? float(Pressure.Dot(Held.Normal) * 10.) : 0.f;
    return float(Tissue->GetOffset(FocusRegion).Z * 10.);
}
void ALabPawn::CalcCamera(float Dt, FMinimalViewInfo& V)
{
    if (Shoal)
    {
        Shoal->Camera(V);
        return;
    }
    const float Aspect = FMath::Max(1.f, ScreenWidth / FMath::Max(ScreenHeight, 1.f));
    if (Cowl)
    {
        Cowl->Camera(V, Aspect);
        return;
    }
    V.FOV = 2.f * FMath::RadiansToDegrees(FMath::Atan(.224f * Aspect));
    V.AspectRatioAxisConstraint = EAspectRatioAxisConstraint::AspectRatio_MaintainXFOV;
    V.Rotation = FRotator(-Pitch, Orbit + 180, 0);
    const FVector ToRight = FRotationMatrix(V.Rotation).GetUnitAxis(EAxis::Y);
    const float Height = (Athlete ? 91.f : 84.f) - 4.5f * PanelShift + Pan + CamLift
                         + FMath::Max(0.f, 1.f - Zoom) * (Athlete ? 79.f : 72.f);
    const float Dist = FMath::Max(140.f, (bCompare ? 579.f : Athlete ? 543.f : 510.f) * Zoom);
    const float Lens = FMath::Lerp(1.f, .691f, PortraitBlend);
    CameraSpan = Dist * .448f * Lens;
    FVector Center =
        At + FVector(0, 0, Height)
        - ToRight * (.224f * Dist * Aspect * PanelShift * ((bCompare ? 74.f : 146.f) * ControlScale / ScreenWidth));
    if (FocusBlend > 0.f)
    {
        const FVector Aim = FRotator(0, Heading - 90, 0).RotateVector(FocusLocal);
        const FVector Target = At + FVector(bCompare ? 0. : Aim.X, bCompare ? 0. : Aim.Y, Aim.Z + CamLift + Pan);
        Center = FMath::Lerp(Center, Target, double(FocusBlend));
    }
    const bool HasEyes = Body && JointPositions.Num() == 20 && JointRotation.Num() == 20 && !bCompare;
    if (HasEyes && PortraitBlend > 0.f)
    {
        // Orbit about the cranium, not the nose. Keep the eyes in the upper
        // part of the frame through a stride and when changing athletes.
        FVector Mid = EyePosition(0.) - JointRotation[5].RotateVector(FVector(0, 6.7, 0));
        Mid = Body->GetComponentTransform().TransformPosition(Mid);
        Mid.Z += Pan - (Athlete ? 6.8 : 6.2);
        Mid -= ToRight * (.224 * Dist * Aspect * Lens * PanelShift * 117. * ControlScale / ScreenWidth);
        Center = FMath::Lerp(Center, Mid, double(PortraitBlend));
    }
    V.Location = Center - V.Rotation.Vector() * Dist;
    V.Location.Z = FMath::Max(12., V.Location.Z);
    if (Stage == 0)
    {
        V.Location.X = FMath::Clamp(V.Location.X, -2150., 2150.);
        V.Location.Y = FMath::Clamp(V.Location.Y, -1030., 1030.);
    }
    if (Stage == 1 || Stage == 3)
        V.Location = V.Location.GetClampedToMaxSize2D(Stage == 1 ? 1626. : 1095.);
    // Preserve the vertical framing as the camera approaches a wall.
    const float ActualDist = FMath::Max(128.f, float(FVector::Distance(Center, V.Location)));
    V.FOV = 2.f * FMath::RadiansToDegrees(FMath::Atan(.224f * Aspect * Dist * Lens / ActualDist));
    V.Rotation = (Center - V.Location).Rotation();
    V.bConstrainAspectRatio = false;
    V.PerspectiveNearClipPlane = 3.f;
    V.PostProcessBlendWeight = 1.f;
    auto& PP = V.PostProcessSettings;
    PP.bOverride_DynamicGlobalIlluminationMethod = true;
    PP.DynamicGlobalIlluminationMethod =
        UseLumen() ? EDynamicGlobalIlluminationMethod::Lumen : EDynamicGlobalIlluminationMethod::None;
    PP.bOverride_ReflectionMethod = true;
    PP.ReflectionMethod = UseLumen() ? EReflectionMethod::Lumen : EReflectionMethod::None;
    PP.bOverride_LumenSceneLightingQuality = true;
    PP.LumenSceneLightingQuality = 1.25f;
    PP.bOverride_LumenFinalGatherQuality = true;
    PP.LumenFinalGatherQuality = 1.25f;
    PP.bOverride_VignetteIntensity = true;
    PP.VignetteIntensity = .30f;
    PP.bOverride_DepthOfFieldFocalDistance = true;
    PP.DepthOfFieldFocalDistance = FVector::Dist(Center, V.Location) - 5.f;
    if (HasEyes && Zoom < .65f)
    {
        const auto& Transform = Body->GetComponentTransform();
        const FVector Near = Transform.TransformPosition(EyePosition(0.));
        const float HeightError = FMath::Abs(Near.Z - Center.Z);
        const float Strength = Smooth((.65f - Zoom) / .22f) * Smooth((21.f - HeightError) / 9.f);
        const auto AxisDepth = [&](double Side)
        { return (Transform.TransformPosition(EyePosition(Side)) - V.Location).Dot(V.Rotation.Vector()); };
        // The lens focuses along the optical axis. Aim at the nearer iris, not
        // the Euclidean distance to the joint or the centre of the torso.
        const float Distance = float(FMath::Min(AxisDepth(-1.), AxisDepth(1.))) - 1.08f;
        if (Distance > 12.f)
            PP.DepthOfFieldFocalDistance = FMath::Lerp(PP.DepthOfFieldFocalDistance, Distance, Strength);
    }
    PP.bOverride_DepthOfFieldFstop = true;
    PP.DepthOfFieldFstop = FMath::Lerp(4.0f, 2.4f, FMath::Clamp(Zoom, 0.f, 1.f));
    PP.bOverride_DepthOfFieldSensorWidth = true;
    PP.DepthOfFieldSensorWidth = 32.f;
    PP.bOverride_AutoExposureBias = true;
    PP.AutoExposureBias = Stage == 0   ? (UseLumen() ? -.095f : -.22f)
                          : Stage == 1 ? (UseLumen() ? -.32f : -.095f)
                          : Stage == 2 ? (UseLumen() ? -.36f : -.22f)
                          : UseLumen() ? -.08f
                                       : .07f;
    PP.AutoExposureBias += CurrentLighting().Exposure();
    PP.bOverride_BloomIntensity = true;
    PP.BloomIntensity = .14f;
    PP.bOverride_ColorSaturation = true;
    PP.ColorSaturation = FVector4(1., 1., 1., Stage == 1 ? .94 : .97);
    PP.bOverride_AmbientOcclusionIntensity = true;
    PP.AmbientOcclusionIntensity = 1.16f;
    if(Shore&&Shore->bReady)Shore->FrameCamera(V,Aspect);
}
void ALabPawn::Tick(float RealDt)
{
    Super::Tick(RealDt);
    if (!bReady)
    {
        // A broken direct studio start has no room controls to handle Escape.
        if (!bCapture && !bTest)
            if (const auto* PC = Cast<APlayerController>(GetController()); PC && PC->IsInputKeyDown(EKeys::Escape))
                FPlatformMisc::RequestExit(false);
        return;
    }
    if (bLoading)
    {
        ++LoadingFrames;
        bool Pending = FShaderPipelineCache::NumPrecompilesRemaining() > 0
                       || PipelineStateCache::NumActivePrecacheRequests() > 0;
        SettleFrames = Pending ? 0 : SettleFrames + 1;
        const double Elapsed = FPlatformTime::Seconds() - StartTime;
        if ((SettleFrames >= 14 && Elapsed > .82) || Elapsed > 12.)
        {
            bLoading = false;
            UE_LOG(LogTemp, Display, TEXT("AF warm %.2fs %d frames"), Elapsed, LoadingFrames);
        }
        else
            return;
    }
    LoadFade = FMath::Max(0.f, LoadFade - RealDt * 3.1f);
    if (!StillPath.IsEmpty()
        && (!FScreenshotRequest::IsScreenshotRequested() || FPlatformTime::Seconds() - StillRequestedAt > 3.0))
    {
        ShowNote(IFileManager::Get().FileSize(*StillPath) > 0 ? TEXT("PNG saved  /  Stills")
                                                              : TEXT("Could not save PNG"));
        StillPath.Reset();
    }
    SyncDrape(RealDt);
    if (Shoal)
    {
        MessageTTL = FMath::Max(0.f, MessageTTL - RealDt);
        if (!bCapture)
            if (auto* PC = Cast<APlayerController>(GetController()))
                Shoal->Input(PC);
        if (Shoal->bExit) CloseShoal();
        else Shoal->Tick(RealDt);
        return;
    }
    if (Cowl)
    {
        MessageTTL = FMath::Max(0.f, MessageTTL - RealDt);
        if (auto* PC = Cast<APlayerController>(GetController()))
            Cowl->Input(PC);
        if (Cowl->bExit)
            CloseCowl();
        else
            Cowl->Tick(RealDt);
        return;
    }
    if (bMeasurePerformance && ViewFrame >= 0)
    {
        double Now = FPlatformTime::Seconds();
        if (LastMark > 0){
            Intervals.Add((Now - LastMark) * 1000.);
            if(Shore)Shore->Intervals.Add(Intervals.Last());
        }
        LastMark = Now;
    }
    const bool ReachedTime=Shore&&bMeasurePerformance&&Shore->MeasureSeconds>0&&Shore->Seconds>=Shore->MeasureSeconds;
    if (bCapture && (ViewFrame >= RecordFrames||ReachedTime))
    {
        if (!FScreenshotRequest::IsScreenshotRequested())
        {
            FString Report = FString::Printf(TEXT("{\"frames\":%d,\"athletes\":%u,\"modes\":%u,\"peak_cm\":%.5f,"
                                                  "\"jump_cm\":%.5f,\"speed_cm_s\":%.5f,\"x\":%.4f,\"y\":%.4f}"),
                                             ShotCount, SeenAthletes, SeenModes, MaxDisplacement, PeakJump,
                                             PeakSpeed, At.X, At.Y);
            Report.RemoveFromEnd(TEXT("}"));
            Report += FString::Printf(TEXT(",\"contacts\":%d,\"contact_types\":%u,\"regions\":%u,\"max_local_cm\":%"
                                           ".5f,\"released_cm\":%.5f,\"kits\":%u,\"model\":\"%s\"}"),
                                      ContactCount, ContactTypes, ContactRegions, MaxIndent, MaxReleased,
                                      ClothingSeen, Tissue->bNeural ? TEXT("Neural") : TEXT("Spring"));
            Report.RemoveFromEnd(TEXT("}"));
            Report += FString::Printf(TEXT(",\"locations\":%u,\"support_residual_cm\":%.8f,\"posture_cm\":%.4f}"),
                                      StageSeen, MaxSupportError, PeakBalance);
            Report.RemoveFromEnd(TEXT("}"));
            Report += FString::Printf(TEXT(",\"bindings_ok\":%s,\"width\":%d,\"height\":%d,\"profile_checks\":%d}"),
                                      bBindingsVerified ? TEXT("true") : TEXT("false"), int(ScreenWidth),
                                      int(ScreenHeight), ProfileChecks);
            if (bMeasurePerformance && !Intervals.IsEmpty())
            {
                Intervals.Sort();
                double Sum = 0;
                for (double Frame : Intervals)
                    Sum += Frame;
                auto AtQ = [&](double Q) { return Intervals[int32((Intervals.Num() - 1) * Q)]; };
                Report.RemoveFromEnd(TEXT("}"));
                Report +=
                    FString::Printf(TEXT(",\"elapsed_s\":%.5f,\"fps_average\":%.2f,\"median_ms\":%.3f,\"p95_ms\":%."
                                         "3f,\"p99_ms\":%.3f,\"slowest_ms\":%.3f,\"frame_samples\":%d}"),
                                    Sum / 1000., Intervals.Num() * 1000. / Sum, AtQ(.5), AtQ(.95), AtQ(.99),
                                    Intervals.Last(), Intervals.Num());
            }
            Report.RemoveFromEnd(TEXT("}"));
            Report += FString::Printf(TEXT(",\"sweep_errors\":%d}"), SweepErrors);
            Report.RemoveFromEnd(TEXT("}"));
            Report += FString::Printf(TEXT(",\"sole_occlusion\":%s,\"sole_samples\":%d,\"sole_peak\":%.5f,\"sole_"
                                           "flight\":%.5f,\"lenses\":%d}"),
                                      Patches.Num() == 8 ? TEXT("true") : TEXT("false"), SoleSamples, SolePeak,
                                      SoleFlight, EyeLights.Num());
            Report.RemoveFromEnd(TEXT("}"));
            Report += FString::Printf(TEXT(",\"peak_readouts\":%d,\"focus_count\":%d,\"orbit_views\":%d,\"local_"
                                           "peaks\":[%.5f,%.5f,%.5f,%.5f,%.5f]}"),
                                      PeakReadouts, FocusCount, ViewBits, PeakByTool[0], PeakByTool[1],
                                      PeakByTool[2], PeakByTool[3], PeakByTool[4]);
            Report.RemoveFromEnd(TEXT("}"));
            Report += FString::Printf(TEXT(",\"lighting\":\"%s\",\"lumen_rooms\":%d}"),
                                      UseLumen() ? TEXT("Lumen") : TEXT("HDR"), LightingMask);
            Report.RemoveFromEnd(TEXT("}"));
            Report += FString::Printf(TEXT(",\"glove_ready\":%s,\"glove_frames\":%d,\"glove_tools\":%u}"),
                                      GloveReady() ? TEXT("true") : TEXT("false"), GloveFrames, GloveTools);
            Report.RemoveFromEnd(TEXT("}"));
            Report += FString::Printf(TEXT(",\"lid_arc\":%.5f,\"eye_azimuth\":%.5f,\"eye_elevation\":%.5f}"),
                                      Body->GetMorphTarget(TEXT("LidArc")), Body->GetMorphTarget(TEXT("Look")),
                                      Body->GetMorphTarget(TEXT("LookUp")));
            Report.RemoveFromEnd(TEXT("}"));
            Report +=
                FString::Printf(TEXT(",\"strands_ready\":%s,\"strand_curves\":%u,\"strand_frames\":%d}"),
                                bStrandSupport ? TEXT("true") : TEXT("false"), CurveCounts[Athlete], StrandFrames);
            Report.RemoveFromEnd(TEXT("}"));
            Report += FString::Printf(TEXT(",\"wet_finish\":%s,\"corneal_lens\":%s}"),
                                      IsWet() ? TEXT("true") : TEXT("false"),
                                      bGlint && !bLensReference ? TEXT("true") : TEXT("false"));
            Report.RemoveFromEnd(TEXT("}"));
            Report += FString::Printf(TEXT(",\"pupil_scale\":%.5f,\"pool_time_lock\":%s}"), PupilScale,
                                      PoolSurface ? TEXT("true") : TEXT("false"));
            Report.RemoveFromEnd(TEXT("}"));
            Report += FString::Printf(TEXT(",\"expression_ready\":%s,\"expression_peak\":%.5f}"),
                                      bEffortReady ? TEXT("true") : TEXT("false"), ExpressionPeak);
            Report.RemoveFromEnd(TEXT("}"));
            Report += FString::Printf(
                TEXT(",\"brow_ready\":%s,\"brow_peak\":%.5f,\"brow_split\":%.5f,\"light_look\":%d}"),
                bBrowReady ? TEXT("true") : TEXT("false"), BrowPeak, BrowSplit, PhotoLook[Stage]);
            Report.RemoveFromEnd(TEXT("}"));
            Report += FString::Printf(TEXT(",\"repeat_of_ms\":%d,\"returns_ms\":["), RepeatOfMs);
            for (int32 I = 0; I < CapturedReturns.Num(); ++I)
                Report.Appendf(TEXT("%s%d"), I ? TEXT(",") : TEXT(""), CapturedReturns[I]);
            Report += TEXT("]}");
            if(Shore)Shore->Report(Report);
            if (!bMeasurePerformance && !bProbe)
                SaveHistory(FPaths::ProjectSavedDir() / TEXT("Takes") / Take / TEXT("series.csv"));
            FFileHelper::SaveStringToFile(
                Report, *(FPaths::ProjectSavedDir() / TEXT("Takes") / Take / TEXT("report.json")));
            UE_LOG(LogTemp, Display, TEXT("AF END %s"), *Report);
            FPlatformMisc::RequestExit(false);
        }
        return;
    }
    float Dt = (bCapture && !bMeasurePerformance) ? 1.f / FPS : FMath::Min(.08f, RealDt);
    if (bCapture || bTest || bDemo || bStudy)
        RecordStep();
    else if (auto* PC = Cast<APlayerController>(GetController()))
        Input(PC);
    if (Shoal || Cowl) return;
    UpdateHand(Dt);
    // Keep absolute input active while dragging. Hiding the player cursor toggles SDL's
    // relative mode and can warp the next click to the center of the viewport on Linux.
    if (!bCapture)
        if (auto* PC = Cast<APlayerController>(GetController()))
        {
            PC->bShowMouseCursor = true;
            PC->CurrentMouseCursor = bShowHand ? EMouseCursor::Crosshairs : EMouseCursor::Default;
        }
    if (bStepRequested)
    {
        bStepRequested = false;
        // Advance exactly one 30 Hz review frame, even in slow motion. Preserve
        // the sub-step remainder for normal playback after resuming.
        for (int32 Sample = 0; Sample < 4; ++Sample)
            Simulate(Step);
        ShowNote(FString::Printf(TEXT("Paused   /   %.3f s    +1 frame"), Clock));
    }
    else if (!bPaused)
    {
        Accumulator += Dt * (bSlow ? .35 : 1.);
        while (Accumulator + 1.e-8 >= Step)
        {
            Simulate(Step);
            Accumulator -= Step;
        }
    }
    else
    {
        for (int k = 0; k < FShapeSettings::Count; ++k)
            Shape.Knob[k] = Profiles[Athlete].Knob[k];
        UpdateMapping();
    }

    SetActorLocation(At);
    UpdateComparison();
    Tissue->Apply();
    ApplySurface();
    UpdateSurfaceLight(Dt);
    // Freeze and slow the ripples with the athlete, including repeatable A/B takes.
    if (PoolSurface)
        PoolSurface->SetScalarParameterValue(TEXT("PoolTime"), float(Clock));
    UpdateFibreLayer();
    if(Shore)Shore->Presentation();
    FocusBlend = Gain(bFocused ? 1.f : 0.f, FocusBlend, 13, Dt);
    PortraitBlend = Gain(bHeadshot ? 1.f : 0.f, PortraitBlend, 13, Dt);
    if (PortraitBlend < .0001f)
        PortraitBlend = 0.f;
    Zoom = Gain(TargetZoom, Zoom, 13, Dt);
    PanelShift = Gain(bPanel ? 1 : 0, PanelShift, 15, Dt);
    DrawGlove();
    MessageTTL -= Dt;
    if ((bMeasurePerformance || bProbe) && ViewFrame >= 0)
        ShotCount++;
    if (bCapture && ViewFrame >= 0 && !bMeasurePerformance && !bProbe)
    {
        FString Dir = FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Takes") / Take);
        FString Filename = Dir / FString::Printf(TEXT("frame%05d.png"), ViewFrame);
        FScreenshotRequest::RequestScreenshot(Filename, false, false);
        ShotCount++;
        if (ViewFrame % 30 == 0)
        {
            UE_LOG(LogTemp, Display, TEXT("AF frame %d; head %s; offset %f; loc %s"), ViewFrame,
                   *Body->GetSocketLocation(TEXT("head")).ToString(), Readout(), *At.ToString());
        }
    }
    ++ViewFrame;
}
