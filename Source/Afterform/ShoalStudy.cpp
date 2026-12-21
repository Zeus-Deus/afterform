#include "ShoalStudy.h"
#include "LabPawn.h"
#include "ShoreLab.h"
#include "ShoalMesh.h"
#include "ShoalBed.h"
#include "RoomBudget.h"
#include "DynamicRHI.h"
#include "RHIStats.h"
#include "RenderingThread.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Camera/CameraTypes.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "ProceduralMeshComponent.h"
#include "RHI.h"
#include "UnrealClient.h"
#include "GameTime.h"
#include "SceneView.h"
#include "SceneViewExtension.h"

namespace
{
const FVector ProjectionOrigin(0., 0., 25000.);
const TCHAR* const ViewLabels[] = {TEXT("shore"), TEXT("float"),  TEXT("aerial"),
                                   TEXT("drift"), TEXT("impact"), TEXT("wash")};
constexpr int32 ViewCount = UE_ARRAY_COUNT(ViewLabels);
const TCHAR* const Budgets[] = {TEXT("low"), TEXT("medium"), TEXT("high")};
} // namespace

// Only offline Shoal photographs use a presentation clock. Temporal reconstruction
// must see the requested exposure cadence, not time spent compressing the last PNG.
// This is a game-thread view hook; it never ticks the simulation or sets an engine cvar.
class FShoalFilmView final : public FWorldSceneViewExtension
{
public:
    FShoalFilmView(const FAutoRegister& AutoReg, ALabPawn& Pawn)
        : FWorldSceneViewExtension(AutoReg, Pawn.GetWorld()), Owner(Pawn.GetUniqueID()), Delta(1.f / Pawn.FPS)
    {
    }

    static constexpr int32 History = 32;
    uint32 Exposure = 0;
    int32 Recorded = 0;

    void SetupView(FSceneViewFamily& Family, FSceneView& View) override
    {
        if (View.bIsGameView && !View.bIsSceneCapture && View.ViewActor.ActorUniqueId == Owner)
        {
            // Dithering and stochastic passes must phase-lock to the output, too.
            View.OverrideFrameIndexValue = Exposure;
            // Count consecutive output frames once, not warm-up, stereo eyes or redraws.
            if (Exposure == uint32(History + Recorded + 1))
                ++Recorded;
            Family.Time = FGameTime::CreateDilated(Family.Time.GetRealTimeSeconds(), Delta,
                                                   Family.Time.GetWorldTimeSeconds(), Delta);
        }
    }

private:
    const uint32 Owner;
    const float Delta;
};

// The render command holds a shared reference. It can finish safely after a budget switch or exit.
struct FShoalUpload
{
    TArray<FFloat16Color> Data;
    FUpdateTextureRegion2D Region;
    explicit FShoalUpload(int32 Width, int32 Height) : Region(0, 0, 0, 0, Width, Height)
    {
        Data.SetNumZeroed(Width * Height);
    }
};

bool ALabPawn::OpenShoal(int32 View)
{
    if (Shoal || !bReady)
        return false;
    if (Shore)
        CloseShore();
    if (bHolding)
        ReleaseContact(true);
    Drag = INDEX_NONE;
    Hits.Reset();
    auto Next = MakeShared<FShoalStudy>(*this);
    if (!Next->Start(View))
    {
        ShoalObjects.Reset();
        return false;
    }
    MessageTTL = 0.f;
    Shoal = MoveTemp(Next);
    return true;
}

bool ALabPawn::CloseShoal(bool bReturnToLab)
{
    if (!Shoal)
        return true;
    if (bReturnToLab && bDeferredLab)
    {
        // Sample only on a requested first load, before losing the existing study. Vulkan
        // refreshes the local budget at end-of-frame; wait for its last outstanding update.
        FRHIMemoryStats Stats{};
        if (GDynamicRHI && !GUsingNullRHI)
        {
            FlushRenderingCommands();
            RHIGetMemoryStats(Stats);
        }
        int32 Ceiling = 0;
        const TCHAR* Cmd = FCommandLine::Get();
        FParse::Value(Cmd, TEXT("AFRoomBudgetMiB="), Ceiling);
        constexpr uint64 MiB = 1024 * 1024;
        const afterform::room::Headroom Memory{
            Stats.BudgetLocal ? FMath::Max<uint64>(1, Stats.BudgetLocal / MiB) : 0,
            Stats.UsedLocal / MiB + (Stats.UsedLocal % MiB != 0), uint64(FMath::Max(0, Ceiling))};
        const auto Entry = afterform::room::choose(Memory, FParse::Param(Cmd, TEXT("AFRoomLite")),
                                                   uint32(ScreenWidth), uint32(ScreenHeight));
        UE_LOG(LogTemp, Display, TEXT("SHOAL room: budget %llu MiB, used %llu MiB, ceiling %d MiB, %s"),
               static_cast<unsigned long long>(Memory.budgetMiB), static_cast<unsigned long long>(Memory.usedMiB),
               Ceiling, Entry == afterform::room::Entry::Wait ? TEXT("hold")
                        : Entry == afterform::room::Entry::Light ? TEXT("light") : TEXT("full"));
        // Check the memory budget *before* loading anything. Only tear down the
        // coast after the rigs, contacts, motion clips and outfits can be used.
        const bool bWait = Entry == afterform::room::Entry::Wait;
        if (bWait || !PrepareLabAssets())
        {
            Shoal->bExit = false;
            Shoal->bHud = true;
            Shoal->Hold = bWait ? FShoalStudy::EHold::Memory : FShoalStudy::EHold::Assets;
            if (!bWait)
                UE_LOG(LogTemp, Warning, TEXT("SHOAL room: missing lab data; keeping coast, F7 to retry"));
            MessageTTL = 0.f;
            return false;
        }
        bLightRoom = Entry == afterform::room::Entry::Light;
    }
    Shoal.Reset();
    ShoalObjects.Reset();
    Hits.Reset();
    if (auto* PC = Cast<APlayerController>(GetController()))
    {
        // Carry the physical button state across the switch, not a fresh click on
        // whatever lab control happens to be underneath the held paddle.
        bLastDown = PC->IsInputKeyDown(EKeys::LeftMouseButton);
        bLastRight = bPanHeld = false;
        LastMouse = {-1, -1};
        Drag = INDEX_NONE;
        PC->CurrentMouseCursor = EMouseCursor::Default;
        PC->bShowMouseCursor = !bCapture;
    }
    UE_LOG(LogTemp, Display, TEXT("SHOAL CLOSED"));
    if (bReturnToLab && bDeferredLab)
        StartMovementLab();
    return true;
}

