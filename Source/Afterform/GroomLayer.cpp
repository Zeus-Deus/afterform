#include "LabPawn.h"
#include "Components/SkeletalMeshComponent.h"
#include "GroomAsset.h"
#include "GroomComponent.h"
#include "HairStrandsInterface.h"
#include "Materials/MaterialInterface.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

// The authored scalp is rigid to the head joint. Keeping this overlay in the same
// rest coordinates as the optional cap avoids binding the groom to a deforming
// proxy or projecting it onto a different body when the player switches athlete.
void ALabPawn::InitFibreLayer()
{
    const TCHAR* Cmd = FCommandLine::Get();
    if (FParse::Param(Cmd, TEXT("AFLiteHair")))
        bFibreDetail = false;
    if (!IsHairStrandsEnabled(EHairStrandsShaderType::Strands, GMaxRHIShaderPlatform))
        return;
    for (const TCHAR* Name : {TEXT("Mira"), TEXT("Theo")})
    {
        const FString Id = FString::Printf(TEXT("/Game/Lab/Groom/GR_%s.GR_%s"), Name, Name);
        const FString Shader = FString::Printf(TEXT("/Game/Lab/Groom/M_Strand%s.M_Strand%s"), Name, Name);
        auto* Asset = LoadObject<UGroomAsset>(nullptr, *Id);
        auto* Pigment = LoadObject<UMaterialInterface>(nullptr, *Shader);
        if (!Asset || !Pigment || Asset->GetHairGroupsPlatformData().Num() != 1)
            return;
        const auto& Strands = Asset->GetHairGroupsPlatformData()[0].Strands;
        const auto& Box = Strands.GetBounds();
        const auto Count = Strands.BulkData.GetNumCurves();
        // A bad export or a platform stripping strands must never leave a bald athlete.
        if (!Strands.HasValidData() || Count < 26000 || !Box.IsValid || Box.Min.Z < 145. || Box.Max.Z > 188.
            || Box.Min.X < -12. || Box.Max.X > 12. || Box.GetCenter().Y < 2. || Box.GetCenter().Y > 10.)
        {
            UE_LOG(LogTemp, Warning, TEXT("AF using fitted hair instead: %s %u %s"), Name, Count, *Box.ToString());
            return;
        }
        CurveCounts[Styles.Num()] = Count;
        Styles.Add(Asset);
        FibreMaterials.Add(Pigment);
    }
    for (int32 I = 0; I < 2; ++I)
    {
        auto* Hair = NewObject<UGroomComponent>(this);
        Hair->SetMobility(EComponentMobility::Movable);
        Hair->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Hair->SetCanEverAffectNavigation(false);
        Hair->SetVisibility(false);
        // The short undercoat uses the head joint. The independent, long bundle
        // is driven by Afterform Hair on the lab clock, never a second solver.
        Hair->SimulationSettings.bOverrideSettings = true;
        Hair->SimulationSettings.SolverSettings.bEnableSimulation = false;
        Hair->RegisterComponent();
        Hair->SetEnableSimulation(false);
        HairLayers.Add(Hair);
    }
    bStrandSupport = true;
}

void ALabPawn::UpdateFibreLayer()
{
    if (!bStrandSupport || JointPositions.Num() != 20 || JointRotation.Num() != 20)
        return;
    const bool Active = bFibreDetail && !HasCap();
    if (Active && bCapture && ViewFrame >= 0)
        ++StrandFrames;
    const FQuat Head = JointRotation[5];
    const FVector Origin = JointPositions[5] - Head.RotateVector(Library[Athlete].Joints[5].Rest);
    for (int32 K = 0; K < HairLayers.Num(); ++K)
    {
        auto* Hair = HairLayers[K].Get();
        const bool Show = Active && (K == 0 || bCompare);
        if (Show)
        {
            const auto World = (K == 0 ? Body : Control)->GetComponentTransform();
            Hair->SetWorldLocationAndRotation(World.TransformPosition(Origin), World.GetRotation() * Head);
            if (Hair->GroomAsset != Styles[Athlete])
            {
                Hair->SetGroomAsset(Styles[Athlete]);
                Hair->SetMaterial(0, FibreMaterials[Athlete]);
                Hair->SetEnableSimulation(false);
            }
        }
        if (Hair->IsVisible() != Show)
            Hair->SetVisibility(Show);
    }
}
