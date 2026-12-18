#include "ShoreLab.h"
#include "ShorePool.h"
#include "Camera/CameraTypes.h"
#include "Components/SkeletalMeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Engine/World.h"
#include "Engine/SkeletalMesh.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/ScopeExit.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "DynamicRHI.h"
#include "HAL/PlatformMemory.h"
#include "HAL/FileManager.h"
#include "Misc/DateTime.h"

bool ALabPawn::OpenShore(int32 Mode)
{
    if (!bReady)
        return false;
    if (Shore)
        return Shore->Action(FShoreLab::Pool + Mode);
    if (bDirty && !bCapture && !bDemo && !bTest)
        ProfileIO(true);
    Shore = MakeShared<FShoreLab>(*this);
    if (!Shore->Init(Mode))
    {
        CloseShore();
        ShowNote(TEXT("Check Shore materials and clothing patterns"));
        return false;
    }
    return true;
}
void ALabPawn::CloseShore()
{
    if (!Shore)
        return;
    Shore->Cleanup();
    Shore.Reset();
    ShoreObjects.Reset();
}
FShoreLab::FShoreLab(ALabPawn& L) : Lab(L)
{
    Restore = {{L.Kits[0], L.Kits[1]},
               L.CapMask,
               L.Moisture,
               L.LightingMask,
               L.Athlete,
               L.Stage,
               L.HandMode,
               L.Preview,
               {L.PhotoLook[0], L.PhotoLook[1], L.PhotoLook[2], L.PhotoLook[3]},
               L.bDisplayGlove,
               L.bPanel,
               L.bSlow,
               L.bPaused,
               L.Tissue->bSimulate,
               L.bFibreDetail,
               L.bCompare,
               L.Heading,
               L.Orbit,
               L.Pitch,
               L.Pan,
               L.TargetZoom,
               L.At,
               {L.Profiles[0], L.Profiles[1]}};
}
UMaterialInstanceDynamic* FShoreLab::Mat(const TCHAR* Name)
{
    FString Location = FString::Printf(TEXT("/Game/Hall/Shore/M_%s.M_%s"), Name, Name);
    auto* Parent = LoadObject<UMaterialInterface>(nullptr, *Location);
    if (!Parent)
        return nullptr;
    auto* Artist = UMaterialInstanceDynamic::Create(Parent, &Lab);
    Lab.ShoreObjects.Add(Artist);
    return Artist;
}
UProceduralMeshComponent* FShoreLab::Part()
{
    auto* M = NewObject<UProceduralMeshComponent>(&Lab);
    Lab.ShoreObjects.Add(M);
    M->SetMobility(EComponentMobility::Movable);
    M->SetAbsolute(true, true, true);
    M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    M->SetGenerateOverlapEvents(false);
    M->SetCanEverAffectNavigation(false);
    M->RegisterComponent();
    return M;
}
bool FShoreLab::Init(int32 Which)
{
    const TCHAR* Cmd = FCommandLine::Get();
    Mode = FMath::Clamp(Which, 0, 4);
    FParse::Value(Cmd, TEXT("AFClosure="), Fastening);
    Fastening = FMath::Clamp(Fastening, 0, 2);
    FParse::Value(Cmd, TEXT("AFQuality="), Level);
    Level = FMath::Clamp(Level, 1, 3);
    FParse::Value(Cmd, TEXT("AFBudget="), Budget);
    Budget = FMath::Clamp(Budget, 0, 100000);
    FParse::Value(Cmd, TEXT("AFLens="), Lens);
    Lens = FMath::Clamp(Lens, 0, Mode == Exit ? 6 : 5);
    bBaseline = FParse::Param(Cmd, TEXT("AFReference"));
    bTechnical = FParse::Param(Cmd, TEXT("AFShell"));
    bFeedback = !FParse::Param(Cmd, TEXT("AFOneWay"));
    bWind = FParse::Param(Cmd, TEXT("AFBreeze"));
    bWet = FParse::Param(Cmd, TEXT("AFWet"));
    bDebug = FParse::Param(Cmd, TEXT("AFShowGuides"));
    bDemo = FParse::Param(Cmd, TEXT("AFPerform"));
    bCheckCords = Lab.bCapture && !Lab.bMeasurePerformance && FParse::Param(Cmd, TEXT("AFCheckCord"));
    if (Lab.bMeasurePerformance && FParse::Value(Cmd, TEXT("AFMeasureSeconds="), MeasureSeconds))
        MeasureSeconds = FMath::IsFinite(MeasureSeconds) ? FMath::Clamp(MeasureSeconds, 0.f, 120.f) : 0.f;
    if (FParse::Param(Cmd, TEXT("AFNoCloth")))
        Mask &= ~af::Fabric;
    if (FParse::Param(Cmd, TEXT("AFNoGuides")))
        Mask &= ~af::Guides;
    if (FParse::Param(Cmd, TEXT("AFNoWater")))
        Mask &= ~af::Water;
    if (FParse::Param(Cmd, TEXT("AFOff")))
        Mask &= ~af::Tissue;
    float Rate = 1.f;
    FParse::Value(Cmd, TEXT("AFPlayRate="), Rate);
    MotionFactor = FMath::Clamp(Rate, .1f, 2.f);
    if (Lab.bCompare)
        Lab.Act(26);
    if (Lab.bHeadshot)
        Lab.ToggleHeadshot();
    Lab.FocusSurface(false);
    Lab.bDisplayGlove = false;
    Lab.SelectHand(0);
    Lab.bShowHand = false;
    Lab.bFollow = false;
    Lab.Drag = -1;
    Lab.CapMask = 0;
    Lab.Moisture = 0;
    Lab.bPanel = !Lab.bNoPanel;
    Lab.PanelShift = Lab.bPanel ? 1 : 0;
    Lab.Profiles[0] = FShapeSettings(false);
    Lab.Profiles[1] = FShapeSettings(true);
    Lab.Kits[0] = Lab.Kits[1] = 2;
    bSmooth = !FParse::Param(Cmd, TEXT("AFMasked"));
    bTransmit = !FParse::Param(Cmd, TEXT("AFOpaque"));
    Cape = Mat(TEXT("Cape"));
    Jersey = Mat(TEXT("Vest"));
    Veil = Mat(TEXT("Voile"));
    Scalp = Mat(TEXT("Scalp"));
    Fibre = Mat(TEXT("Fibres"));
    Gold = Mat(TEXT("Zip"));
    Line = Mat(TEXT("Cord"));
    Tape = Mat(TEXT("Carbon"));
    Mint = Mat(TEXT("Accent"));
    Marker = Mat(TEXT("Indicator"));
    if (!Jersey || !Scalp || !Fibre || !Gold || !Line || !Tape || !Mint || !Marker)
        return false;
    Tail = NewObject<UAfterformGuideComponent>(&Lab);
    Lab.ShoreObjects.Add(Tail);
    Tail->RegisterComponent();
    Locks = Part();
    Locks->SetMaterial(0, Fibre);
    Locks->SetMaterial(1, Tape);
    Locks->SetMaterial(2, Mint);
    Hand = Part();
    Hand->SetMaterial(0, Marker);
    Hand->SetMaterial(1, Tape);
    Bones.SetNum(20);
    Loads.Init(FVector::ZeroVector, 9);
    bool RequestCape = FParse::Param(Cmd, TEXT("AFCape"));
#if WITH_EDITOR
    FString Requested;
    if (FParse::Value(Cmd, TEXT("AFPattern="), Requested))
    {
        PatternStem = Requested;
        RequestCape = true;
    }
#endif
    if (RequestCape && Mode == Fitting)
        Lab.Athlete = 0;
    if (!LoadAthlete())
        return false;
    if (RequestCape && Mode == Fitting && !FitPattern(true))
        UE_LOG(LogTemp, Warning, TEXT("AF unavailable garment: check origin, named bones and paired seam"));
    if (!Location())
        return false;
    Restart();
    bReady = true;
    UE_LOG(LogTemp, Display, TEXT("AF Shore ready: %s"), *Status());
    return true;
}
bool FShoreLab::Location()
{
    return SwitchStudy(Mode, Lab.Athlete);
}
bool FShoreLab::SwitchStudy(int32 NextMode, int32 NextAthlete)
{
    // Validate the requested wearer's ascent before touching the live track or outfit.
    TArray<FShorePool::FSample> Motion;
    if (NextMode == Exit && !FShorePool::ReadMotion(NextAthlete, Motion))
    {
        Lab.ShowNote(TEXT("Missing optional ascent motion"));
        return false;
    }
    const bool PoolView = NextMode == Exit || NextMode == Run;
    auto NextHall = Hall;
    const int32 FirstPin = Lab.ShoreObjects.Num();
    bool RoomReady = true;
    if (PoolView && !NextHall)
    {
        NextHall = MakeShared<FShorePool>(*this);
        RoomReady = NextHall->Setup();
    }
    const int32 Previous = Lab.Athlete;
    const bool WasPaused = Lab.bPaused;
    const bool ChangeWearer = Previous != NextAthlete;
    const bool NeedVest = bArtist && NextMode != Fitting;
    if (RoomReady && ChangeWearer)
        Wear(NextAthlete);
    if (!RoomReady || ((ChangeWearer || NeedVest) && !FitPattern(false)))
    {
        if (Lab.Athlete != Previous)
        {
            Wear(Previous);
            SetLayers();
            Lab.bPaused = WasPaused;
        }
        // Setup pins materials as well as registered components, even on partial failure.
        while (Lab.ShoreObjects.Num() > FirstPin)
            if (auto* C = Cast<UActorComponent>(Lab.ShoreObjects.Pop().Get()))
                C->DestroyComponent();
        Lab.ShowNote(RoomReady ? TEXT("Check pattern and rig") : TEXT("Check pool assets"));
        return false;
    }
    Hall = MoveTemp(NextHall);
    Mode = NextMode;
    if (Mode == Exit)
    {
        Hall->Frames = MoveTemp(Motion);
        Hall->Rate = FShorePool::MotionRate;
    }
    else if (Hall && ChangeWearer)
        Hall->Frames.Reset();
    Lab.ChangeStage(PoolView ? 2 : 3, false);
    if (Hall)
        Hall->Mount(PoolView);
    return true;
}
void FShoreLab::Wear(int32 Who)
{
    if (SavedHair)
        Lab.Body->SetMaterial(4, SavedHair);
    Lab.ChangeAvatar(Who);
    Lab.Shape = Lab.Profiles[Lab.Athlete];
    Lab.Body->SetMaterial(4, nullptr);
    SavedHair = Lab.Athletes[Lab.Athlete]->GetMaterials()[4].MaterialInterface;
    Lab.Body->SetMaterial(4, SavedHair);
    if (SavedHair)
        Lab.ShoreObjects.AddUnique(SavedHair);
}
bool FShoreLab::LoadAthlete()
{
    Wear(Lab.Athlete);
    return FitPattern(false);
}
bool FShoreLab::FitPattern(bool Artist)
{
    if (Artist && (!Cape || Lab.Athlete != 0 || Mode != Fitting))
        return false;
    const FString Name = Artist ? PatternStem : (Lab.Athlete ? TEXT("Theo") : TEXT("Mira"));
    // Fit can succeed on garments without a closure or with bones outside the pose library.
    // Stage the component until the sample-specific checks pass; never refit the old cloth on failure.
    auto* Candidate = NewObject<UAfterformGarmentComponent>(&Lab);
    Candidate->bAutoBind = false;
    Candidate->bManualClock = true;
    Candidate->TapeMaterial = Tape;
    Candidate->FastenerMaterial = Gold;
    Candidate->CordMaterial = Line;
    if (Garment)
    {
        Candidate->Closure = Garment->Closure;
        Candidate->Quality = Garment->Quality;
        Candidate->Overlay = Garment->Overlay;
    }
    Candidate->RegisterComponent();
    ON_SCOPE_EXIT
    {
        if (Garment != Candidate)
            Candidate->DestroyComponent();
    };
    if (!Candidate->Fit(Lab.Body, Name, Artist ? Cape : Jersey))
        return false;
    const auto& Data = Candidate->Source();
    if (Data.vertices.empty() || Data.seam.size() < 2)
        return false;
    TArray<int32> Mapped;
    for (const std::string& Bone : Data.bones)
    {
        int Id = Lab.Library[Lab.Athlete].Index(FName(UTF8_TO_TCHAR(Bone.c_str())));
        if (!Bones.IsValidIndex(Id))
            return false;
        Mapped.Add(Id);
    }
    if (Garment)
    {
        Lab.ShoreObjects.RemoveSingle(Garment);
        Garment->DestroyComponent();
    }
    Garment = Candidate;
    Lab.ShoreObjects.Add(Garment);
    PatternBones = MoveTemp(Mapped);
    ClothPose.SetNum(PatternBones.Num());
    HemThreshold = Data.vertices.front().rest.z;
    for (auto& Node : Data.vertices)
        HemThreshold = FMath::Min(HemThreshold, Node.rest.z);
    HemThreshold += 5.f;
    bArtist = Artist;
    Film.assign(Garment->Cloth.p.size(), {});
    EaseOpen.Init(0.f, Garment->Cloth.stitches.size());
    bReset = true;
    SetLayers();
    return true;
}
void FShoreLab::SetLayers()
{
    bool Want = Enabled(af::Tissue);
    if (Garment)
        Garment->Quality = EAfterformQuality(Level);
    if (Lab.Tissue->bSimulate != Want)
    {
        Lab.Tissue->bSimulate = Want;
        Lab.Tissue->ResetMotion();
    }
    // Artist fallback does not require the strand renderer or its heavy graphics path.
    Lab.bFibreDetail = Restore.Fibre && Level > 1;
    bLong = Lab.Athlete == 0;
    Scalp->SetScalarParameterValue(TEXT("GatherHeight"), GatherHeight);
    Lab.Body->SetMaterial(4, bLong ? static_cast<UMaterialInterface*>(Scalp) : SavedHair);
    Jersey->SetScalarParameterValue(TEXT("Shell"), bTechnical ? 1.f : 0.f);
    Jersey->SetScalarParameterValue(TEXT("Transmission"), bTransmit ? 1.f : 0.f);
    if (Cape)
        Cape->SetScalarParameterValue(TEXT("Shell"), bTechnical ? 1.f : 0.f);
    if (Veil)
        Veil->SetScalarParameterValue(TEXT("Shell"), bTechnical ? 1.f : 0.f);
    Lab.LightingMask = Level == 1 ? 0 : Restore.Mask;
}
void FShoreLab::Restart(bool ResetTime)
{
    auto& L = Lab;
    L.ReleaseContact(true);
    L.Preview = Mode == Run ? 2 : 0;
    L.bPaused = false;
    L.bSlow = false;
    L.bStepRequested = false;
    L.Wanted = FVector::ZeroVector;
    L.bSprint = false;
    L.JumpPhase = -1;
    L.Speed = L.MotionSpeed = L.WalkFrac = L.RunFrac = 0;
    L.Travel = L.At = FVector::ZeroVector;
    L.Heading = 0;
    L.Phase = 0;
    L.Tissue->ResetMotion();
    L.Accumulator = 0;
    if (ResetTime)
    {
        Seconds = 0;
        L.Clock = 0;
        Animation = 0;
    }
    ActionTime = -1;
    ActionStart = 0;
    TailSide = -1;
    LastSampleTime = -1.f;
    PadDepth = PressAt = 0;
    Crack = -1;
    Depth = 0;
    bDrag = false;
    bOrbiting = false;
    Driver = 0;
    Zipper = Grip = Extension = PressureDepth = 0;
    LastWet = -1;
    Angle = Elevation = 0;
    CameraZoom = 1;
    bReset = true;
    StepIndex = Passes = 0;
    Presented = ~uint64(0);
    MeshUploads = 0;
    PhysicsCost = 0;
    FeedCount = 0;
    SphereTests = 0;
    CheckedLinks = Crossings = 0;
    bWetStart = Enabled(af::Water) && (bWet || Mode == Exit);
    BodyFilm.moisture = HairFilm.moisture = bWetStart ? 1.f : 0.f;
    for (auto& State : Film)
        State.moisture = BodyFilm.moisture;
    for (auto& V : Loads)
        V = FVector::ZeroVector;
    EaseOpen.Init(0.f, Garment->Cloth.stitches.size());
    Garment->ResetSeam(EAfterformClosure(Fastening));
    Tail->Bundle = af::Bundle{};
    SetLayers();
    if (L.bCapture && !L.bMeasurePerformance)
        Trace =
            TEXT("frame,time_s,mode,quality,features,reference,root_x,root_y,root_z,head_x,head_y,head_z,cloth_"
                 "steps,hair_steps,closed,zip,extension_cm,hem_cm,opening_cm,hair_lag_cm,hair_width_cm,wet,skin_"
                 "wet,hair_wet,immersion,body_load,body_cm,tip_z,pressure_cm,feed_count,fold_contacts,guide_"
                 "contacts,guide_pairs,cpu_ms,draw_ms,pad_depth_cm,press_overlap_cm,camera_x,camera_y,camera_z,fov_"
                 "deg,root_speed_cm_s,hair_tip_x,hair_tip_y,hair_tip_z,root_error_cm,drop_count,wave_cm,contact_"
                 "foam,footprints,feet_on_deck,fabric_drops,skin_drops,hair_drops\n");
    if (L.bMeasurePerformance)
    {
        Samples.Reset(L.RecordFrames);
        Intervals.Reset(L.RecordFrames);
    }
    if (Hall)
        Hall->Reset();
    L.CutView();
}
void FShoreLab::Cleanup()
{
    auto& L = Lab;
    if (Hall)
        Hall->Mount(false);
    for (const auto& O : L.ShoreObjects)
        if (auto* PartObject = Cast<UActorComponent>(O))
            if (IsValid(PartObject))
                PartObject->DestroyComponent();
    L.Body->SetMaterial(4, nullptr);
    for (int I = 0; I < 2; ++I)
    {
        L.Profiles[I] = Restore.Profile[I];
        L.Kits[I] = Restore.Kit[I];
    }
    L.CapMask = Restore.Cap;
    L.Moisture = Restore.Moisture;
    L.LightingMask = Restore.Mask;
    L.bFibreDetail = Restore.Fibre;
    L.bPanel = Restore.Panel;
    L.bSlow = Restore.Slow;
    L.Preview = Restore.Preview;
    L.At = Restore.At;
    L.Travel = FVector::ZeroVector;
    L.Heading = Restore.Heading;
    L.Orbit = Restore.Orbit;
    L.Pitch = Restore.Pitch;
    L.Pan = Restore.Pan;
    L.Zoom = L.TargetZoom = Restore.Zoom;
    for (int I = 0; I < 4; ++I)
        L.PhotoLook[I] = Restore.Looks[I];
    L.ChangeStage(Restore.Stage, false);
    L.ChangeAvatar(Restore.Actor);
    L.Body->SetMaterial(4, L.Athletes[L.Athlete]->GetMaterials()[4].MaterialInterface);
    if (Restore.Compare != L.bCompare)
        L.Act(26);
    L.HandMode = Restore.Tool;
    L.bDisplayGlove = Restore.Glove;
    L.Tissue->bSimulate = Restore.Simulate;
    L.bPaused = Restore.Paused;
    L.bStepRequested = false;
    L.Drag = -1;
    L.CutView();
}
af::Tier FShoreLab::Tier() const
{
    auto Desired = af::distanceTier(af::Tier(Level), CameraSpan / .448f);
    while (Desired != af::Tier::Dormant && af::estimate(Desired, Mask) > unsigned(Budget))
        Desired = af::Tier(int(Desired) - 1);
    return Desired;
}
FVector FShoreLab::AtJoint(int Id) const
{
    return FVector(Bones[Id].TransformPosition(FVector3f(Lab.Library[Lab.Athlete].Joints[Id].Rest)));
}
void FShoreLab::PrePose(FStudioFrame& Pose, float Dt)
{
    // Camera warm-up holds the same motion input. All dynamic layers share this clock.
    if (Lab.ViewFrame >= 0)
        Seconds += Dt * MotionFactor;
    if (Mode == Exit && Hall)
    {
        Hall->Sample(Pose);
        return;
    }
    if (Mode == Swing)
    {
        double Yaw = 52. * (af::ease((Seconds - .68f) / .46f) - af::ease((Seconds - 1.42f) / .62f))
                     - 57. * (af::ease((Seconds - 1.42f) / .62f) - af::ease((Seconds - 2.67f) / .5f));
        double Roll = 8. * FMath::Sin(Seconds * 3.1) * af::ease(Seconds) * af::ease(4.5f - Seconds);
        Pose.Rotation[5] =
            (FQuat(FRotator(2.4 * FMath::Sin(Seconds * 2.7), Yaw, Roll)) * Pose.Rotation[5]).GetNormalized();
    }
    float Flare = Mode == Fitting || Mode == Pressure ? .155f : .082f;
    for (int J = 7; J <= 9; ++J)
    {
        Pose.Rotation[J] = FQuat(FVector::YAxisVector, -Flare) * Pose.Rotation[J];
        Pose.Rotation[J + 7] = FQuat(FVector::YAxisVector, Flare) * Pose.Rotation[J + 7];
    }
}
void FShoreLab::Simulate(float Dt)
{
    auto& L = Lab;
    const double Start = FPlatformTime::Seconds();
    FQuat Turn = FRotator(0, L.Heading - 90, 0).Quaternion();
    for (int J = 0; J < 20; ++J)
    {
        FQuat Q = Turn * L.JointRotation[J];
        FVector Shift =
            L.At + Turn.RotateVector(L.JointPositions[J]) - Q.RotateVector(L.Library[L.Athlete].Joints[J].Rest);
        Bones[J] = FTransform3f(FQuat4f(Q), FVector3f(Shift));
    }
    // All collisions, animation anchors and render buffers share world space in this sample.
    BodyShapes.clear();
    float Scale = Lab.Athlete ? 1.12f : 1.f;
    for (int J : {7, 14})
    {
        BodyShapes.add({af::point(AtJoint(J)), af::point(AtJoint(J + 1)), 3.53f * Scale, J == 7 ? 7 : 8});
        BodyShapes.add({af::point(AtJoint(J + 1)), af::point(AtJoint(J + 2)), 2.91f * Scale, J == 7 ? 7 : 8});
    }
    FixedCue(Dt);
    const auto Q = af::profile(Tier());
    const bool Due = Q.due(StepIndex, Mask);
    const bool FabricActive = Enabled(af::Fabric), HairActive = Enabled(af::Guides) && bLong;
    const bool FollowOnly = !FabricActive && !HairActive && !Enabled(af::Water);
    if (Due || bReset || FollowOnly)
    {
        const float Delta = Dt * (FollowOnly ? 1u : FMath::Max(1u, Q.stride));
        if (Enabled(af::Water))
        {
            float SkinDepth = Mode == Exit ? af::WaterField{WaterZ}.submerged(float(AtJoint(3).Z))
                              : bWet       ? 1.f
                                           : 0.f;
            float HeadDepth = Mode == Exit ? af::WaterField{WaterZ}.submerged(float(AtJoint(5).Z))
                              : bWet       ? 1.f
                                           : 0.f;
            BodyFilm.advance(Delta, SkinDepth, af::Material::Skin);
            HairFilm.advance(Delta, HeadDepth, af::Material::Hair);
        }
        else
            BodyFilm.moisture = HairFilm.moisture = 0;
        Dress(Q, Delta, FabricActive);
        Comb(Q, Delta, HairActive);
        if (Hall)
            Hall->Evolve(Delta);
        bReset = false;
        ++Passes;
    }
    ++StepIndex;
    PhysicsCost += (FPlatformTime::Seconds() - Start) * 1000.;
}
void FShoreLab::Presentation()
{
    const double Start = FPlatformTime::Seconds();
    CpuMs = float(PhysicsCost);
    PhysicsCost = 0;
    const bool ClearWet = !bArtist && Veil && bTransmit && bSmooth && !bTechnical && Level >= 3 && Damp > .0001f
                          && Immersion < .99999f;
    if (bool(Garment->Overlay) != ClearWet)
    {
        Jersey->SetScalarParameterValue(TEXT("UseVoile"), ClearWet ? 1.f : 0.f);
        Garment->Overlay = ClearWet ? Veil : nullptr;
    }
    // Clock and render frequency are independent. Low tiers reuse the same draw buffers
    // between solver updates; never rebuild a paused fabric or upload an unchanged guide.
    if (Presented != Passes)
    {
        Garment->Present();
        Trim();
        Ribbons();
        Presented = Passes;
        if (Lab.ViewFrame >= 0)
            ++MeshUploads;
    }
    if (Hall)
        Hall->Render();
    if (Mode == Pressure && Lab.ActiveCloth)
    {
        Lab.ActiveCloth->SetVectorParameterValue(TEXT("ContactPoint"), FLinearColor(Thumb.x, Thumb.y, Thumb.z, 0));
        Lab.ActiveCloth->SetVectorParameterValue(TEXT("ContactNormal"), FLinearColor(1, 0, 0, 0));
        Lab.ActiveCloth->SetVectorParameterValue(TEXT("ContactOffset"), FLinearColor(-PadDepth, 0, 0, 0));
        Lab.ActiveCloth->SetScalarParameterValue(TEXT("ContactRadius"), 11.f);
        Lab.ActiveCloth->SetScalarParameterValue(TEXT("FoldAmount"), .84f);
    }
    if (Lab.ActiveCloth && !FMath::IsNearlyEqual(LastWet, BodyFilm.moisture, 1.e-5f))
    {
        Lab.ActiveCloth->SetScalarParameterValue(TEXT("WetFinish"), BodyFilm.moisture);
        LastWet = BodyFilm.moisture;
    }
    Scalp->SetScalarParameterValue(TEXT("HairWet"), HairFilm.moisture);
    Fibre->SetScalarParameterValue(TEXT("HairWet"), HairFilm.moisture);
    DrawMs = float((FPlatformTime::Seconds() - Start) * 1000.);
    if (!Lab.bCapture)
        SampleLive();
    if (Lab.bCapture && Lab.ViewFrame >= 0)
    {
        if (!Lab.bMeasurePerformance)
            Record();
        else
        {
            if (Samples.Num() % 120 == 0)
                LastResident = float(FPlatformMemory::GetStats().UsedPhysical / (1024. * 1024.));
            const float Gpu = float(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()));
            Samples.Add(FCostSample{CpuMs, DrawMs, Gpu, LastResident, Garment->Cloth.work, Tail->Bundle.work,
                                    Hall ? Hall->Waves : 0});
        }
    }
}
void FShoreLab::Record()
{
    const auto& L = Lab;
    const auto& W = Garment->Cloth;
    const auto& H = Tail->Bundle;
    FVector Head = AtJoint(5);
    // Expensive QA only. Test the final cord centrelines against all live
    // triangles, independently of the local collision approximation.
    if (bCheckCords && Fastening == 1)
        for (auto& Rope : Garment->Cords.tails)
        {
            for (int I = 1; I < af::Cord::Count; ++I)
            {
                const auto Segment = W.pick(Rope.p[I - 1], Rope.p[I] - Rope.p[I - 1]);
                ++CheckedLinks;
                if (Segment.vertex >= 0 && Segment.distance < 1.f)
                    ++Crossings;
            }
        }
    FMinimalViewInfo LensState;
    FrameCamera(LensState, float(L.ScreenWidth) / FMath::Max(1.f, float(L.ScreenHeight)));
    FVector Tip = FVector::ZeroVector;
    float Mismatch = 0;
    if (H.stride && !H.p.empty())
    {
        for (unsigned J = 0; J < H.p.size(); J += H.stride)
        {
            Tip += af::vector(H.p[J + H.stride - 1]);
            Mismatch = FMath::Max(Mismatch, (H.p[J] - H.guide[J]).norm());
        }
        Tip /= double(H.p.size() / H.stride);
    }
    Trace.Appendf(TEXT("%d,%.6f,%d,%d,%u,%d,%.5f,%.5f,%.5f,%.6f,%.6f,%.6f,%llu,%llu,%u,%.5f,%.5f,%.5f,%.5f,%.5f,%."
                       "5f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.5f,%.5f,%d,%u,%u,%u,%.6f,%.6f,%.5f,%.5f,%.5f,%.5f,%.5f,%"
                       ".6f,%.6f,%.6f,%.6f,%.6f,%.6f,%d,%.6f,%.6f,%d,%d,%d,%d,%d\n"),
                  L.ViewFrame, Seconds, Mode, int(Tier()), Mask, int(bBaseline), L.At.X, L.At.Y, L.At.Z, Head.X,
                  Head.Y, Head.Z, (unsigned long long)W.work, (unsigned long long)H.work, W.seam.engaged(), Zipper,
                  Extension, Hem, Opening, HairLag, Width, Damp, BodyFilm.moisture, HairFilm.moisture, Immersion,
                  Force, L.Tissue->GetOffset(2).Size(), TipTravel, PressureDepth, FeedCount, W.separations,
                  H.contacts, H.collisions, CpuMs, DrawMs, PadDepth, PressAt, LensState.Location.X,
                  LensState.Location.Y, LensState.Location.Z, LensState.FOV, L.Speed, Tip.X, Tip.Y, Tip.Z, Mismatch,
                  Hall ? Hall->Drops.Num() : 0, Hall ? Hall->Wave.energy() : 0.f,
                  Hall ? Hall->Wave.peakFroth() : 0.f, Hall ? Hall->Footfalls : 0, Hall ? Hall->Supported : 0,
                  Hall ? Hall->FabricDrops : 0, Hall ? Hall->SkinDrops : 0, Hall ? Hall->HairDrops : 0);
}
void FShoreLab::Report(FString& Out)
{
    if (Lab.bMeasurePerformance && Samples.Num() == Intervals.Num())
    {
        FString Csv =
            TEXT("frame,wall_ms,layers_ms,draw_ms,gpu_ms,resident_mib,fabric_steps,guide_steps,wake_steps\n");
        for (int32 I = 0; I < Samples.Num(); I++)
        {
            const auto& R = Samples[I];
            Csv.Appendf(TEXT("%d,%.7f,%.6f,%.6f,%.5f,%.2f,%llu,%llu,%d\n"), I, Intervals[I], R.SolverMs, R.DrawMs,
                        R.GpuMs, R.ResidentMiB, (unsigned long long)R.Cloth, (unsigned long long)R.Guides, R.Wake);
        }
        FFileHelper::SaveStringToFile(
            Csv, *(FPaths::ProjectSavedDir() / TEXT("Takes") / Lab.Take / TEXT("performance.csv")),
            FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
    }
    if (!Trace.IsEmpty())
        FFileHelper::SaveStringToFile(Trace,
                                      *(FPaths::ProjectSavedDir() / TEXT("Takes") / Lab.Take / TEXT("layers.csv")),
                                      FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
    Out.RemoveFromEnd(TEXT("}"));
    Out.Appendf(TEXT(",\"shore\":true,\"shore_mode\":%d,\"quality\":%d,\"reference\":%s,\"particles\":%d,\"steps\":"
                     "%llu,\"guides\":%d,\"interactions\":%d,\"feed\":%d}"),
                Mode, int(Tier()), bBaseline ? TEXT("true") : TEXT("false"), int(Garment->Cloth.p.size()),
                (unsigned long long)StepIndex,
                Tail->Bundle.stride ? int(Tail->Bundle.p.size() / Tail->Bundle.stride) : 0, SphereTests, FeedCount);
    Out.RemoveFromEnd(TEXT("}"));
    Out.Appendf(TEXT(",\"mesh_uploads\":%d,\"elapsed_sim_s\":%.5f,\"mask\":%u,\"shell\":%s,\"transmission\":%s,"
                     "\"voile\":%s}"),
                MeshUploads, Seconds, Mask, bTechnical ? TEXT("true") : TEXT("false"),
                bTransmit ? TEXT("true") : TEXT("false"), Garment->Overlay ? TEXT("true") : TEXT("false"));
    if (bCheckCords)
    {
        Out.RemoveFromEnd(TEXT("}"));
        Out.Appendf(TEXT(",\"cord_tests\":%d,\"cord_crossings\":%d}"), CheckedLinks, Crossings);
    }
    if (Garment->Surface && Garment->Surface->GetProcMeshSection(0))
    {
        const auto Count = Garment->Surface->GetProcMeshSection(0)->ProcVertexBuffer.Num();
        Out.RemoveFromEnd(TEXT("}"));
        // Fit accepts only a filename stem, never a path or a raw command-line value.
        Out.Appendf(TEXT(",\"artist_pattern\":%s,\"closure\":%d,\"pattern_bones\":%d,\"draw_vertices\":%d,\"pattern_name\":\"%s\"}"),
                    bArtist ? TEXT("true") : TEXT("false"), Fastening, PatternBones.Num(), Count, *Garment->PatternName);
    }
    if (bLong && Styled.Num() && Tail->Bundle.stride)
    {
        af::Point Centre{};
        int Count = 0;
        for (int I = 0; I < Styled.Num(); I += int(Tail->Bundle.stride))
        {
            Centre += Styled[I];
            ++Count;
        }
        Centre = Centre / float(Count);
        Out.RemoveFromEnd(TEXT("}"));
        Out.Appendf(TEXT(",\"gather_bind\":[%.5f,%.5f,%.5f],\"gather_mask_cm\":%.5f}"), Centre.x, Centre.y,
                    Centre.z, GatherHeight);
    }
    if (Hall && Hall->bInPool)
    {
        Out.RemoveFromEnd(TEXT("}"));
        Out.Appendf(TEXT(",\"natatorium\":true,\"wake_steps\":%d,\"wake_peak_cm\":%.5f,\"drop_emissions\":%d,"
                         "\"track_frames\":%d,\"footprints\":%d,\"deck_drops\":%d}"),
                    Hall->Waves, Hall->Peak, Hall->Emissions, Hall->Frames.Num(), Hall->Footfalls, Hall->DeckDrops);
    }
}

// A short, memory-only ring. Writes only when the player explicitly requests an export.
void FShoreLab::SampleLive(bool bForce)
{
    if (!bReady || (!bForce && Seconds - LastSampleTime < .0333f))
        return;
    LastSampleTime = Seconds;
    auto& W = Garment->Cloth;
    if (W.stitches.size() < 2 || W.p.size() < 4)
        return;
    FMinimalViewInfo V;
    FrameCamera(V, float(Lab.ScreenWidth) / FMath::Max(1.f, float(Lab.ScreenHeight)));
    const double F = .5 * Lab.ScreenWidth / FMath::Tan(FMath::DegreesToRadians(V.FOV * .5f));
    auto Pixel = [&](af::Point P)
    {
        FVector Q = V.Rotation.UnrotateVector(af::vector(P) - V.Location);
        if (Q.X <= 0.)
            return FVector2D(-1., -1.);
        return FVector2D(.5 * Lab.ScreenWidth + Q.Y * F / Q.X, .5 * Lab.ScreenHeight - Q.Z * F / Q.X);
    };
    FVector2D Latch = Pixel(LatchPoint), High = Pixel(W.p[W.stitches.front().a]),
              Low = Pixel(W.p[W.stitches.back().a]);
    FVector2D Cord0 = Fastening == 1 ? Pixel(Garment->Cords.tails[0].end()) : FVector2D(-1., -1.);
    FVector2D Cord1 = Fastening == 1 ? Pixel(Garment->Cords.tails[1].end()) : FVector2D(-1., -1.);
    auto Id = W.stitches[W.stitches.size() * 3 / 4].a;
    FVector2D Patch = Pixel(W.p[FMath::Min(Id + 6, unsigned(W.p.size() - 1))]);
    const int32 Pick = Garment->Grip.id;
    float Dist = unsigned(Pick) < W.p.size() ? (W.p[Pick] - W.anchor[Pick].guide).norm() : 0;
    auto Sample =
        FString::Printf(TEXT("%llu,%.6f,%d,%d,%d,%d,%d,%u,%d,%d,%d,%d,%d,%d,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,%."
                             "5f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f\n"),
                        (unsigned long long)SavedSamples, Seconds, Mode, Lab.Athlete, Fastening, Driver, TailSide,
                        Mask, int(Tier()), int(bBaseline), int(bFeedback), Lens, Garment->ClosedStitches(), Pick,
                        Zipper, Extension, Dist, Opening, Hem, HairLag, Damp, PadDepth, Latch.X, Latch.Y, High.X,
                        High.Y, Low.X, Low.Y, Cord0.X, Cord0.Y, Cord1.X, Cord1.Y, Patch.X, Patch.Y);
    if (History.Num() < HistorySize)
        History.Add(MoveTemp(Sample));
    else
        History[SavedSamples % HistorySize] = MoveTemp(Sample);
    ++SavedSamples;
}
bool FShoreLab::WriteLive()
{
    if (!bReady || Lab.bCapture)
        return false;
    SampleLive(true);
    FString Rows =
        TEXT("sample,time_s,mode,athlete,closure,driver,tail_side,features,quality,reference,feedback,lens,closed,"
             "vertex,zip,extension_cm,grab_delta_cm,opening_cm,hem_cm,hair_lag_cm,moisture,pad_cm,latch_x,latch_y,"
             "top_x,top_y,end_x,end_y,cord_a_x,cord_a_y,cord_b_x,cord_b_y,patch_x,patch_y\n");
    for (uint64 I = SavedSamples - History.Num(); I < SavedSamples; ++I)
        Rows += History[I % HistorySize];
    const FString Root = FPaths::ProjectSavedDir() / TEXT("Measurements");
    IFileManager::Get().MakeDirectory(*Root, true);
    const FString Name =
        FString::Printf(TEXT("Waterline_%lld.csv"), static_cast<long long>(FDateTime::UtcNow().GetTicks()));
    return FFileHelper::SaveStringToFile(Rows, *(Root / Name), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM,
                                         &IFileManager::Get(), FILEWRITE_NoReplaceExisting);
}