FShoalStudy::~FShoalStudy()
{
    ReleaseMirror();
    for (auto& Mesh : DisplayObjects)
        if (Mesh.IsValid())
            Mesh->DestroyComponent();
}

bool FShoalStudy::Start(int32 ViewId)
{
    const TCHAR* Cmd = FCommandLine::Get();
    Select(ViewId);
    if (auto* PC = Cast<APlayerController>(Lab.GetController()))
        bLastDown = PC->IsInputKeyDown(EKeys::LeftMouseButton);
    bCalm = FParse::Param(Cmd, TEXT("AFCalm"));
    bHud = !Lab.bNoPanel && (!Lab.bCapture || FParse::Param(Cmd, TEXT("AFWaterHUD")));
    bMarker = !FParse::Param(Cmd, TEXT("AFNoFloat"));
    bOpenBed = FParse::Param(Cmd, TEXT("AFOpenBed"));
    bShowFoam = !FParse::Param(Cmd, TEXT("AFNoFoam"));
    bRunup = !FParse::Param(Cmd, TEXT("AFNoRunup"));
    bTrim = !FParse::Param(Cmd, TEXT("AFNoTrim"));
    bCollar = !FParse::Param(Cmd, TEXT("AFNoCollar"));
    bDawn = FParse::Param(Cmd, TEXT("AFDawn"));
    bSpray = !FParse::Param(Cmd, TEXT("AFNoSpray"));
    FParse::Value(Cmd, TEXT("AFPass="), OpticalPass);
    OpticalPass = FMath::Clamp(OpticalPass, 0, 4);
    bUseMirror = OpticalPass <= 1 && !FParse::Param(Cmd, TEXT("AFNoMirror"));
    int32 Level = 2;
    FParse::Value(Cmd, TEXT("AFQuality="), Level);
    Quality = FMath::Clamp(Level, 1, 3) - 1;
    int32 Graphics = 0;
    FParse::Value(Cmd, TEXT("AFOptics="), Graphics);
    Optics = FMath::Clamp(Graphics, 0, 3) - 1;
    FParse::Value(Cmd, TEXT("AFStartTick="), StartTick);
    FParse::Value(Cmd, TEXT("AFDropFrame="), DropFrame);
    StartTick = FMath::Clamp(StartTick, 0, 2400);
    if (!AttachDisplay() || !Configure() || !Light(bDawn))
        return false;
    if (Lab.bCapture)
        Series = TEXT("frame,tick,time_s,wet_edge_m,marker_z_m,base_z_m,peak_cm,foam,impact_count,volume_m3,"
                      "exchange_m3,solver_ms,uploads,deferred,drops,reentry\n");
    UpdateDisplay();
    UE_LOG(LogTemp, Display, TEXT("SHOAL READY %s | lab assets %d"), *Status(), Lab.LabAssets());
    return true;
}

namespace
{
FVector ShoalVector(af::Point P)
{
    return FVector(P.x, P.y, P.z);
}

void SurveySphere(UProceduralMeshComponent* Mesh, double Radius, int Segments)
{
    const int Rows = Segments / 2;
    TArray<FVector> V, N;
    TArray<int32> I;
    TArray<FVector2D> UV;
    for (int Y = 0; Y <= Rows; ++Y)
        for (int X = 0; X <= Segments; ++X)
        {
            double A = X * 2. * PI / Segments, B = PI * (double(Y) / Rows - .5);
            FVector W(FMath::Cos(A) * FMath::Cos(B), FMath::Sin(A) * FMath::Cos(B), FMath::Sin(B));
            int K = V.Add(W * Radius);
            N.Add(W);
            UV.Add({double(X) / Segments, double(Y) / Rows});
            if (X && Y)
            {
                int K0 = K - Segments - 2;
                if (Y > 1)
                    I.Append({K0, K - 1, K0 + 1});
                if (Y < Rows)
                    I.Append({K0 + 1, K - 1, K});
            }
        }
    Mesh->CreateMeshSection(0, V, I, N, UV, {}, {}, false);
}

enum class EStackType
{
    CapeRock,
    Basalt
};
struct FSeaStack
{
    EStackType Family;
    double X, Y, Z, Scale, Heading;
};
constexpr FSeaStack Stacks[] = {
#define AF_SHOAL_STACK(T, X, Y, Z, S, A) {EStackType::T, X, Y, Z, S, A},
#include "ShoalLayout.inl"
#undef AF_SHOAL_STACK
};
} // namespace

