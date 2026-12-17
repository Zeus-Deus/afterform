#include "LabPawn.h"
#include "Camera/CameraTypes.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"
#include "Components/SkeletalMeshComponent.h"

void ALabPawn::CutView()
{
    if (auto* PC = Cast<APlayerController>(GetController()))
        if (PC->PlayerCameraManager)
            PC->PlayerCameraManager->SetGameCameraCutThisFrame();
}
void ALabPawn::SetAngle(int32 NewView)
{
    if (NewView < 0 || NewView > 2)
        return;
    ViewBits |= 1u << NewView;
    Orbit = FRotator::NormalizeAxis(Heading + 90.f * NewView);
    Pitch = 5.5f;
    bFollow = false;
    CutView();
}
FVector ALabPawn::EyePosition(double Side) const
{
    // Same fitted rest points used for corneal reflections and the head camera.
    const FVector Centre = Athlete ? FVector(3.0090 * Side, 13.1796, 172.2352)
                                   : FVector(3.0314 * Side, 12.1195, 158.8372);
    return JointPositions[5] + JointRotation[5].RotateVector(Centre - Library[Athlete].Joints[5].Rest);
}
void ALabPawn::ToggleHeadshot()
{
    if (bHeadshot)
    {
        bHeadshot = false;
        TargetZoom = RememberZoom;
        Pan = SavedPan;
        return;
    }
    if (bCompare)
    {
        ShowNote(TEXT("Close-up needs solo view  /  V"));
        return;
    }
    if (!Body || JointPositions.Num() != 20 || JointRotation.Num() != 20)
        return;
    FocusSurface(false);
    RememberZoom = TargetZoom;
    SavedPan = Pan;
    Pan = 0.f;
    TargetZoom = .314f;
    bHeadshot = true;
    bFollow = false;
}
void ALabPawn::FocusSurface(bool Enable)
{
    if (Enable == bFocused)
        return;
    if (!Enable)
    {
        bFocused = false;
        TargetZoom = RememberZoom;
        Pan = 0;
        return;
    }
    if (!Body || JointPositions.Num() != 20 || AnchorIndices.Num() != 9 || !Tissue)
        return;
    const FSurfaceHit& Chosen = bHolding ? Held : Hovered;
    if (HasHand() && Chosen.Valid())
    {
        FocusLocal = Body->GetComponentTransform().InverseTransformPosition(Chosen.Point);
    }
    else
    {
        // If a button has moved the cursor off the body, use the graph's last picked region.
        const int J = AnchorIndices[FocusRegion];
        FocusLocal = JointPositions[J] + JointRotation[J].RotateVector(Tissue->Bindings[FocusRegion].Offset);
    }
    FocusLocal.Z -= CamLift;
    Pan = 0;
    RememberZoom = TargetZoom;
    TargetZoom = bCompare ? .68f : .468f;
    bFocused = true;
    bFollow = false;
    ++FocusCount;
}
void ALabPawn::TrialDepth()
{
    // One uninterrupted UI grip. Orbit to the silhouette while the mouse is held;
    // change only the request along the tracked triangle's normal.
    const int K = ViewFrame;
    if (K == 0)
    {
        Act(12);
        SelectHand(afterform::LocalContact::Grab);
        SetAngle(0);
        SetKnob(1, .41f);
        SetKnob(6, .36f);
        SetKnob(8, .25f);
        Shape = Profiles[Athlete];
        Force = .59f;
    }
    if (JointPositions.Num() != 20)
        return;
    if (K <= 25)
    {
        const int J = AnchorIndices[2];
        const FVector P = JointPositions[J] + JointRotation[J].RotateVector(Tissue->Bindings[2].Offset);
        SweepPoint = ProjectPoint(Body->GetComponentTransform().TransformPosition(P));
        Pointer(SweepPoint, K == 25, K == 25, false);
        if (K == 6)
        {
            UpdateHand(0);
            FocusRegion = 2;
            FocusSurface(true);
        }
        return;
    }
    const float T = FMath::Clamp((K - 25.f) / 25.f, 0.f, 1.f);
    Orbit = 81.f * T * T * (3.f - 2.f * T);
    Pointer(SweepPoint, false, K < 130, false);
    if (K == 54 || K == 58 || K == 62 || K == 66)
        AdjustGrip(1.f);
    if (K >= 83 && K <= 107 && (K - 83) % 3 == 0)
        AdjustGrip(-1.f);
}
void ALabPawn::TrialObservation()
{
    // Use screen-space gestures through the normal live pointer path, including a moving grab.
    const int Unit = FPS * 3, Shot = ViewFrame / Unit, Frame = ViewFrame % Unit;
    const float T = Frame / float(FPS);
    if (Shot > 4)
    {
        if (Frame == 0)
        {
            SelectHand(0);
            FocusSurface(false);
            Act(12);
            SetAngle(2);
        }
        return;
    }
    const int Tools[] = {1, 4, 2, 3, 5};
    const int Regions[] = {7, 2, 5, 7, 2};
    const int Tool = Tools[Shot], Region = Regions[Shot];
    if (Frame == 0)
    {
        FocusSurface(false);
        Zoom = TargetZoom = 1;
        FocusBlend = 0;
        Act(12);
        if (Shot == 0)
        {
            ChangeStage(1);
            ChooseKit(1);
            SetKnob(3, .55);
            SetKnob(1, .39);
            SetKnob(8, .26);
        }
        if (Shot == 1)
        {
            ChooseKit(0);
            SetKnob(1, .57);
            SetKnob(6, .35);
        }
        if (Shot == 2)
        {
            ChangeAvatar(1);
            ChangeStage(0);
            ChooseKit(1);
            SetKnob(4, .59);
        }
        if (Shot == 3)
        {
            ChangeStage(1);
            SetKnob(3, .66);
        }
        if (Shot == 4)
        {
            ChangeStage(3);
            ChooseKit(0);
            SetKnob(1, .44);
        }
        Shape = Profiles[Athlete];
        SelectHand(Tool);
        Force = .73f;
        SetAngle(Shot == 0 ? 1 : 0);
        const float Angle[] = {-52.f, 23.f, -20.f, -44.f, 32.f};
        Orbit = Angle[Shot];
        Pitch = 5;
        bSlow = Tool == 1 || Tool == 4 || Tool == 5;
    }
    if (Shot == 3 && Frame == FMath::RoundToInt(FPS * 1.35f))
        Act(13);
    if (JointPositions.Num() != 20)
        return;
    auto& Bind = Tissue->Bindings[Region];
    int J = AnchorIndices[Region];
    const FVector P = Body->GetComponentTransform().TransformPosition(JointPositions[J]
                                                                      + JointRotation[J].RotateVector(Bind.Offset));
    FVector2D Aim = ProjectPoint(P);
    if (Frame == FMath::RoundToInt(FPS * .22f))
    {
        Pointer(Aim, false, false, false);
        UpdateHand(0);
        FocusRegion = Region;
        FocusSurface(true);
    }
    const int Start = FMath::RoundToInt(FPS * .99f);
    const bool Pressed = Frame == Start;
    const bool HeldDown = Frame >= Start && T < (Tool == 2 ? 1.95f : Tool == 3 ? 2.16f : 1.26f);
    if (Frame > Start && Held.Valid())
    {
        const FVector2D D = Tool == 3 ? FVector2D(89, -61) : Tool == 4 ? FVector2D(-88, -8) : FVector2D::ZeroVector;
        const float F = FMath::Clamp((T - .99f) / (Tool == 4 ? .118f : .80f), 0.f, 1.f);
        Aim = OriginMouse + D * F;
    }
    Pointer(Aim, Pressed, HeldDown, false);
    if (Frame == FMath::RoundToInt(FPS * 2.53f))
    {
        FocusSurface(false);
        bSlow = false;
    }
}
