#include "LabPawn.h"
#include "ShoreLab.h"
#include "ShorePool.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/RectLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Engine/TextureCube.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkyLight.h"
#include "EngineUtils.h"
#include "Engine/World.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

// Location probes are local recordings of the *illumination*, not baked images of the subjects.
// A movable key supplies cast shadows, with two broad reflectors and a matched skylight.
namespace
{
struct FStudioLight
{
    FVector Source;
    FLinearColor Tint;
    float Lux, Spread, Ambient;
    float Fill, Rim;
    FLinearColor Floor;
};
const FStudioLight Locations[] = {
    {{396, -385, 768}, {1, .89, .787}, 2.92f, 3.8f, .55f, 22.f, 22.f, {.32, .34, .36}},
    {{475, -699, 478}, {1, .951, .902}, 2.82f, 8.5f, .866f, 8.6f, 17.4f, {.18, .24, .33}},
    {{485, 665, 590}, {1, .929, .846}, 2.86f, 6.6f, .99f, 16.4f, 18.5f, {.33, .405, .436}},
    {{530, -526, 470}, {1, .912, .855}, 2.14f, 10.1f, .58f, 15.5f, 34.f, {.19, .175, .16}}};
} // namespace
FRoomLightEdit ALabPawn::DefaultLighting(int32 Room, int32 Look) const
{
    FRoomLightEdit Edit;
    if (Look == 0)
        return Edit;

    // These are starting positions of the seven live dials, not post-process filters.
    // Aim from a consistent side of the athlete in each room while retaining the
    // actual room HDR probe, colour balance, key width and exposure calibration.
    struct FRecipe
    {
        float HeadingDeg, HeightDeg, Key, Fill, Rim, Warmth, Exposure;
    };
    constexpr FRecipe Recipes[] = {
        {48.f, 31.f, 1.24f, .52f, .74f, -.21f, -.08f},
        {-65.f, 13.f, 1.38f, .37f, .61f, .78f, -.16f},
        {117.f, 27.f, 1.58f, .62f, 1.69f, -.27f, -.26f},
    };
    static_assert(UE_ARRAY_COUNT(Recipes) + 1 == LookCount);
    const auto& R = Recipes[Look - 1];
    const FRotator Base = Locations[Room].Source.Rotation();
    Edit.Dial[0] = .5f + FRotator::NormalizeAxis(R.HeadingDeg - Base.Yaw) / 360.f;
    Edit.Dial[1] = FMath::Clamp(.5f + float(R.HeightDeg - Base.Pitch) / 48.f, 0.f, 1.f);
    Edit.Dial[2] = .5f * R.Key;
    Edit.Dial[3] = .5f * R.Fill;
    Edit.Dial[4] = .5f * R.Rim;
    Edit.Dial[5] = .5f + .5f * R.Warmth;
    Edit.Dial[6] = .5f + R.Exposure / 2.4f;
    return Edit;
}
const TCHAR* ALabPawn::LookName() const
{
    static const TCHAR* Names[] = {TEXT("Room"), TEXT("Window"), TEXT("Dusk"), TEXT("Rim")};
    static_assert(UE_ARRAY_COUNT(Names) == LookCount);
    return Names[PhotoLook[Stage]];
}
void ALabPawn::SelectLook(int32 Index, bool User)
{
    if (Index < 0 || Index >= LookCount || Index == PhotoLook[Stage])
        return;
    if (Drag >= 60 && Drag < 60 + FRoomLightEdit::Count)
        Drag = -1;
    PhotoLook[Stage] = Index;
    UpdateLights();
    if (Shore && Shore->Hall && Shore->Hall->bInPool)
        Shore->Hall->Mount(true);
    // Discard the previous light history but leave the pose and grip intact.
    CutView();
    if (User)
    {
        bDirty = true;
        ShowNote(FString::Printf(TEXT("%s light  /  F2 to adjust"), LookName()));
    }
}
void ALabPawn::DisableGalleryLights()
{
    // The sample level contains several authored suns. The lab uses its own key;
    // Shoal supplies its own light to the materials and never needs those suns.
    for (TActorIterator<ADirectionalLight> It(GetWorld()); It; ++It)
        It->GetLightComponent()->SetVisibility(false);
}