UMaterialInstanceDynamic* FShoalStudy::AddDisplay(UMeshComponent* Mesh, const TCHAR* Name, bool bReadsWater)
{
    if (!Mesh)
        return nullptr;
    const FString Path = FString::Printf(TEXT("/Game/Hall/Shoal/M_%s.M_%s"), Name, Name);
    auto* Surface = LoadObject<UMaterialInterface>(nullptr, *Path);
    if (!Surface)
        return nullptr;
#if WITH_EDITOR
    // F7 can load the study after the lab has warmed. Resolve this parent material once
    // before showing the scene. Do not stall the cooked game or flush unrelated shaders.
    Surface->EnsureIsComplete();
#endif
    auto* Instance = UMaterialInstanceDynamic::Create(Surface, &Lab);
    if (!Instance)
        return nullptr;
    Lab.ShoalObjects.Add(Mesh);
    Lab.ShoalObjects.Add(Instance);
    DisplayObjects.Add(Mesh);
    if (bReadsWater)
        FieldReaders.Add(Instance);
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Mesh->SetGenerateOverlapEvents(false);
    Mesh->SetCanEverAffectNavigation(false);
    Mesh->SetCastShadow(false);
    Mesh->bReceivesDecals = false;
    Mesh->SetMaterial(0, Instance);
    Mesh->SetWorldLocation(ProjectionOrigin);
    Mesh->RegisterComponent();
    return Instance;
}

bool FShoalStudy::AttachDisplay()
{
    if (GUsingNullRHI || !FApp::CanEverRender())
        return true;
    Ocean = NewObject<UProceduralMeshComponent>(&Lab);
    Material = AddDisplay(Ocean.Get(), TEXT("Shoal"), true);
    if (!Material.IsValid())
        return false;
    auto* Sky = NewObject<UProceduralMeshComponent>(&Lab);
    SkyLight = AddDisplay(Sky, TEXT("Haze"), false);
    if (!SkyLight.IsValid())
        return false;
    if (bSpray)
    {
        Beads = NewObject<UProceduralMeshComponent>(&Lab);
        SprayLight = AddDisplay(Beads.Get(), TEXT("Burst"), false);
        if (!SprayLight.IsValid())
            return false;
    }
    SurveySphere(Sky, 87000., 32);
    {
        FloatMesh = NewObject<UProceduralMeshComponent>(&Lab);
        MarkerPaint = AddDisplay(FloatMesh.Get(), TEXT("Marker"), true);
        if (!MarkerPaint.IsValid())
            return false;
        SurveySphere(FloatMesh.Get(), station::Shoal::Radius * 100., 64);
    }
    for (auto Family : {EStackType::CapeRock, EStackType::Basalt})
    {
        const TCHAR* Name = Family == EStackType::CapeRock ? TEXT("CapeRock") : TEXT("Basalt");
        const FString Path = FString::Printf(TEXT("/Game/Hall/Shoal/SM_%s.SM_%s"), Name, Name);
        auto* Asset = LoadObject<UStaticMesh>(nullptr, *Path);
        if (!Asset)
            return false;
        auto* Stones = NewObject<UInstancedStaticMeshComponent>(&Lab);
        Stones->SetStaticMesh(Asset);
        if (!AddDisplay(Stones, Name, true))
            return false;
        TArray<FTransform> Transforms;
        for (const auto& S : Stacks)
            if (S.Family == Family)
                Transforms.Emplace(FRotator(0., -S.Heading, 0.), FVector(S.X, S.Y, S.Z) * 100., FVector(S.Scale));
        Stones->AddInstances(Transforms, false, false, false);
    }
    return true;
}

bool FShoalStudy::Light(bool Dawn)
{
    if (Material.IsValid())
    {
        // Atmosphere, surface reflection and rock shadows change together. No reset of the solver.
        const TCHAR* SkyName = Dawn ? TEXT("Sunrise") : TEXT("Horizon");
        const TCHAR* LandName = Dawn ? TEXT("ShelfDawn") : TEXT("Shelf");
        auto Load = [](const TCHAR* Name)
        { return LoadObject<UTexture2D>(nullptr, *FString::Printf(TEXT("/Game/Hall/Shoal/%s.%s"), Name, Name)); };
        auto* Dome = Load(SkyName);
        auto* Land = Load(LandName);
        if (!Dome || !Land || !SkyLight.IsValid())
            return false;
        const FLinearColor Sun =
            Dawn ? FLinearColor(.99694f, -.06990f, .03514f, 1) : FLinearColor(.949f, .1386f, .2837f, 0);
        SkyLight->SetTextureParameterValue(TEXT("Horizon"), Dome);
        SkyLight->SetVectorParameterValue(TEXT("Solar"), Sun);
        if (SprayLight.IsValid())
            SprayLight->SetVectorParameterValue(TEXT("Solar"), Sun);
        Material->SetTextureParameterValue(TEXT("Horizon"), Dome);
        for (auto& Reader : FieldReaders)
            if (Reader.IsValid())
            {
                Reader->SetVectorParameterValue(TEXT("Solar"), Sun);
                Reader->SetTextureParameterValue(TEXT("Shelf"), Land);
            }
    }
    ReflectedFrame = -1;
    bDawn = Dawn;
    return true;
}

