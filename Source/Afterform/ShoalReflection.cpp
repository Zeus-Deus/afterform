#include "ShoalStudy.h"
#include "LabPawn.h"
#include "ShoalMirror.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Engine/Texture2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Materials/MaterialInstanceDynamic.h"

// A game-only reflection of the two instanced scan families. No sky, water, other actors,
// recursive scene capture, collision or CPU image readback. Reduced budgets have no camera or RT.
void FShoalStudy::ReleaseMirror()
{
    if (ReflectedView.IsValid())
    {
        ReflectedView->TextureTarget = nullptr;
        Lab.ShoalObjects.Remove(ReflectedView.Get());
        ReflectedView->DestroyComponent();
        ReflectedView.Reset();
    }
    if (ReflectedColor.IsValid())
    {
        if (Material.IsValid())
        {
            Material->SetTextureParameterValue(TEXT("RockView"), Maps.Get());
            Material->SetVectorParameterValue(TEXT("Mirror"), FLinearColor(0, 0, 0, 0));
        }
        Lab.ShoalObjects.Remove(ReflectedColor.Get());
        ReflectedColor.Reset();
    }
    ReflectedFrame = -1;
}
void FShoalStudy::UpdateMirror(const station::Lens& Camera, const FVector& Origin)
{
    if (DrawingLevel() < 2 || !bUseMirror)
    {
        ReleaseMirror();
        Material->SetVectorParameterValue(TEXT("Look"),
                                          FLinearColor(float(OpticalPass), 0, 0, float(Site.elapsed())));
        return;
    }
    const auto M = station::mirror(Camera, Lab.ScreenWidth / FMath::Max(1.f, Lab.ScreenHeight));
    if (!ReflectedView.IsValid())
    {
        auto* Target = NewObject<UTextureRenderTarget2D>(&Lab);
        Target->ClearColor = FLinearColor(0, 0, 0, 0);
        Target->AddressX = TA_Clamp;
        Target->AddressY = TA_Clamp;
        Target->Filter = TF_Bilinear;
        Target->InitCustomFormat(M.nx, M.ny, PF_FloatRGBA, true);
        Lab.ShoalObjects.Add(Target);
        ReflectedColor = Target;
        auto* Capture = NewObject<USceneCaptureComponent2D>(&Lab);
        Capture->bCaptureEveryFrame = false;
        Capture->bCaptureOnMovement = false;
        Capture->bAlwaysPersistRenderingState = false;
        Capture->bIgnoreScreenPercentage = true;
        Capture->CaptureSource = ESceneCaptureSource::SCS_SceneColorSceneDepth;
        Capture->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
        Capture->TextureTarget = Target;
        Capture->ShowFlags.SetAtmosphere(false);
        Capture->ShowFlags.SetFog(false);
        Capture->ShowFlags.SetVolumetricFog(false);
        Capture->ShowFlags.SetDynamicShadows(false);
        Capture->ShowFlags.SetAntiAliasing(false);
        Capture->ShowFlags.SetTemporalAA(false);
        Capture->ShowFlags.SetPostProcessing(false);
        Capture->ShowFlags.SetMotionBlur(false);
        Capture->ShowFlags.SetTranslucency(false);
        Capture->ShowFlags.SetDecals(false);
        Capture->ShowFlags.SetParticles(false);
        for (const auto& Item : DisplayObjects)
            if (auto* Rock = Cast<UInstancedStaticMeshComponent>(Item.Get()))
                Capture->ShowOnlyComponent(Rock);
        Capture->RegisterComponent();
        ReflectedView = Capture;
        Lab.ShoalObjects.Add(Capture);
        Material->SetTextureParameterValue(TEXT("RockView"), Target);
        ReflectedFrame = -1;
    }
    if (ReflectedColor->SizeX != M.nx || ReflectedColor->SizeY != M.ny)
    {
        ReflectedColor->ResizeTarget(M.nx, M.ny);
        ReflectedFrame = -1;
    }
    const FVector Location = Origin + 100. * FVector(M.eye.x, M.eye.y, M.eye.z);
    const FRotator Rotation = FVector(M.forward.x, M.forward.y, M.forward.z).Rotation();
    const float FOV = 2.f * FMath::RadiansToDegrees(FMath::Atan(M.width));
    auto* Capture = ReflectedView.Get();
    if (ReflectedFrame == UploadCount && Capture->GetComponentLocation().Equals(Location, .0001)
        && Capture->GetComponentRotation().Equals(Rotation, .0001) && FMath::IsNearlyEqual(Capture->FOVAngle, FOV))
        return;
    Capture->SetWorldLocationAndRotation(Location, Rotation);
    Capture->FOVAngle = FOV;
    Capture->CaptureSceneDeferred();
    ReflectedFrame = UploadCount;
    ++MirrorViews;
    Material->SetVectorParameterValue(TEXT("Mirror"), FLinearColor(M.forward.x, M.forward.y, M.forward.z, M.width));
    Material->SetVectorParameterValue(
        TEXT("Look"), FLinearColor(float(OpticalPass), float(M.nx) / M.ny, 0, float(Site.elapsed())));
}
