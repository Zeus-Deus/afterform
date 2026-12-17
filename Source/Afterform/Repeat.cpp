#include "LabPawn.h"
#include "Components/SkeletalMeshComponent.h"

void ALabPawn::ReplayContact()
{
    if (bHolding || Drag == -4)
    {
        ShowNote(TEXT("Let go before repeating"));
        return;
    }
    const FContactTake& Clip = LastTake[Athlete];
    if (!Clip.Ready())
    {
        ShowNote(Clip.bTooLong ? TEXT("Use a hold under 20 seconds") : TEXT("Try a contact first"));
        return;
    }
    // Reconstruct the triangle in this avatar's current pose. Do not raycast at the
    // cursor: the user may be on the button, behind the model, or editing a new size.
    SelectHand(Clip.Tool);
    RefreshProxy();
    Hovered = Clip.Anchor;
    Hovered.Normal = Contact[Athlete].SurfaceFrame(Hovered).GetAxisZ() * Clip.Facing;
    Contact[Athlete].Follow(Hovered);
    StartContact(true);
    ShowNote(FString::Printf(TEXT("Repeat   /   First %.1f mm"), Clip.OriginalPeak));
}

void ALabPawn::UpdateTrace(FVector& ScreenRight)
{
    auto& Clip = LastTake[Athlete];
    if (bReplaying)
    {
        if (!Clip.Samples.IsValidIndex(ReplayFrame))
        {
            bHolding = false;
            GripDepth = 0.f;
            return;
        }
        const auto& Input = Clip.Samples[ReplayFrame++];
        const FQuat Frame = Contact[Athlete].SurfaceFrame(Held);
        Held.Normal = Frame.GetAxisZ() * Clip.Facing;
        Gesture = Frame.RotateVector(Input.Drag);
        ScreenRight = Frame.RotateVector(Input.Right);
        CurrentDrag = Gesture.Size();
        GripDepth = Input.Depth;
        bHolding = Input.Holding;
        return;
    }
    // The deformation, rebound and force are intentionally NOT replayed. Each pass
    // samples the current shape, movement and material controls and solves afresh.
    const double Pulse = afterform::LocalContact::duration(HandMode);
    if (Clip.bTooLong || (!bHolding && ContactAge > Pulse))
        return;
    if (Clip.Samples.Num() >= 2400)
    {
        Clip.bTooLong = true;
        Clip.Samples.Reset();
        ShowNote(TEXT("Hold too long to repeat"));
        return;
    }
    const FQuat Frame = Contact[Athlete].SurfaceFrame(Held);
    Clip.Samples.Add(
        FContactInput{Frame.UnrotateVector(Gesture), Frame.UnrotateVector(ScreenRight), GripDepth, bHolding});
}

void ALabPawn::TrialRepeat()
{
    // Pressure and repeat pass through the same buttons as live input. Only the
    // firmness changes; the second press is never manually placed or steered.
    if (ViewFrame == 0)
    {
        Act(12);
        SelectHand(afterform::LocalContact::Press);
        SetAngle(0);
        Orbit = 34.f;
        SetKnob(6, .09f);
        SetKnob(1, .44f);
        Shape = Profiles[Athlete];
        Force = .76f;
    }
    if (JointPositions.Num() != 20)
        return;
    if (ViewFrame <= 28)
    {
        const int J = AnchorIndices[2];
        const FVector Point = JointPositions[J] + JointRotation[J].RotateVector(Tissue->Bindings[2].Offset);
        SweepPoint = ProjectPoint(Body->GetComponentTransform().TransformPosition(Point));
        Pointer(SweepPoint, ViewFrame == 28, ViewFrame == 28, false);
        if (ViewFrame == 6)
        {
            UpdateHand(0);
            FocusRegion = 2;
            FocusSurface(true);
        }
    }
    else if (ViewFrame <= 54)
        Pointer(SweepPoint, false, ViewFrame < 54, false);
    else if (ViewFrame >= 82 && ViewFrame <= 96)
    {
        const float F = (ViewFrame - 82.f) / 14.f;
        Pointer(FVector2D(PanelLeft() + 129.f + 144.f * (.09f + .82f * F), PanelTop() + 487.f), ViewFrame == 82,
                true, false);
    }
    else if (ViewFrame == 97)
        Pointer(Mouse, false, false, false);
    else if (ViewFrame == 115)
        Act(53);
}