void FShoalStudy::BuildGrid()
{
    const station::SurfaceGrid G(DrawingLevel());
    const int32 Count = G.nx() * G.ny();
    TArray<FVector> Points, Normals;
    TArray<int32> Indices;
    TArray<FVector2D> UV;
    Points.Reserve(Count);
    UV.Reserve(Count);
    Normals.Init(FVector::UpVector, Count);
    Indices.Reserve(6 * (G.nx() - 1) * (G.ny() - 1));
    for (int J = 0; J < G.ny(); ++J)
        for (int I = 0; I < G.nx(); ++I)
        {
            double X = G.x(I), Y = G.y(J);
            int A = Points.Emplace(100. * X, 100. * Y, 0.);
            UV.Emplace(X, Y);
            if (I && J)
            {
                int B = A - G.nx() - 1;
                Indices.Append({B, A - 1, B + 1, B + 1, A - 1, A});
            }
        }
    // The local tessellation is fixed. The same field drives actual vertex heights and pixel optics.
    Ocean->CreateMeshSection(0, Points, Indices, Normals, UV, {}, {}, false);
}

bool FShoalStudy::Configure()
{
    if (!Site.reset(station::Profile(Quality), bCalm ? station::Scenario::Calm : station::Scenario::Coast, bMarker,
                    bOpenBed ? nullptr : station::survey))
        return false;
    Marks = {};
    Mooring = {};
    if (bRunup && Material.IsValid() && !bOpenBed && !Marks.reset(Site))
        return false;
    Bank = 0.;
    SimStep = 0;
    Impacts = 0;
    bStroking = false;
    Curtain = {};
    Plume.clear();
    Reentries = 0;
    bDirty = true;
    SimMs = 0;
    for (int32 I = 0; I < StartTick; ++I)
        if (!Step())
            return false;
    if (!Material.IsValid())
        return true;
    FloatMesh->SetVisibility(bMarker);
    const int32 N = int32(Site.patch().side()), W = FMath::Max(N, Site.nx()), H = Site.ny() + N;
    if (!Maps.IsValid() || Maps->GetSizeX() != W || Maps->GetSizeY() != H)
    {
        auto* T = UTexture2D::CreateTransient(W, H, PF_FloatRGBA);
        if (!T)
            return false;
        T->Filter = TF_Bilinear;
        T->AddressX = TA_Clamp;
        T->AddressY = TA_Clamp;
        T->SRGB = false;
        T->NeverStream = true;
        T->UpdateResource();
        if (Maps.IsValid())
            Lab.ShoalObjects.Remove(Maps.Get());
        Maps = T;
        Lab.ShoalObjects.Add(T);
        BuildGrid();
        if (Beads.IsValid())
            PrepareSpray();
        for (auto& Reader : FieldReaders)
            if (Reader.IsValid())
            {
                Reader->SetTextureParameterValue(TEXT("Field"), T);
                Reader->SetVectorParameterValue(TEXT("Layout"), FLinearColor(Site.nx(), Site.ny(), N, H));
                Reader->SetVectorParameterValue(
                    TEXT("Origin"), FLinearColor(ProjectionOrigin.X, ProjectionOrigin.Y, ProjectionOrigin.Z, 1.f));
            }
        Pixels.SetNum(Site.nx() * Site.ny());
        for (auto& Item : Pending)
            Item = MakeShared<FShoalUpload, ESPMode::ThreadSafe>(W, H);
    }
    return true;
}

void FShoalStudy::Upload()
{
    if (!Maps.IsValid() || !bDirty)
        return;
    // One writer, three staging slots. Never overwrite an asynchronous upload in flight.
    for (const auto& Item : Pending)
        if (Item.IsUnique())
        {
            if (!Site.frame(Pixels.GetData(), Pixels.Num()))
                return;
            const int W = Maps->GetSizeX(), N = int(Site.patch().side());
            auto* Out = Item->Data.GetData();
            for (int J = 0; J < Site.ny(); ++J)
                for (int I = 0; I < Site.nx(); ++I)
                {
                    auto C = Pixels[J * Site.nx() + I];
                    Out[J * W + I] = FFloat16Color(FLinearColor(C.surfaceM, C.depthM, C.recentWet, C.air));
                }
            const auto* Read = Site.patch().data();
            Out += Site.ny() * W;
            for (int J = 0; J < N; ++J)
                for (int I = 0; I < N; ++I)
                {
                    const auto C = Read[J * N + I];
                    Out[J * W + I] = FFloat16Color(FLinearColor(.01f * C.heightCm, C.foam, 0, 0));
                }
            // R/G are indexed on the wake grid. The rock shader reads B/A at the *shore* cell
            // centres, using the same physical stride. Premultiply so unmarked cells never
            // pull an interpolated wet elevation toward sea level. No extra texture or upload.
            if (W > N)
                for (int J = 0; J < Site.ny(); ++J)
                    FMemory::Memzero(Out + J * W + N, (W - N) * sizeof(FFloat16Color));
            for (int K = 0; K < Marks.count(); ++K)
            {
                const auto& Edge = Marks[K];
                auto& Texel = Out[Edge.j * W + Edge.i];
                Texel.B = Edge.line.highM * Edge.line.exposed;
                Texel.A = Edge.line.exposed;
            }
            Maps->UpdateTextureRegions(0, 1, &Item->Region, W * sizeof(FFloat16Color), sizeof(FFloat16Color),
                                       reinterpret_cast<uint8*>(Item->Data.GetData()),
                                       [Held = Item](uint8*, const FUpdateTextureRegion2D*) { (void)Held; });
            ++UploadCount;
            bDirty = false;
            return;
        }
    ++Deferred;
}

