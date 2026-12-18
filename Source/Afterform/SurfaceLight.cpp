#include "LabPawn.h"
#include "ShoreLab.h"
#include "ShorePool.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/RectLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

void ALabPawn::UpdateCap()
{
    // The head is rigid. Keep this shell separate so that neither the ponytail nor
    // the comparison copy can clip the silicone. Rest-vertex positions stay editable.
    const bool Enabled = HasCap() && Caps.Num() == 2;
    for (auto* Mesh : {Body.Get(), Control.Get()})
        Mesh->ShowMaterialSection(4, 4, !Enabled, 0);
    for (auto& Cap : Caps)
    {
        Cap->SetVisibility(false);
        Cap->SetStaticMesh(Enabled ? CapMeshes[Athlete].Get() : nullptr);
    }
}
void ALabPawn::InitSurfaceLight()
{
    for (const auto* Name : {TEXT("Mira"), TEXT("Theo")})
    {
        const FString Path = FString::Printf(TEXT("/Game/Lab/Pool/SM_%sCap.SM_%sCap"), Name, Name);
        CapMeshes.Add(LoadObject<UStaticMesh>(nullptr, *Path));
        auto* Cap = NewObject<UStaticMeshComponent>(this);
        Cap->SetMobility(EComponentMobility::Movable);
        Cap->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Cap->SetCanEverAffectNavigation(false);
        Cap->SetVisibility(false);
        Cap->RegisterComponent();
        Caps.Add(Cap);
    }
    // The projected foot darkening models the small near-field part of the skylight
    // occluded by the shoes. It complements (does not replace) the key's cast shadow.
    bGlint = !FParse::Param(FCommandLine::Get(), TEXT("AFNoGlint"));
    if (FParse::Param(FCommandLine::Get(), TEXT("AFNoOcclusion")))
        return;
    auto* Plane = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
    auto* Material =
        LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Hall/Stage/M_SoleOcclusion.M_SoleOcclusion"));
    if (!Plane || !Material)
    {
        UE_LOG(LogTemp, Error, TEXT("AF missing ground occlusion"));
        return;
    }
    for (int K = 0; K < 8; ++K)
    {
        auto* Patch = NewObject<UStaticMeshComponent>(this);
        Patch->SetMobility(EComponentMobility::Movable);
        Patch->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Patch->SetCanEverAffectNavigation(false);
        Patch->SetCastShadow(false);
        Patch->SetStaticMesh(Plane);
        auto* Instance = UMaterialInstanceDynamic::Create(Material, this);
        Patch->SetMaterial(0, Instance);
        Patch->SetVisibility(false);
        Patch->RegisterComponent();
        Patches.Add(Patch);
        Densities.Add(Instance);
    }
}
void ALabPawn::BindOptics()
{
    // Reset per-instance material overrides before switching meshes. Index 0 is the sports kit.
    for (auto* M : {Body.Get(), Control.Get()})
        M->SetMaterial(1, nullptr);
    EyeLights.Reset();
    for (auto* M : {Body.Get(), Control.Get()})
    {
        auto* Lens = M->CreateDynamicMaterialInstance(1);
        if (Lens)
            EyeLights.Add(Lens);
    }
}
void ALabPawn::UpdateSurfaceLight(float Dt)
{
    if (JointPositions.Num() != 20 || JointRotation.Num() != 20)
        return;
    const auto& L = Library[Athlete];
    const bool Bare = Kits[Athlete] >= 2;
    const bool Shine = bGlint;
    // Both irises respond to light arriving at the head. Camera exposure
    // affects the photograph, not the pupil. Keep this active when posing.
    if (KeyLight)
    {
        const auto& Edit = CurrentLighting();
        const FVector Face = Body->GetComponentTransform().TransformVectorNoScale(
            JointRotation[5].RotateVector(FVector::YAxisVector));
        const float Facing = FMath::Max(0.f, float(Face.Dot(-KeyLight->GetForwardVector())));
        const float Stimulus = Edit.Key() * (.35f + .5f * Facing) + .16f * Edit.Fill() + .07f * Edit.Rim();
        const float U = FMath::Clamp((Stimulus - .26f) / 1.26f, 0.f, 1.f);
        const float Target = 1.216f - .412f * U * U * (3.f - 2.f * U);
        const float Rate = Target < PupilScale ? 5.65f : 2.92f;
        PupilScale = bStaticPupil ? 1.f : FMath::Lerp(PupilScale, Target, 1.f - FMath::Exp(-Rate * Dt));
    }

    auto Vector = [](FVector V) { return FLinearColor(V.X, V.Y, V.Z, 0); };
    float Highest = 0.f, MinLift = 999.f;
    for (int Twin = 0; Twin < 2; ++Twin)
    {
        auto* M = Twin ? Control.Get() : Body.Get();
        const auto X = M->GetComponentTransform();
        const bool Show = Twin == 0 || bCompare;
        if (Caps.IsValidIndex(Twin))
        {
            const bool On = Show && HasCap();
            UStaticMeshComponent* Cap = Caps[Twin].Get();
            if (On)
            {
                const FQuat Head = JointRotation[5];
                const FVector Base = JointPositions[5] - Head.RotateVector(L.Joints[5].Rest);
                Cap->SetWorldLocationAndRotation(X.TransformPosition(Base), X.GetRotation() * Head);
            }
            Cap->SetVisibility(On);
        }
        if (Show && EyeLights.IsValidIndex(Twin))
            EyeLights[Twin]->SetScalarParameterValue(TEXT("PupilScale"), PupilScale);
        if (Show && Shine && EyeLights.IsValidIndex(Twin) && KeyLight && Reflectors.Num() == 2)
        {
            // Fitted centres in rest space. Follow this frame's head transform, not last frame's sockets.
            const double Horizontal = .115 * M->GetMorphTarget(TEXT("Look"));
            const double Vertical = .026 + .085 * M->GetMorphTarget(TEXT("LookUp"));
            auto Globe = [&](double Side)
            {
                // The wet dome has a shorter radius than the eyeball. Its centre also
                // follows the gaze; moving highlights should not slide outside the lids.
                const FVector Direction = FVector(Horizontal - .018 * Side, 1., Vertical).GetSafeNormal();
                const FVector Centre =
                    EyePosition(Side) + JointRotation[5].RotateVector(Direction * (Athlete ? .674 : .636));
                return Vector(X.TransformPosition(Centre));
            };
            auto* Lens = EyeLights[Twin].Get();
            // Both eyes share the visual axis. The shader adds each island's fitted convergence
            // before tracing to the recessed iris. The zero vector selects the paired reference.
            const FVector VisualAxis = JointRotation[5].RotateVector(FVector(Horizontal, 1., Vertical));
            Lens->SetVectorParameterValue(
                TEXT("EyeAxisWS"),
                Vector(bLensReference ? FVector::ZeroVector : X.TransformVectorNoScale(VisualAxis)));
            Lens->SetScalarParameterValue(TEXT("LidClosure"), Blink);
            Lens->SetVectorParameterValue(TEXT("HeadUpWS"), Vector(X.TransformVectorNoScale(
                                                                JointRotation[5].RotateVector(FVector::UpVector))));
            Lens->SetVectorParameterValue(TEXT("GlobeL"), Globe(1));
            Lens->SetVectorParameterValue(TEXT("GlobeR"), Globe(-1));
            // Vector direction identifies the emitter; its length is the edited gain.
            Lens->SetVectorParameterValue(TEXT("SunWS"),
                                          Vector(-KeyLight->GetForwardVector() * CurrentLighting().Key()));
            Lens->SetVectorParameterValue(
                TEXT("FillWS"),
                Vector(
                    (Reflectors[0]->GetComponentLocation() - X.TransformPosition(JointPositions[5])).GetSafeNormal()
                    * CurrentLighting().Fill()));
        }
        if (Patches.Num() != 8)
            continue;
        for (int Side = 0; Side < 2; ++Side)
        {
            const auto& Sole = L.Ground[Bare ? 1 : 0][Side];
            int J = Sole.Joint;
            const auto Rotation = X.GetRotation() * JointRotation[J];
            const FVector Origin = X.TransformPosition(JointPositions[J]);
            const FVector Up = Rotation.UnrotateVector(FVector::UpVector);
            const float Scale = Athlete ? 1.12f : 1.f;
            const FVector Forward = Rotation.RotateVector(FVector::YAxisVector).GetSafeNormal2D();
            FVector2D Extents[2] = {FVector2D(1.e3, -1.e3), FVector2D(1.e3, -1.e3)};
            double Heights[2] = {1000., 1000.};
            for (const auto& P : Sole.Points)
            {
                const int I = P.Y > 6.2f * Scale ? 1 : 0;
                const double H = Up.X * P.X + Up.Y * P.Y + Up.Z * P.Z;
                Heights[I] = FMath::Min(Heights[I], Origin.Z + H);
                Extents[I].X = FMath::Min(Extents[I].X, double(P.Y));
                Extents[I].Y = FMath::Max(Extents[I].Y, double(P.Y));
            }
            for (int I = 0; I < 2; ++I)
            {
                const int Index = Twin * 4 + Side * 2 + I;
                auto* Patch = Patches[Index].Get();
                const bool OnSteps=Shore&&Shore->Mode==FShoreLab::Exit;
                const double DeckZ=OnSteps?FShorePool::Floor(Origin.X):0.;
                const float H = FMath::Max(0., Heights[I]-DeckZ);
                const float Weight = (OnSteps ? .79f : Bare ? .54f : .63f) * FMath::Exp(-H * .27f);
                Highest = FMath::Max(Highest, Weight);
                MinLift = FMath::Min(MinLift, H);
                const bool Visible = Show && Weight > .005f && (!OnSteps||DeckZ>=0);
                Patch->SetVisibility(Visible);
                if (!Visible)
                    continue;
                const double Long = FMath::Lerp(Extents[I].X, Extents[I].Y, I ? .49 : .44);
                FVector Center = Origin
                                 + Rotation.RotateVector(FVector((Side ? -1. : 1.) * (I ? .78 : .03), Long,
                                                                 -(Bare ? 6.86 : 8.09) * Scale));
                Center.Z = Stage == 0 ? .33 : Stage == 1 ? .2 : OnSteps ? .31 : .12;
                const double Size = (Bare ? .89 : 1.) * Scale;
                const double Width = (I ? 26. : 22.) * Size + H * 1.52;
                const double Length = (I ? 37.5 : 33.) * Size + H * 1.32;
                Patch->SetWorldTransform(
                    FTransform(Forward.Rotation(), Center, FVector(Length * .01, Width * .01, 1.)));
                Densities[Index]->SetScalarParameterValue(TEXT("Density"), Weight);
            }
        }
    }
    if (bCapture && Patches.Num() == 8)
    {
        ++SoleSamples;
        SolePeak = FMath::Max(SolePeak, Highest);
        if (MinLift > 10.f)
            SoleFlight = FMath::Min(SoleFlight, Highest);
    }
}
