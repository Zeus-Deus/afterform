#include "LabPawn.h"
#include "Camera/CameraTypes.h"
#include "Components/SkeletalMeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "GameFramework/PlayerController.h"
#include "Engine/World.h"

void ALabPawn::ApplyFinish()
{
    // Appearance must match in A/B. Only the right copy receives the force
    // and wave inputs. Don't rebuild either material during a grab or replay.
    for (auto* Material : {ActiveCloth.Get(), ReferenceCloth.Get()})
        if (Material)
            Material->SetScalarParameterValue(TEXT("WetFinish"), IsWet() ? 1.f : 0.f);
}
void ALabPawn::ChooseKit(int32 I, bool Fit)
{
    if (!bReady)
        return;
    I = FMath::Clamp(I, 0, KitCount(Athlete) - 1);
    const int32 Slot = KitSlot(Athlete, I);
    Kits[Athlete] = I;
    ClothingSeen |= 1u << Slot;
    if (Fit)
    {
        bDirty = true;
        constexpr float Compression[] = {.24f, .32f, .54f, .16f, .16f};
        Profiles[Athlete].Knob[8] = Compression[I];
        Style = -1;
    }
    ReleaseContact(true);
    UMaterialInterface* Base = Outfits[Slot];
    ActiveCloth = UMaterialInstanceDynamic::Create(Base, this);
    ReferenceCloth = UMaterialInstanceDynamic::Create(Base, this);
    ApplyFinish();
    Body->SetMaterial(0, ActiveCloth);
    Control->SetMaterial(0, ReferenceCloth);
    for (USkeletalMeshComponent* M : {Body.Get(), Control.Get()})
    {
        M->ShowAllMaterialSections(0);
        if (I >= 2)
            M->ShowMaterialSection(5, 5, false, 0);
        M->SetMorphTarget(TEXT("SockFit"), I < 2 ? 1.f : 0.f);
        M->SetMorphTarget(TEXT("Summer"), I != 0 ? 1.f : 0.f);
        M->PrestreamTextures(90, true);
    }
    UpdateCap();
    UE_LOG(LogTemp, Display, TEXT("AF KIT athlete=%d kit=%d shoes=%d"), Athlete, I,
           int(Body->IsMaterialSectionShown(5, 0)));
}
void ALabPawn::ReleaseContact(bool Clear)
{
    bHolding = false;
    GripDepth = 0;
    if (!Clear)
        return;
    LastReturnMs = INDEX_NONE;
    Rebound = {};
    bReplaying = false;
    ReplayFrame = 0;
    if (ActiveCloth)
    {
        ActiveCloth->SetVectorParameterValue(TEXT("ContactOffset"), FLinearColor(0, 0, 0, 0));
        ActiveCloth->SetScalarParameterValue(TEXT("ContactWave"), 0.f);
        ActiveCloth->SetScalarParameterValue(TEXT("FoldAmount"), 0.f);
    }
    SurfaceState.reset();
    Held = Hovered = FSurfaceHit{};
    ContactAge = 1000;
    LoadVector = Pressure = VelocityLocal = Gesture = FVector::ZeroVector;
    CurrentIndent = 0;
    CurrentDrag = 0;
}
void ALabPawn::AdjustGrip(float Steps)
{
    if (!bReplaying && bHolding && Held.Valid() && HandMode == afterform::LocalContact::Grab)
        GripDepth = FMath::Clamp(GripDepth + Steps * 1.15f, -6.9f, 6.9f);
}
void ALabPawn::SelectHand(int32 Tool)
{
    ReleaseContact(true);
    if (Tool != HandMode && !bCapture && !bTest && !bDemo)
        bDirty = true;
    HandMode = FMath::Clamp(Tool, 0, 5);
    if (HandMode != 0)
        Tissue->bSimulate = true;
    if (bMeasureNormal != (HandMode != 0))
        for (float& X : Signals)
            X = 0;
    bMeasureNormal = HandMode != 0;
    HandHistory = .5f;
}
FVector2D ALabPawn::ProjectPoint(const FVector& Point)
{
    FMinimalViewInfo V;
    CalcCamera(0, V);
    FVector C = V.Rotation.UnrotateVector(Point - V.Location);
    if (C.X <= 0)
        return {-9999, -9999};
    double F = (ScreenWidth * .5) / FMath::Tan(FMath::DegreesToRadians(V.FOV * .5));
    return FVector2D(ScreenWidth * .5 + C.Y * F / C.X, ScreenHeight * .5 - C.Z * F / C.X) / ControlScale;
}
void ALabPawn::RefreshProxy()
{
    Contact[Athlete].Update(Library[Athlete], JointPositions, JointRotation, Body);
}
FString ALabPawn::RegionTitle() const
{
    const auto& H = Held.Valid() ? Held : Hovered;
    const TCHAR* Labels[] = {TEXT("Left chest"),  TEXT("Right chest"), TEXT("Abdomen"),
                             TEXT("Left hip"),    TEXT("Right hip"),   TEXT("Left thigh"),
                             TEXT("Right thigh"), TEXT("Left arm"),    TEXT("Right arm")};
    if (!H.Valid())
        return bCompare ? TEXT("Point at B") : TEXT("Point at the athlete");
    return H.Region < 0 ? TEXT("Surface") : FString(Labels[H.Region]);
}
void ALabPawn::UpdateHand(float Dt)
{
    const float X = Mouse.X, Y = Mouse.Y, W = ScreenWidth / ControlScale;
    const bool Blocked = bPanel && (X < 368 || (X > W - 300 && Y < PanelTop() + 801) || Y > PanelTop() + 805);
    bShowHand = HasHand() && (bHolding || (!Blocked && X > 0 && Y > 0)) && !bLastRight;
    Hovered = FSurfaceHit{};
    bPalmOver = false;
    if (!bShowHand && !Held.Valid())
        return;
    RefreshProxy();
    auto& Surface = Contact[Athlete];
    if (Held.Valid())
        Surface.Follow(Held);
    if (!bShowHand)
        return;
    FMinimalViewInfo V;
    CalcCamera(0, V);
    const double F = (ScreenWidth * .5) / FMath::Tan(FMath::DegreesToRadians(V.FOV * .5));
    const auto Ray =
        V.Rotation
            .RotateVector(FVector(F, X * ControlScale - .5 * ScreenWidth, .5 * ScreenHeight - Y * ControlScale))
            .GetSafeNormal();
    Hovered = Surface.Pick(V.Location, Ray);
    bPalmOver = Hovered.Valid();
    if (!bReplaying && bHolding && Held.Valid())
    {
        const auto D = Mouse - OriginMouse;
        const double WorldScale = (V.Location - Held.Point).Size() * ControlScale / F;
        Gesture = (DragAtCameraMove + V.Rotation.RotateVector(FVector(0, D.X, -D.Y) * WorldScale))
                      .GetClampedToMaxSize(14.);
        CurrentDrag = Gesture.Size();
    }
}
void ALabPawn::StartContact(bool FromTake)
{
    if (!HasHand() || !Hovered.Valid())
        return;
    if (bPaused)
        bPaused = false;
    SurfaceState.reset();
    if (!bMeasureNormal)
    {
        bMeasureNormal = true;
        for (float& X : Signals)
            X = 0;
    }
    Held = Hovered;
    bHolding = true;
    GripDepth = 0;
    if ((HandMode == afterform::LocalContact::Slap || HandMode == afterform::LocalContact::Punch) && Force > .04f)
    {
        // Brief reflex, independent of the body dynamics and shared by both comparison poses.
        FlinchAt = Clock;
        Flinch = (.65f + .35f * Force) * FMath::Min(1.f, Force * 4.f);
        if (Held.Region == 5 || Held.Region == 6)
            Flinch *= .54f;
    }
    bGrabCamera = false;
    const double AtX = FromTake ? ProjectPoint(Held.Point).X : Mouse.X;
    bCalloutRight = AtX > (ScreenWidth / ControlScale * .5 + (bCompare ? 37. : 73.));
    OriginMouse = Mouse;
    DragAtCameraMove = FVector::ZeroVector;
    Gesture = FVector::ZeroVector;
    ContactAge = 0;
    CurrentDrag = 0;
    Pressure = VelocityLocal = FVector::ZeroVector;
    LastPeak = 0;
    Rebound = {};
    LastReturnMs = INDEX_NONE;
    LastRegion = Held.Region;
    ContactCount++;
    bReplaying = FromTake;
    ReplayFrame = 0;
    if (!FromTake)
    {
        MessageTTL = 0.f;
        auto& Clip = LastTake[Athlete];
        Clip.Anchor = Held;
        Clip.Tool = HandMode;
        Clip.Id = ContactCount;
        Clip.OriginalPeak = 0;
        Clip.OriginalReturnMs = INDEX_NONE;
        Clip.bTooLong = false;
        Clip.Facing = Held.Normal.Dot(Contact[Athlete].SurfaceFrame(Held).GetAxisZ()) < 0. ? -1.f : 1.f;
        Clip.Samples.Reset();
    }
    ContactTypes |= 1u << (HandMode - 1);
    if (Held.Region >= 0)
    {
        ContactRegions |= 1u << Held.Region;
        if (FocusRegion != Held.Region)
        {
            FocusRegion = Held.Region;
            for (auto& R : Signals)
                R = 0;
        }
    }
    UE_LOG(LogTemp, Display, TEXT("AF CONTACT mode=%d region=%d tri=%d mobility=%.3f point=%s"), HandMode,
           Held.Region, Held.Tri, Held.Mobility, *Held.Point.ToString());
}
void ALabPawn::TickContact(float Dt)
{
    if (!Held.Valid())
        return;
    if (!HasHand())
    {
        ReleaseContact(true);
        return;
    }
    ContactAge += Dt;
    const double Mobility = Held.Region < 0 ? .29 : (.57 + .43 * FMath::Clamp(Held.Mobility, 0.f, 1.f));
    FVector R = FRotationMatrix(FRotator(0, Orbit + 180, 0)).GetUnitAxis(EAxis::Y);
    UpdateTrace(R);
    auto Convert = [](FVector V) { return afterform::Vec{V.X, V.Y, V.Z}; };
    auto UE = [](afterform::Vec V) { return FVector(V.x, V.y, V.z); };
    SurfaceState.step(Dt, HandMode, ContactAge, bHolding, Convert(Held.Normal), Convert(R), Convert(Gesture), Force,
                      Mobility, Shape.Knob[6], Shape.Knob[7], Shape.Knob[8], GripDepth);
    LoadVector = UE(SurfaceState.drive);
    Pressure = UE(SurfaceState.displacement);
    VelocityLocal = UE(SurfaceState.velocity);
    const double Interval = afterform::LocalContact::duration(HandMode);
    if (Interval > 0. && ContactAge > Interval)
        bHolding = false;
    CurrentIndent = Pressure.Size();
    MaxIndent = FMath::Max(MaxIndent, CurrentIndent);
    if (LastPeak <= .001f && CurrentIndent * 10 > .001f)
        ++PeakReadouts;
    LastPeak = FMath::Max(LastPeak, CurrentIndent * 10.f);
    if (!bReplaying)
        LastTake[Athlete].OriginalPeak = LastPeak;
    PeakByTool[HandMode - 1] = FMath::Max(PeakByTool[HandMode - 1], LastPeak);
    if (!bHolding)
        MaxReleased = FMath::Max(MaxReleased, CurrentIndent);
    if (!bHolding && ContactAge > .17 && Pressure.Size() < .003 && VelocityLocal.Size() < .10)
    {
        // This tick is the first no-contact row in the exported trace. Only
        // close a natural return; cuts, new tools and packet ends never count.
        const int32 Delay = Rebound.Milliseconds();
        auto& Clip = LastTake[Athlete];
        if (bReplaying)
        {
            RepeatOfMs = Clip.OriginalReturnMs;
            if (Delay >= 0 && RepeatOfMs >= 0)
                ShowNote(FString::Printf(TEXT("Peak and time to settle below 1 mm     First  %.1f mm  /  %d ms     "
                                              "Now  %.1f mm  /  %d ms"),
                                         Clip.OriginalPeak, RepeatOfMs, LastPeak, Delay));
            else
                ShowNote(FString::Printf(TEXT("First %.1f  /  Now %.1f mm"), Clip.OriginalPeak, LastPeak));
            MessageTTL = 4.f;
        }
        else
            Clip.OriginalReturnMs = Delay;
        ReleaseContact(true);
        LastReturnMs = Delay;
        if (bCapture && !bProbe && Delay >= 0)
            CapturedReturns.Add(Delay);
    }
    else
        Rebound.Sample(bHolding, CurrentIndent);
}
void ALabPawn::BalancePose(FStudioFrame& Pose, double Dt)
{
    // Small postural give is shared by the two copies in Compare. Keep the planted
    // lower limbs and capsule fixed. No impulses are applied to the camera or root.
    if (!Tissue->bSimulate)
    {
        Balance = BalanceRate = FVector::ZeroVector;
        return;
    }
    const FQuat Turn = FRotator(0., Heading - 90., 0.).Quaternion();
    const double Strength = Held.Valid() ? (Held.Region < 0                        ? .09
                                            : Held.Region == 5 || Held.Region == 6 ? .26
                                            : Held.Region >= 7                     ? .46
                                                                                   : 1.)
                                         : 0.;
    FVector Demand = Turn.UnrotateVector(LoadVector) * (.00164 * Strength);
    Demand.Z = 0;
    Demand = Demand.GetClampedToMaxSize(4.5);
    const double Omega = 15.4;
    BalanceRate += ((Demand - Balance) * (Omega * Omega) - BalanceRate * (1.15 * Omega)) * Dt;
    Balance = (Balance + BalanceRate * Dt).GetClampedToMaxSize(5.2);
    PeakBalance = FMath::Max(PeakBalance, float(Balance.Size()));
    if (Balance.SizeSquared() > .00001)
    {
        const FVector Axis = FVector::CrossProduct(FVector::UpVector, Balance).GetSafeNormal();
        const double Angle = Balance.Size() / 45.;
        for (int J : {2, 3, 4, 5, 6, 7, 8, 9, 13, 14, 15, 16})
        {
            const double Mix = J == 2 ? .48 : J == 5 ? .34 : J == 4 ? .7 : J == 3 ? 1. : .76;
            Pose.Rotation[J] = (FQuat(Axis, Angle * Mix) * Pose.Rotation[J]).GetNormalized();
        }
    }
    // Local traction through a relaxed arm. Both the approach and release use the
    // integrated surface displacement so there is no discontinuity at mouse-up.
    if (Held.Valid() && Held.Region >= 7)
    {
        const int J = Held.Region == 7 ? 7 : 14;
        FVector Bone = Library[Athlete].Joints[J + 1].Rest - Library[Athlete].Joints[J].Rest;
        Bone = Pose.Rotation[J].RotateVector(Bone);
        FQuat Give = FQuat::FindBetweenNormals(Bone.GetSafeNormal(),
                                               (Bone + Turn.UnrotateVector(Pressure) * .53).GetSafeNormal());
        for (int K = J; K < J + 3; ++K)
            Pose.Rotation[K] = (Give * Pose.Rotation[K]).GetNormalized();
    }
}
void ALabPawn::ApplySurface()
{
    if (!Held.Valid() || !ActiveCloth)
        return;
    // Follow the picked triangle after skinning, including when a running gait changes its phase.
    RefreshProxy();
    Contact[Athlete].Follow(Held);
    const FVector P = Held.Point;
    const float Rad = Held.Region < 0 ? 8.f : Held.Region >= 7 ? 9.8f : Held.Region >= 5 ? 12.3f : 14.5f;
    ActiveCloth->SetVectorParameterValue(TEXT("ContactPoint"), FLinearColor(P.X, P.Y, P.Z, 0));
    ActiveCloth->SetVectorParameterValue(TEXT("ContactNormal"),
                                         FLinearColor(Held.Normal.X, Held.Normal.Y, Held.Normal.Z, 0));
    const float Wave = FMath::Clamp(float(-VelocityLocal.Dot(Held.Normal) * .0032), -.37f, .37f);
    ActiveCloth->SetScalarParameterValue(TEXT("ContactWave"), Wave);
    ActiveCloth->SetScalarParameterValue(TEXT("ContactRadius"), Rad + .42 * Pressure.Size());
    // Shading, not a second solver: slack sport knit picks up short ridges
    // around a tug. Close-fitting racing fabric shows a smaller response.
    const float Knit = Kits[Athlete] < 2 ? 1.f : .53f;
    ActiveCloth->SetScalarParameterValue(TEXT("FoldAmount"), bClothDetail ? Knit : 0.f);
    ActiveCloth->SetVectorParameterValue(TEXT("ContactOffset"),
                                         FLinearColor(Pressure.X, Pressure.Y, Pressure.Z, 0));
    ContactScreen = ProjectPoint(P + Pressure);
}
void ALabPawn::DrawTrial(float T)
{
    if (bKitsDemo)
    {
        int Slot = FMath::Min(7, int(T / 1.5f));
        if (Athlete != Slot / 4)
            ChangeAvatar(Slot / 4);
        if (Kits[Athlete] != Slot % 4)
            ChooseKit(Slot % 4);
        Orbit = 11 + FMath::Sin(T * .74f) * 22;
        Preview = 1;
        return;
    }
    if (bShapesTest)
    {
        int K = int(T / .7f);
        int Idx = (K / 10) % 2;
        if (Athlete != Idx)
            ChangeAvatar(Idx);
        SetKnob(K % 10, (K / 20) % 2 ? 0.f : 1.f);
        if (K % 3 == 0)
            Preview = (K / 3) % 3;
        if (K % 4 != Kits[Athlete])
            ChooseKit(K % 4, false);
        Orbit = T * 51;
        return;
    }
    // Demonstration using exactly the live hit-test, contact and material path.
    if (ViewFrame == 0)
    {
        ProfilePreset(2);
        SetKnob(1, .67f);
        SetKnob(0, .61f);
        SetKnob(6, .36f);
        Shape = Profiles[Athlete];
        Force = .83f;
    }
    auto on = [&](float t) { return ViewFrame == FMath::RoundToInt(FPS * t); };
    if (on(6.1f))
    {
        ChangeAvatar(1);
        ProfilePreset(1);
        ChooseKit(1);
        Shape = Profiles[Athlete];
    }
    int Mode = T < 2 ? 1 : T < 4 ? 2 : T < 6 ? 3 : T < 7.7 ? 1 : T < 9.5 ? 2 : 3;
    if (T >= .93 && T < 2.)
        Mode = 4;
    if (T >= 6.9 && T < 7.7)
        Mode = 5;
    if (HandMode != Mode)
        SelectHand(Mode);
    const bool Second = T >= 6.1;
    const bool Thigh = T >= 7.7 && T < 9.5;
    const bool Arm = T >= 9.5;
    Zoom = TargetZoom = Second ? 1.01 : .986;
    Pan = 0;
    Orbit = Arm ? -39 : Thigh ? 12 : Second ? -15 : 23;
    if (T > 10.31f)
        Preview = 1;
    if (JointPositions.Num() != 20)
        return;
    const int K = Arm ? 7 : Thigh ? 5 : Second ? 0 : 2;
    int J = AnchorIndices[K];
    FVector P = Body->GetComponentTransform().TransformPosition(
        JointPositions[J] + JointRotation[J].RotateVector(Tissue->Bindings[K].Offset));
    FVector2D Aim = ProjectPoint(P);
    if (bHolding && Mode == 3)
    {
        float U = FMath::Clamp((T - (Second ? 9.8f : 4.24f)) / .85f, 0.f, 1.f);
        Aim = OriginMouse + FVector2D(Second ? 68 : -68, -50) * U;
    }
    bool Press = on(.35) || on(1.24) || on(2.26) || on(4.24) || on(6.52) || on(7.23) || on(8.06) || on(9.8);
    bool Down =
        (T >= 2.26 && T < 3.36) || (T >= 4.24 && T < 5.34) || (T >= 8.06 && T < 9.02) || (T >= 9.8 && T < 10.78);
    if (Mode == 3 && bHolding)
        Down = Second ? T < 10.78 : T < 5.34;
    if (Mode == 4 && bHolding)
    {
        Aim = OriginMouse + FVector2D(59., -9.) * FMath::Clamp(ContactAge / .069, 0., 1.);
        Down = true;
    }
    Pointer(Aim, Press, Down || Press, false);
}