void FShoalStudy::Select(int32 Id)
{
    Site.endDrag();
    bStroking = false;
    View = FMath::Clamp(Id, 0, ViewCount - 1);
    Pan = 0;
    Tilt = 0;
    Magnification = 1;
}
station::Lens FShoalStudy::Lens() const
{
    return station::frame(View, Site.elapsed(), Pan, Tilt, Magnification,
                          Lab.ScreenWidth / FMath::Max(1.f, Lab.ScreenHeight));
}
void FShoalStudy::UpdateDisplay()
{
    if (!Material.IsValid())
        return;
    Upload();
    const auto C = Lens();
    if (Beads.IsValid())
        DrawSpray(C);
    const auto Vector4 = [](af::Point P, float W) { return FLinearColor(P.x, P.y, P.z, W); };
    if (FloatMesh.IsValid())
        FloatMesh->SetWorldLocation(
            ProjectionOrigin + FVector(station::Shoal::MarkerX, station::Shoal::MarkerY, Site.markerZ()) * 100.);
    for (auto& Reader : FieldReaders)
        if (Reader.IsValid())
        {
            Reader->SetVectorParameterValue(TEXT("Eye"), Vector4(C.eye, C.lens));
            Reader->SetVectorParameterValue(TEXT("Across"), Vector4(C.right, Site.markerZ()));
        }
    if (bMarker && MarkerPaint.IsValid())
    {
        // Both views of the body and its actual paint must agree at the waterline.
        const auto Axis = bTrim ? Mooring.axis() : af::Point{0, 0, 1};
        const auto Flow = bCollar ? Mooring.flow : af::Point{};
        const FLinearColor State(Axis.x, Axis.y, Flow.x, Flow.y);
        MarkerPaint->SetVectorParameterValue(TEXT("Mooring"), State);
        Material->SetVectorParameterValue(TEXT("Mooring"), State);
    }
    UpdateMirror(C, ProjectionOrigin);
    Material->SetVectorParameterValue(TEXT("Options"), FLinearColor(bCalm ? 0.f : 1.f, bMarker ? 1.f : 0.f,
                                                                    bShowFoam ? 1.f : 0.f, float(DrawingLevel())));
}
void FShoalStudy::Camera(FMinimalViewInfo& V) const
{
    const auto C = Lens();
    V.Location = ProjectionOrigin + ShoalVector(C.eye) * 100.;
    V.Rotation = ShoalVector(C.forward).Rotation();
    V.FOV = 2.f * FMath::RadiansToDegrees(FMath::Atan(C.lens));
    V.AspectRatioAxisConstraint = EAspectRatioAxisConstraint::AspectRatio_MaintainXFOV;
    V.bConstrainAspectRatio = false;
    V.PostProcessBlendWeight = 1;
    auto& PP = V.PostProcessSettings;
    PP.bOverride_DynamicGlobalIlluminationMethod = true;
    PP.DynamicGlobalIlluminationMethod = EDynamicGlobalIlluminationMethod::None;
    PP.bOverride_ReflectionMethod = true;
    PP.ReflectionMethod = EReflectionMethod::None;
    PP.bOverride_AutoExposureMethod = true;
    PP.AutoExposureMethod = AEM_Manual;
    PP.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
    PP.AutoExposureApplyPhysicalCameraExposure = false;
    PP.bOverride_AutoExposureBias = true;
    PP.AutoExposureBias = 0;
    PP.bOverride_VignetteIntensity = true;
    PP.VignetteIntensity = .18f;
    PP.bOverride_MotionBlurAmount = true;
    PP.MotionBlurAmount = 0;
    PP.bOverride_BloomIntensity = true;
    PP.BloomIntensity = .14f;
}