void ALabPawn::InitRooms()
{
    UWorld* W = GetWorld();
    RoomArt.Add(nullptr);
    Probes.Add(LoadObject<UTextureCube>(nullptr, TEXT("/Game/Hall/Maps/Ambient.Ambient")));
    for (auto N : {TEXT("Gym"), TEXT("Deck"), TEXT("Cove")})
    {
        FString Path = FString::Printf(TEXT("/Game/Hall/Stage/SM_%s.SM_%s"), N, N);
        RoomArt.Add(LoadObject<UStaticMesh>(nullptr, *Path));
        Path = FString::Printf(TEXT("/Game/Hall/Stage/Maps/Env%s.Env%s"), N, N);
        Probes.Add(LoadObject<UTextureCube>(nullptr, *Path));
    }
    for (TActorIterator<AStaticMeshActor> it(W); it; ++it)
    {
        UStaticMesh* Asset = it->GetStaticMeshComponent()->GetStaticMesh();
        if (!Asset)
            continue;
        if (Asset->GetName() == TEXT("SM_Gallery") || Asset->GetName() == TEXT("SM_Vista"))
            Track.Add(*it);
    }
    for (TActorIterator<ASkyLight> it(W); it; ++it)
    {
        Sky = it->FindComponentByClass<USkyLightComponent>();
        if (Sky)
            break;
    }
    StageMesh = NewObject<UStaticMeshComponent>(this);
    StageMesh->SetMobility(EComponentMobility::Movable);
    StageMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    StageMesh->SetCastShadow(false);
    StageMesh->SetAbsolute(true, true, true);
    StageMesh->RegisterComponent();
    StageMesh->SetWorldLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);
    KeyLight = NewObject<UDirectionalLightComponent>(this);
    KeyLight->SetMobility(EComponentMobility::Movable);
    KeyLight->SetDynamicShadowDistanceMovableLight(2850.f);
    KeyLight->SetDynamicShadowCascades(4);
    KeyLight->SetShadowBias(.39f);
    KeyLight->SetCastShadows(true);
    KeyLight->ContactShadowLengthInWS = true;
    KeyLight->ContactShadowLength = 7.8f;
    KeyLight->ContactShadowCastingIntensity = .63f;
    KeyLight->SetAtmosphereSunLight(false);
    KeyLight->RegisterComponent();
    for (int k = 0; k < 2; k++)
    {
        auto* Light = NewObject<URectLightComponent>(this);
        Light->SetMobility(EComponentMobility::Movable);
        Light->SetIntensityUnits(ELightUnits::Candelas);
        Light->SetCastShadows(false);
        Light->SetAttenuationRadius(1410);
        Light->SetSourceWidth(k ? 157 : 340);
        Light->SetSourceHeight(k ? 319 : 240);
        Light->SetBarnDoorAngle(87);
        Light->SetBarnDoorLength(9);
        Light->SetupAttachment(GetRootComponent());
        Light->RegisterComponent();
        Reflectors.Add(Light);
    }
    int32 Requested = Stage;
    FParse::Value(FCommandLine::Get(), TEXT("AFStage="), Requested);
    ChangeStage(Requested, false);
}
void ALabPawn::ChangeStage(int32 Index, bool User)
{
    if (!Sky || RoomArt.Num() < 4 || Reflectors.Num() != 2)
        return;
    Index = FMath::Clamp(Index, 0, 3);
    if ((Index != 0 && !RoomArt[Index]) || !Probes[Index])
    {
        Index = 0;
        UE_LOG(LogTemp, Error, TEXT("AF missing location asset"));
    }
    if (User)
    {
        ReleaseContact(true);
        bDirty = true;
        At = FVector::ZeroVector;
        Speed = 0;
        Travel = FVector::ZeroVector;
        Tissue->ResetMotion();
    }
    Stage = Index;
    StageSeen |= 1u << Index;
    CutView();
    for (const auto& M : Track)
        if (M)
            M->SetActorHiddenInGame(Stage != 0);
    // Slot numbers belong to a room, not this component. Drop the pool
    // override before a different mesh can reuse that slot for its floor.
    StageMesh->EmptyOverrideMaterials();
    PoolSurface = nullptr;
    StageMesh->SetStaticMesh(RoomArt[Stage]);
    if (Stage == 2)
    {
        const int32 Slot = StageMesh->GetMaterialIndex(TEXT("Water"));
        if (Slot != INDEX_NONE)
            PoolSurface = StageMesh->CreateDynamicMaterialInstance(Slot);
        if (!PoolSurface)
            UE_LOG(LogTemp, Warning, TEXT("AF pool surface not found"));
    }
    StageMesh->SetVisibility(Stage != 0);
    const auto& L = Locations[Stage];
    UpdateLights();
    Sky->SetCubemap(Probes[Stage]);
    Sky->SetLowerHemisphereColor(L.Floor);
    Sky->SetIntensity(L.Ambient);
    UE_LOG(LogTemp, Display, TEXT("AF LOCATION %d room=%s sky=%s"), Stage,
           Stage == 0 ? TEXT("Track") : *RoomArt[Stage]->GetName(), *Probes[Stage]->GetName());
}
void ALabPawn::SetLightDial(int Index, float Value)
{
    if (Index < 0 || Index >= FRoomLightEdit::Count || !FMath::IsFinite(Value))
        return;
    float& V = CurrentLighting().Dial[Index];
    const float Target = FMath::Clamp(Value, 0.f, 1.f);
    if (FMath::IsNearlyEqual(Target, V))
        return;
    V = Target;
    if (Index != 6)
        UpdateLights();
    bDirty = true;
}
void ALabPawn::UpdateLights()
{
    if (!KeyLight || Reflectors.Num() != 2)
        return;
    const auto& L = Locations[Stage];
    const auto& D = CurrentLighting();
    const float Amount = D.Warmth();
    const FLinearColor Shift = Amount < 0
                                   ? FLinearColor(1.f + Amount * .36f, 1.f + Amount * .102f, 1.f - Amount * .30f)
                                   : FLinearColor(1.f + Amount * .19f, 1.f - Amount * .08f, 1.f - Amount * .47f);
    FRotator Angle = L.Source.Rotation();
    Angle.Yaw += D.Yaw();
    Angle.Pitch = FMath::Clamp(Angle.Pitch + D.Pitch(), 5., 84.);
    const FVector Source = Angle.Vector();
    KeyLight->SetLightColor(L.Tint * Shift, false);
    KeyLight->SetIntensity(L.Lux * D.Key());
    KeyLight->SetLightSourceAngle(L.Spread);
    KeyLight->SetWorldRotation((-Source).Rotation());
    const FVector Origin(0, 0, 101);
    const FVector Base = Source.GetSafeNormal2D();
    const FVector Side(-Base.Y, Base.X, 0);
    for (int k = 0; k < 2; k++)
    {
        auto* R = Reflectors[k].Get();
        FVector Rail = k ? -Base * 281. - Side * 118. : Base * 22. + Side * 330.;
        if (k)
        {
            // Keep the edge light on the rear rail of the set. Rotating a
            // key behind the subject must not make the bright rim a second
            // frontal key. Ease through the turn at either end of the rail.
            constexpr double End = 35.;
            const double X = FMath::Abs(Rail.X);
            Rail.X = X >= End ? -X : -.5 * (End + X * X / End);
        }
        else if (Base.X < 0.)
        {
            // A back key would otherwise swing the big bounce behind the
            // actor too. Bring it around the side on a constant-radius arc.
            // Use the physical emitter for both the skin and the eye glint.
            const double Mix = FMath::SmoothStep(0., .62, -Base.X);
            Rail = FMath::Lerp(Rail, FVector(250., -225., 0.), Mix).GetSafeNormal() * Rail.Size();
        }
        const FVector P = Origin + Rail + FVector(0, 0, k ? 131 : 76);
        R->SetRelativeLocationAndRotation(P, (Origin - P).Rotation());
        R->SetLightColor(k ? FLinearColor(.81, .914, 1.) : FLinearColor(.94, .97, 1.), false);
        R->SetIntensity(k ? L.Rim * D.Rim() : L.Fill * D.Fill());
    }
}
FVector ALabPawn::ClampCourse(FVector P) const
{
    if (Stage == 0)
    {
        P.X = FMath::Clamp(P.X, -1670., 1670.);
        P.Y = FMath::Clamp(P.Y, -504., 504.);
    }
    if (Stage == 1)
        P = P.GetClampedToMaxSize2D(896.);
    if (Stage == 2)
    {
        P.X = FMath::Max(P.X, -165.);
        P = P.GetClampedToMaxSize2D(919.);
    }
    if (Stage == 3)
        P = P.GetClampedToMaxSize2D(429.);
    return P;
}
