#include "LabPawn.h"
#include "ShoreLab.h"
#include "GameFramework/PlayerController.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "UnrealClient.h"

void ALabPawn::Pointer(FVector2D Pt, bool Pressed, bool Down, bool Right)
{
    Mouse = Pt;
    const auto Delta = Pt - LastMouse;
    if (Drag == -4 && Down && bHolding && !bReplaying && (Right || bLastRight || bPanHeld))
    {
        // Camera motion is not a swipe. Rebase in world space so the previously
        // applied drag and the signed grip survive orbit/pan and button release.
        bGrabCamera = true;
        DragAtCameraMove = Gesture;
        OriginMouse = Pt;
    }
    if (Pressed)
    {
        Drag = -2;
        for (const auto& H : Hits)
        {
            if (Pt.X >= H.X && Pt.X <= H.X + H.W && Pt.Y >= H.Y && Pt.Y <= H.Y + H.H)
            {
                if ((H.Id >= 0 && H.Id < 10) || H.Id == 50 || (H.Id >= 60 && H.Id < 60 + FRoomLightEdit::Count))
                    Drag = H.Id;
                else
                {
                    Drag = -3;
                    Act(H.Id);
                }
                break;
            }
        }
        if (Drag == -2 && bPanel
            && (Pt.X < PanelLeft() + 337 || (Pt.X > ScreenWidth / ControlScale - 300 && Pt.Y < PanelTop() + 801)
                || Pt.Y > PanelTop() + 805))
            Drag = -3;
        if (Drag == -2 && HasHand())
        {
            UpdateHand(0);
            if (Hovered.Valid())
            {
                StartContact();
                Drag = -4;
            }
        }
    }
    if (Drag >= 60 && Drag < 60 + FRoomLightEdit::Count && (Down || Pressed))
        SetLightDial(Drag - 60, float((Pt.X - PanelLeft() - 129) / 144.));
    if (Drag == 50 && (Down || Pressed))
        Force = FMath::Clamp(float((Pt.X - ScreenWidth / ControlScale + 198) / 151.), 0.f, 1.f);
    if (Drag >= 0 && Drag < 10 && (Down || Pressed))
        SetKnob(Drag, float((Pt.X - PanelLeft() - 129) / 144.));
    if (!Pressed && ((Down && Drag == -2) || (Right && bLastRight)) && LastMouse.X >= 0)
    {
        Orbit = FRotator::NormalizeAxis(Orbit - float(Delta.X) * .33f);
        Pitch = FMath::Clamp(Pitch + float(Delta.Y) * .23f, -9.f, 51.f);
        bFollow = false;
    }
    if (!Down && !Pressed)
    {
        if (Drag == -4)
            ReleaseContact(false);
        if (Drag >= 0 && bDirty && !bCapture && !bTest && !bDemo)
            ProfileIO(true);
        Drag = -1;
    }
    LastMouse = Pt;
    bLastDown = Down;
    bLastRight = Right;
}
void ALabPawn::Input(APlayerController* PC)
{
    auto Tap = [PC](FKey K) { return PC->WasInputKeyJustPressed(K); };
    auto On = [PC](FKey K) { return PC->IsInputKeyDown(K); };
    if (Tap(EKeys::F7)) { OpenShoal(0); return; }
    if (!Shore && Tap(EKeys::F1)) { OpenCowl(); return; }
    if(Tap(EKeys::F10)){if(Shore)CloseShore();else OpenShore(FShoreLab::Fitting);return;}
    if(Shore){
        if(Tap(EKeys::Escape)){CloseShore();return;}
        Shore->Input(PC);
        if(Shore->bBackRequested)CloseShore();
        return;
    }
    // Momentary inspection, not a tool change. Never drop or rebase a grip here.
    bClearSight = On(EKeys::LeftControl) || On(EKeys::RightControl);
    if (Tap(EKeys::G))
        Act(38);
    if (Tap(EKeys::J))
        Act(36);
    if (Tap(EKeys::K))
        Act(37);
    if (Tap(EKeys::O))
        Act(35);
    if (Tap(EKeys::L))
        ChooseKit((Kits[Athlete] + 1) % KitCount(Athlete));
    if (Tap(EKeys::E))
        Act(45);
    if (Tap(EKeys::Four))
        Act(46);
    if (Tap(EKeys::Five))
        Act(47);
    if (Tap(EKeys::Six))
        Act(48);
    if (Tap(EKeys::F2))
        Act(54);
    if (Tap(EKeys::F3))
        Act(58);
    if (Tap(EKeys::F4))
        Act(59);
    if (Tap(EKeys::F5))
        Act(68);
    if (Tap(EKeys::F6))
        Act(69);
    if (Tap(EKeys::F8))
        Act(57);
    if (Tap(EKeys::F9))
        Act(56);
    if (Tap(EKeys::Enter))
        Act(53);
    if (Tap(EKeys::Seven))
        Act(52);
    if (Tap(EKeys::Eight))
        Act(67);
    if (Tap(EKeys::Nine))
        Act(72);
    if (Tap(EKeys::Zero))
        Act(73);
    if (Tap(EKeys::X))
        Act(49);
    if (Tap(EKeys::U))
        Act(43);
    if (Tap(EKeys::I))
        Act(44);
    if (Tap(EKeys::M))
        Act(39 + (Stage + 1) % 4);
    if (Tap(EKeys::Y))
        Act(51);
    if (Tap(EKeys::V))
        Act(26);
    if (Tap(EKeys::N))
        Act(27);
    if (Tap(EKeys::Tab))
        Act(10 + 1 - Athlete);
    if (Tap(EKeys::H))
        Act(19);
    if (Tap(EKeys::R))
        Act(18);
    if (Tap(EKeys::C))
        Act(20);
    if (Tap(EKeys::F))
        Act(22);
    if (Tap(EKeys::P))
        Act(21);
    if (Tap(EKeys::B))
        Act(16);
    if (Tap(EKeys::T))
        Act(17);
    if (Tap(EKeys::Escape))
        Act(25);
    if (Tap(EKeys::One))
        Act(12);
    if (Tap(EKeys::Two))
        Act(13);
    if (Tap(EKeys::Three))
        Act(14);
    if (Tap(EKeys::SpaceBar))
        Act(15);
    const bool WheelUp = Tap(EKeys::MouseScrollUp), WheelDown = Tap(EKeys::MouseScrollDown);
    const int32 KeySteps = int32(Tap(EKeys::Equals)) - int32(Tap(EKeys::Hyphen));
    if (HandMode == afterform::LocalContact::Grab && bHolding && Held.Valid())
    {
        // Preserve multiple wheel notches received in the same frame and allow keyboard fallback.
        const float Axis = PC->GetInputAnalogKeyState(EKeys::MouseWheelAxis);
        const float Steps = FMath::IsNearlyZero(Axis) ? float(WheelUp) - float(WheelDown) : Axis;
        AdjustGrip(Steps + KeySteps);
    }
    else if (WheelUp || WheelDown || KeySteps != 0)
        TargetZoom *= FMath::Pow(.89f, float(WheelUp) - float(WheelDown) + KeySteps);
    TargetZoom = FMath::Clamp(TargetZoom, .296f, 1.52f);
    Pan = FMath::Clamp(
        Pan + (float(On(EKeys::PageUp)) - float(On(EKeys::PageDown))) * 75.f * GetWorld()->GetDeltaSeconds(),
        -114.f, 65.f);
    float X = 0, Y = 0;
    bool Left = On(EKeys::LeftMouseButton), Right = On(EKeys::RightMouseButton);
    if (PC->GetMousePosition(X, Y))
    {
        const bool PanNow = On(EKeys::MiddleMouseButton);
        if (PanNow && bPanHeld && LastMouse.X >= 0)
        {
            Pan = FMath::Clamp(
                Pan + float(Y / ControlScale - LastMouse.Y) * CameraSpan / (ScreenHeight / ControlScale), -114.f,
                65.f);
        }
        bPanHeld = PanNow;
        Pointer({X / ControlScale, Y / ControlScale}, Tap(EKeys::LeftMouseButton) || (Left && !bLastDown), Left,
                Right);
    }
    else
    {
        if (!Left)
        {
            if (Drag == -4)
                ReleaseContact(false);
            Drag = -1;
        }
        bLastRight = false;
        bLastDown = false;
        LastMouse = {-1, -1};
    }
    float FW = float(On(EKeys::W) || On(EKeys::Z) || On(EKeys::Up)) - float(On(EKeys::S) || On(EKeys::Down));
    float LR = float(On(EKeys::D) || On(EKeys::Right)) - float(On(EKeys::A) || On(EKeys::Q) || On(EKeys::Left));
    Wanted = FRotator(0, Orbit + 180, 0).RotateVector(FVector(FW, LR, 0)).GetSafeNormal();
    bSprint = On(EKeys::LeftShift) || On(EKeys::RightShift);
    if (bFollow)
        Orbit = FMath::FixedTurn(Orbit, Heading + 180, GetWorld()->GetDeltaSeconds() * 90.f);
}
void ALabPawn::RecordStep()
{
    if (!DrapeShot.IsEmpty())
    {
        FilmDrape();
        return;
    }
    if (ViewFrame < 0 || Shore)
        return;
    const float T = ViewFrame / float(FPS);
    if (bRelightDemo)
    {
        TrialRelight();
        return;
    }
    if (bRetestDemo)
    {
        TrialRepeat();
        return;
    }
    if (bDepth)
    {
        TrialDepth();
        return;
    }
    if (bInspect)
    {
        TrialObservation();
        return;
    }
    if (bProbe)
    {
        TrialSweep();
        return;
    }
    if (bPair)
    {
        TrialPair(T);
        return;
    }
    if (bLightDemo)
    {
        int32 Index = FMath::Min(7, int(T / 1.5));
        const int32 Room = Index % 4;
        if (Athlete != Index / 4)
            ChangeAvatar(Index / 4);
        if (Stage != Room)
            ChangeStage(Room);
        if (Kits[Athlete] != Room)
            ChooseKit(Room);
        Orbit = 17 + 15 * FMath::Sin(T * 2.7);
        TargetZoom = Zoom = 1.02;
        Pan = 0;
        Preview = 0;
        return;
    }
    if (bTouchDemo || bKitsDemo || bShapesTest)
    {
        DrawTrial(T);
        return;
    }
    if (bStudy)
    {
        if (ViewFrame == 0)
        {
            if (!bCompare)
                Act(26);
            ProfilePreset(2);
            SetKnob(0, .84f);
            SetKnob(1, .42f);
            SetKnob(6, .27f);
            SetKnob(7, .27f);
            Shape = Profiles[Athlete];
            FocusRegion = 0;
            Act(14);
        }
        Orbit = 55;
        TargetZoom = Zoom = .995;
        Pan = -2;
        if (ViewFrame == FPS * 2)
            Act(15);
        if (ViewFrame == FPS * 4)
        {
            Act(11);
            ProfilePreset(2);
            Act(14);
            FocusRegion = 2;
        }
        if (ViewFrame == FPS * 6)
            Act(15);
        return;
    }
    if (!bDemo && !bTest)
        return;
    auto Smooth = [](float X)
    {
        X = FMath::Clamp(X, 0.f, 1.f);
        return X * X * (3 - 2 * X);
    };
    auto Cue = [&](float Time) { return ViewFrame == FMath::RoundToInt(FPS * Time); };
    auto Slide = [&](int K, float Time, float Dur, float From, float To)
    {
        if (T >= Time && T < Time + Dur + .04f)
        {
            const float X = FMath::Lerp(From, To, Smooth((T - Time) / Dur));
            const FVector2D Pt(PanelLeft() + 129 + X * 144,
                               PanelTop() + (K < 6 ? 214.f + K * 37.f : 487.f + (K - 6) * 37.f));
            Pointer(Pt, !bLastDown, T < Time + Dur, false);
        }
    };
    if (bTest)
    {
        if (ViewFrame == 0)
        {
            SetKnob(0, .8f);
            SetKnob(1, .52f);
            SetKnob(2, .76f);
            SetKnob(3, .68f);
            SetKnob(4, .59f);
            SetKnob(5, .54f);
            SetKnob(6, .22f);
            SetKnob(7, .35f);
            SetKnob(8, .17f);
            SetKnob(9, .93f);
            Act(13);
        }
        if (Cue(1))
            Act(14);
        if (Cue(2))
            Act(15);
        if (Cue(3.8))
            Act(11);
        if (Cue(4.5))
            Act(16);
        if (Cue(5.0))
            Act(16);
        if (Cue(5.15))
            Act(12);
        Wanted = (T > 5.3f && T < 7.2f) ? FVector(1, 0, 0) : FVector::ZeroVector;
        bSprint = T > 6;
        if (Cue(7.5))
            Act(10);
        if (Cue(7.9))
            Act(15);
        Orbit = 20 + 44 * T;
        return;
    }
    if (Cue(.6))
        Act(13);
    Slide(0, 1.12f, 1.22f, .38f, .79f);
    Slide(3, 2.52f, .82f, .38f, .76f);
    Slide(4, 3.54f, .8f, .35f, .7f);
    if (Cue(4.58))
        Act(14);
    if (Cue(6.4))
        Act(15);
    if (Cue(8.14))
        Act(12);
    if (Cue(8.65))
    {
        Act(11);
        Act(32);
    }
    Slide(1, 8.75f, .91f, .17f, .68f);
    Slide(2, 9.82f, .9f, .27f, .67f);
    Slide(6, 10.87f, .88f, .69f, .31f);
    if (Cue(11.9))
        Act(13);
    if (Cue(12.95))
        Act(14);
    if (Cue(14.75))
    {
        Act(12);
        bPanel = false;
    }
    Wanted = T >= 14.8 && T < 18.45 ? FVector(1, 0, 0) : FVector::ZeroVector;
    bSprint = T > 16;
    if (Cue(18.5))
        Act(15);
    Orbit = 18 + 63 * Smooth((T - 1) / 3.3f) + 80 * Smooth((T - 4.9f) / 2.2f) - 141 * Smooth((T - 7.3f) / 1.3f)
            + 63 * Smooth((T - 9.15f) / 3.7f) + 67 * Smooth((T - 14.2f) / 2.8f) - 110 * Smooth((T - 17.5f) / 2.5f);
    TargetZoom = 1.02f + .105f * Smooth((T - 5.7f) / .8f) - .105f * Smooth((T - 7.9f) / .66f)
                 + .15f * Smooth((T - 16) / 2.f);
    if (bNoPanel)
        bPanel = false;
}