const TCHAR* FShoalStudy::DrawingLabel() const
{
    return Optics < 0 ? TEXT("linked") : Budgets[Optics];
}
FString FShoalStudy::Readout() const
{
    if (!bMarker)
        return FString::Printf(TEXT("%s    %5.2f s     no float     wake %.1f cm"),
                               bPaused ? TEXT("Held") : TEXT("Live"), Site.elapsed(), Site.patch().peakCm());
    return FString::Printf(TEXT("%s    %5.2f s     float %+.1f cm     wake %.1f cm"),
                           bPaused ? TEXT("Held") : TEXT("Live"), Site.elapsed(), 100 * Site.markerZ(),
                           Site.patch().peakCm());
}
FString FShoalStudy::Status() const
{
    return FString::Printf(TEXT("Shoal | %s | %s | %s | %s | step %d | impacts %d | head %.3f cm | wake %.3f cm | "
                                "%s | %s | %s | drops %d | optics %s%s"),
                           bCalm ? TEXT("still") : TEXT("swell"), ViewLabels[View], Budgets[Quality],
                           bPaused ? TEXT("paused") : TEXT("playing"), SimStep, Impacts, Site.markerZ() * 100,
                           Site.patch().peakCm(), bHud ? TEXT("hud") : TEXT("clean"),
                           bMarker ? TEXT("buoy") : TEXT("empty"), bDawn ? TEXT("dawn") : TEXT("day"),
                           Plume.count(), DrawingLabel(), Hold == EHold::Assets ? TEXT(" | room data missing") : RoomHeld() ? TEXT(" | room held") : TEXT(""));
}
void FShoalStudy::Impact(float X, float Y, float Strength)
{
    if (!Site.splash(X, Y, Strength))
        return;
    ++Impacts;
    if (bSpray)
    {
        Plume.emit(Site, X, Y, Strength, Quality, Impacts);
        if (Curtain.start(Strength, Site.elapsed(), Impacts))
            CrownOrigin = FVector(100. * X, 100. * Y, Site.water(X, Y).surface.z);
    }
    bDirty = true;
    UE_LOG(LogTemp, Display, TEXT("SHOAL splash step=%d x=%.3f y=%.3f"), SimStep, X, Y);
}
bool FShoalStudy::Step(unsigned Remaining)
{
    const double Begin = FPlatformTime::Seconds();
    if (!Site.tick(Remaining))
    {
        UE_LOG(LogTemp, Error, TEXT("SHOAL step failed %d"), SimStep);
        bStop = true;
        return false;
    }
    ++SimStep;
    Marks.step(Site);
    if (bMarker && (bTrim || bCollar) && Material.IsValid())
        Mooring.observe(Site.water(station::Shoal::MarkerX, station::Shoal::MarkerY, Site.markerZ()));
    if (Plume.count())
        Reentries += Plume.advance(Site);
    bDirty = true;
    SimMs += (FPlatformTime::Seconds() - Begin) * 1000.;
    return true;
}

bool FShoalStudy::Command(const FString& Name, const FString& Target)
{
    if (Name == TEXT("water_view"))
    {
        if (Target == TEXT("hud"))
            bHud = true;
        else if (Target == TEXT("clean"))
            bHud = false;
        else
        {
            int32 Id = 0;
            while (Id < ViewCount && Target != ViewLabels[Id])
                ++Id;
            if (Id >= ViewCount)
                return false;
            Select(Id);
        }
    }
    else if (Name == TEXT("water_light"))
    {
        if (Target != TEXT("day") && Target != TEXT("dawn"))
            return false;
        if (!Light(Target == TEXT("dawn")))
            return false;
    }
    else if (Name == TEXT("water_optics"))
    {
        // Presentation only. Keep the water buffers, clock, mooring and spray state.
        int32 NewLevel = -1;
        if (Target != TEXT("linked"))
        {
            NewLevel = 0;
            while (NewLevel < 3 && Target != Budgets[NewLevel])
                ++NewLevel;
            if (NewLevel >= 3)
                return false;
        }
        const int32 OldDrawing = DrawingLevel();
        Optics = NewLevel;
        if (Material.IsValid() && DrawingLevel() != OldDrawing)
        {
            BuildGrid();
            if (Beads.IsValid())
                PrepareSpray();
        }
    }
    else if (Name == TEXT("water_cast"))
    {
        if (Target != TEXT("buoy") && Target != TEXT("empty"))
            return false;
        bMarker = Target == TEXT("buoy");
        if (!Configure())
        {
            bStop = true;
            return false;
        }
    }
    else if (Name == TEXT("water_budget"))
    {
        int32 Id = 0;
        while (Id < 3 && Target != Budgets[Id])
            ++Id;
        if (Id >= 3)
            return false;
        Quality = Id;
        if (!Configure())
        {
            bStop = true;
            return false;
        }
    }
    else if (Name == TEXT("shoal"))
    {
        if (Target == TEXT("pause"))
        {
            bPaused = true;
            Bank = 0;
        }
        else if (Target == TEXT("play"))
            bPaused = false;
        else if (Target == TEXT("step"))
        {
            bPaused = true;
            Bank = 0;
            if (!Step())
                return false;
        }
        else if (Target == TEXT("reset") || Target == TEXT("still") || Target == TEXT("swell"))
        {
            if (Target != TEXT("reset"))
                bCalm = Target == TEXT("still");
            if (!Configure())
            {
                bStop = true;
                return false;
            }
        }
        else if (Target == TEXT("return"))
            bExit = true;
        else if (Target == TEXT("drop"))
        {
            // Keep the keyboard demonstration visible in the tighter lens too.
            if (View == 1)
                Impact(station::Shoal::MarkerX - .32f, station::Shoal::MarkerY + .16f, 1.8f);
            else if (View == 5)
                Impact(-1.75f, .91f, 1.8f);
            else
                Impact(.14f, .16f, 1.8f);
        }
        else
            return false;
    }
    else
        return false;
    UE_LOG(LogTemp, Display, TEXT("SHOAL command %s: %s"), *Target, *Status());
    return true;
}
void FShoalStudy::Action(int32 Id)
{
    if (Id >= 12 && Id < 12 + ViewCount)
        Command(TEXT("water_view"), ViewLabels[Id - 12]);
    if (Id == 4)
        Command(TEXT("shoal"), bPaused ? TEXT("play") : TEXT("pause"));
    if (Id == 5)
        Command(TEXT("shoal"), TEXT("step"));
    if (Id == 6)
        Command(TEXT("shoal"), bCalm ? TEXT("swell") : TEXT("still"));
    if (Id == 7)
        Command(TEXT("shoal"), TEXT("drop"));
    if (Id == 8)
        Command(TEXT("shoal"), TEXT("reset"));
    if (Id == 9)
        Command(TEXT("water_budget"), Budgets[(Quality + 1) % 3]);
    if (Id == 10)
        Command(TEXT("water_view"), bHud ? TEXT("clean") : TEXT("hud"));
    if (Id == 11)
        Command(TEXT("shoal"), TEXT("return"));
}
void FShoalStudy::Input(APlayerController* PC)
{
    auto Tap = [PC](FKey Key) { return PC->WasInputKeyJustPressed(Key); };
    if (RoomHeld() && bHud && Tap(EKeys::Escape))
    {
        FPlatformMisc::RequestExit(false);
        return;
    }
    if (Tap(EKeys::F7) || Tap(EKeys::Escape))
    {
        Action(11);
        return;
    }
    if (Tap(EKeys::SpaceBar))
        Action(4);
    if (Tap(EKeys::F5))
        Action(5);
    if (Tap(EKeys::B))
        Action(6);
    if (Tap(EKeys::Enter))
        Action(7);
    if (Tap(EKeys::R))
        Action(8);
    if (Tap(EKeys::F2))
        Action(9);
    if (Tap(EKeys::O))
        Command(TEXT("water_optics"), Optics < 2 ? Budgets[Optics + 1] : TEXT("linked"));
    if (Tap(EKeys::H))
        Action(10);
    if (Tap(EKeys::L))
        Command(TEXT("water_light"), bDawn ? TEXT("day") : TEXT("dawn"));
    if (Tap(EKeys::P))
        Lab.SaveStill();
    if (Tap(EKeys::M))
        Command(TEXT("water_cast"), bMarker ? TEXT("empty") : TEXT("buoy"));
    if (Tap(EKeys::V))
        Action(12 + (View + 1) % ViewCount);
    const FKey Lenses[] = {EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five, EKeys::Six};
    static_assert(UE_ARRAY_COUNT(Lenses) == ViewCount);
    for (int32 I = 0; I < ViewCount; ++I)
        if (Tap(Lenses[I]))
            Action(12 + I);
    if (Tap(EKeys::MouseScrollUp))
        Magnification = FMath::Max(.46f, Magnification * .9f);
    if (Tap(EKeys::MouseScrollDown))
        Magnification = FMath::Min(1.64f, Magnification / .9f);
    PC->bShowMouseCursor = bHud;
    PC->CurrentMouseCursor = EMouseCursor::Crosshairs;
    float X = 0, Y = 0;
    const bool Down = PC->IsInputKeyDown(EKeys::LeftMouseButton),
               Right = PC->IsInputKeyDown(EKeys::RightMouseButton);
    if (!PC->GetMousePosition(X, Y))
    {
        Site.endDrag();
        bLastDown = Down;
        bRmb = bStroking = false;
        return;
    }
    Lab.Mouse = {X / Lab.ControlScale, Y / Lab.ControlScale};
    const bool Pressed = Tap(EKeys::LeftMouseButton) || (Down && !bLastDown);
    bool OverPanel = false;
    if (bHud)
        for (const auto& Hit : Lab.Hits)
            if (Lab.Mouse.X >= Hit.X && Lab.Mouse.X <= Hit.X + Hit.W && Lab.Mouse.Y >= Hit.Y
                && Lab.Mouse.Y <= Hit.Y + Hit.H)
            {
                OverPanel = true;
                if (Pressed && Hit.Id != INDEX_NONE)
                    Action(Hit.Id);
                break;
            }
    if (Pressed)
        bStroking = !OverPanel;
    if (Right && bRmb && !OverPanel)
    {
        Pan = FMath::Clamp(Pan - (X - LastX) * .002f, -1.3f, 1.3f);
        Tilt = FMath::Clamp(Tilt + (Y - LastY) * .002f, -.89f, .52f);
    }
    if (!Right && !OverPanel && bStroking && (Pressed || Down))
    {
        af::Point P;
        const float W = FMath::Max(1.f, Lab.ScreenWidth);
        if (Lens().pick(Site, 2 * X / W - 1, (Lab.ScreenHeight - 2 * Y) / W, P))
        {
            if (Pressed)
                Impact(P.x, P.y, 1.8f);
            Site.drag(P.x, P.y);
        }
        else
            Site.endDrag();
    }
    if (!Down || Right || OverPanel)
    {
        Site.endDrag();
        bStroking = false;
    }
    LastX = X;
    LastY = Y;
    bLastDown = Down;
    bRmb = Right && !OverPanel;
}

void FShoalStudy::Tick(float RealDt)
{
    if (bStop)
    {
        if (Lab.bCapture || RoomHeld())
            FPlatformMisc::RequestExit(false);
        else
            bExit = true;
        return;
    }
    if (!Lab.bCapture)
    {
        SimMs = 0;
        if (!bPaused)
        {
            Bank = FMath::Min(.1, Bank + double(FMath::Clamp(RealDt, 0.f, .1f)));
            // Spread the new pointer sample over this batch of fixed ticks. A slower
            // draw must not turn a continuous stroke into one impulse then silence.
            const unsigned Due = unsigned(Bank / station::Shoal::Step);
            Bank = FMath::Max(0., Bank - Due * station::Shoal::Step);
            for (unsigned Left = Due; Left > 0; --Left)
                if (!Step(Left))
                    return;
        }
        UpdateDisplay();
        return;
    }
    if (FScreenshotRequest::IsScreenshotRequested())
        return;
    if (Lab.ViewFrame >= Lab.RecordFrames)
    {
        Finalize();
        return;
    }
    const int32 F = Lab.ViewFrame;
    // Reset temporal AA once, then let it settle before frame zero. No hooks during
    // gameplay, unpaced benchmarks or headless physics replays.
    if (F == -FMath::Min(FShoalFilmView::History, Lab.WarmUp) && !Lab.bMeasurePerformance && !GUsingNullRHI)
    {
        Lab.CutView();
        FilmView = FSceneViewExtensions::NewExtension<FShoalFilmView>(Lab);
    }
    if (FilmView)
        FilmView->Exposure = uint32(F + FShoalFilmView::History + 1);
    if (F < 0)
    {
        UpdateDisplay();
        ++Lab.ViewFrame;
        return;
    }
    const double Now = FPlatformTime::Seconds();
    if (LastTime > 0.)
        Intervals.Add(1000. * (Now - LastTime));
    LastTime = Now;
    SimMs = 0;
    if (F == DropFrame)
        Impact(.14f, .16f, 1.8f);
    const int32 Target = StartTick + ((F + 1) * 60 + Lab.FPS / 2) / Lab.FPS;
    while (SimStep < Target)
        if (!Step())
            return;
    UpdateDisplay();
    const auto Sample = Site.water(station::Shoal::MarkerX, station::Shoal::MarkerY);
    Series.Appendf(TEXT("%d,%d,%.8f,%.6f,%.7f,%.7f,%.6f,%.6f,%d,%.10f,%.10f,%.6f,%d,%d,%d,%d\n"), F, SimStep,
                   Site.elapsed(), Site.frontM(), Site.markerZ(), .01 * Sample.surface.z, Site.patch().peakCm(),
                   Site.patch().peakFoam(), Impacts, Site.volume(), Site.boundary(), SimMs, UploadCount, Deferred,
                   Plume.count(), Reentries);
    if (!Lab.bMeasurePerformance)
    {
        const FString Directory =
            FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Takes") / Lab.Take);
        FScreenshotRequest::RequestScreenshot(Directory / FString::Printf(TEXT("frame%05d.png"), F), false, false);
    }
    ++Lab.ViewFrame;
}
void FShoalStudy::Finalize()
{
    Intervals.Sort();
    const int32 N = Intervals.Num();
    const double Median = N ? Intervals[N / 2] : 0., P95 = N ? Intervals[FMath::CeilToInt(N * .95) - 1] : 0.;
    const FString Report = FString::Printf(
        TEXT("{\"frames\":%d,\"ticks\":%d,\"view\":\"%s\",\"quality\":\"%s\",\"mode\":\"%s\","
             "\"impacts\":%d,\"uploads\":%d,\"deferred\":%d,\"median_ms\":%.5f,\"p95_ms\":%.5f,"
             "\"bed\":\"%s\",\"marker\":%d,\"start\":%d,\"rate\":%d,\"spray\":%d,\"light\":\"%s\",\"pass\":%d,"
             "\"mirror\":%d,\"mirror_views\":%d,\"warm\":%d,\"film_views\":%d,"
             "\"optics\":\"%s\",\"linked\":%d,\"lab_assets\":%d,\"runup\":%d}"),
        Lab.ViewFrame, SimStep, ViewLabels[View], Budgets[Quality], bCalm ? TEXT("still") : TEXT("swell"), Impacts,
        UploadCount, Deferred, Median, P95, bOpenBed ? TEXT("open") : TEXT("survey"), int32(bMarker), StartTick,
        Lab.FPS, int32(bSpray), bDawn ? TEXT("dawn") : TEXT("day"), OpticalPass, int32(ReflectedColor.IsValid()),
        MirrorViews, Lab.WarmUp, FilmView ? FilmView->Recorded : 0, Budgets[DrawingLevel()], int32(Optics < 0),
        Lab.LabAssets(), Marks.count());
    const FString Dir = FPaths::ProjectSavedDir() / TEXT("Takes") / Lab.Take;
    if (!FFileHelper::SaveStringToFile(Series, *(Dir / TEXT("water.csv")),
                                       FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM)
        || !FFileHelper::SaveStringToFile(Report, *(Dir / TEXT("report.json")),
                                          FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
    {
        UE_LOG(LogTemp, Error, TEXT("SHOAL cannot save capture measurements"));
    }
    else
    {
        UE_LOG(LogTemp, Display, TEXT("SHOAL END %s"), *Report);
    }
    bStop = true;
    FPlatformMisc::RequestExit(false);
}
