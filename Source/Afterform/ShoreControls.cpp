#include "ShoreLab.h"
#include "Camera/CameraTypes.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"

FString FShoreLab::Status() const
{
    const TCHAR* Scenes[] = {TEXT("Pool exit"), TEXT("Fasteners"), TEXT("Hair turn"), TEXT("Hand pressure"),
                             TEXT("Stride")};
    const TCHAR* Seams[] = {TEXT("zip"), TEXT("tie"), TEXT("rip")};
    return FString::Printf(TEXT("%s / %s / %s / %d closed / wet %d%% / %s / %s / %.2fs / tier %d / %s / mask %u / "
                                "feedback %d / lens %d / tip %.1f / %s / transmission %d"),
                           Scenes[Mode], Lab.Athlete ? TEXT("Theo") : TEXT("Mira"), Seams[Fastening],
                           Garment ? Garment->ClosedStitches() : 0, FMath::RoundToInt(Damp * 100),
                           bBaseline ? TEXT("animation") : TEXT("live"),
                           Lab.bPaused ? TEXT("paused") : TEXT("playing"), Seconds, int(Tier()),
                           bTechnical ? TEXT("shell") : TEXT("cotton"), Mask, int(bFeedback), Lens, HairLag,
                           bArtist ? TEXT("cape") : TEXT("vest"), int(bTransmit));
}
bool FShoreLab::Action(int32 Code)
{
    if (!bReady)
        return false;
    auto& L = Lab;
    switch (Code)
    {
    case Back:
        bBackRequested = true;
        return true; // Owner releases the study when Input returns.
    case Pause:
        L.Act(21);
        break;
    case StepFrame:
        L.Act(68);
        break;
    case Slow:
        L.Act(17);
        break;
    case Hud:
        L.Act(19);
        break;
    case Replay:
        Restart();
        break;
    case PatternStudy:
        if (Lab.Athlete != 0 || Mode != Fitting)
            return false;
        if (!FitPattern(!bArtist))
        {
            L.ShowNote(TEXT("Check pattern and rig"));
            return false;
        }
        Restart();
        break;
    case Pool:
    case Vest:
    case Hair:
    case Press:
    case Stride:
        if (!SwitchStudy(Code - Pool, L.Athlete))
            return false;
        Lens = 0;
        Restart();
        break;
    case Slider:
    case Knot:
    case Rip:
        Fastening = Code - Slider;
        Zipper = Grip = Extension = PressureDepth = 0;
        ActionTime = -1;
        Driver = 0;
        bDrag = false;
        bReset = true;
        ActionStart = 0;
        TailSide = -1;
        Garment->ResetSeam(EAfterformClosure(Fastening));
        L.bPaused = false;
        break;
    case Mend:
        Action(Slider + Fastening);
        break;
    case Pull:
        if (!Enabled(af::Touch) || !Enabled(af::Fabric))
        {
            L.ShowNote(TEXT("Enable live cloth first"));
            return false;
        }
        Action(Slider + Fastening);
        ActionTime = 0;
        L.bPaused = false;
        break;
    case Cloth:
        Mask ^= af::Fabric;
        Garment->ReleaseVertex();
        bDrag = false;
        Driver = 0;
        PressureDepth = Extension = Grip = 0;
        ActionTime = -1;
        bReset = true;
        break;
    case Guides:
        if (!bLong)
        {
            L.ShowNote(TEXT("Mira has the long guides"));
            return false;
        }
        Mask ^= af::Guides;
        Tail->ResetGuides();
        break;
    case Water:
        Mask ^= af::Water;
        bReset = true;
        break;
    case Feedback:
        bFeedback = !bFeedback;
        for (auto& V : Loads)
            V = FVector::ZeroVector;
        break;
    case Tissue:
        Mask ^= af::Tissue;
        break;
    case Shell:
        bTechnical = !bTechnical;
        break;
    case Optics:
        bTransmit = !bTransmit;
        L.ShowNote(bTransmit ? TEXT("Fibre transmission") : TEXT("Opaque outer layer"));
        break;
    case Quality:
        Level = Level % 3 + 1;
        bReset = true;
        break;
    case Reference:
        bBaseline = !bBaseline;
        Restart();
        break;
    case Camera:
        Lens = (Lens + 1) % (Mode == Exit ? 7 : 6);
        Angle = Elevation = 0;
        CameraZoom = 1;
        L.CutView();
        break;
    case Wind:
        bWind = !bWind;
        break;
    case Motion:
        if (Mode == Exit)
            return false;
        L.Preview = (L.Preview + 1) % 3;
        L.bPaused = false;
        break;
    case Actor:
        if (!SwitchStudy(Mode, 1 - L.Athlete))
            return false;
        Restart();
        break;
    case DrawDebug:
        if (!bLong)
            return false;
        bDebug = !bDebug;
        break;
    case Drip:
        if (Mode == Exit)
        {
            Lens = Lens == 6 ? 0 : 6;
            Angle = Elevation = 0;
            CameraZoom = 1;
            L.CutView();
            break;
        }
        bWet = !bWet;
        Mask |= af::Water;
        break;
    case CycleLight:
        L.SelectLook((L.PhotoLook[L.Stage] + 1) % 4, false);
        break;
    default:
        return false;
    }
    Presented = ~uint64(0);
    SetLayers();
    return true;
}
bool FShoreLab::Relay(const FString& Name, const FString& Target)
{
    if (!bReady)
        return false;
    if (Name == TEXT("athlete"))
        return (Lab.Athlete == (Target == TEXT("theo") ? 1 : 0)) || Action(Actor);
    if (Name == TEXT("transport"))
    {
        if (Target == TEXT("play") || Target == TEXT("pause"))
            return Lab.bPaused == (Target == TEXT("pause")) || Action(Pause);
        if (Target == TEXT("frame"))
            return Action(StepFrame);
        if (Mode == Exit)
            return false;
        Lab.Act(Target == TEXT("walk") ? 13 : Target == TEXT("run") ? 14 : Target == TEXT("idle") ? 12 : 15);
        return true;
    }
    if (Name == TEXT("pattern"))
    {
        if (Mode != Fitting || Lab.Athlete != 0)
            return false;
        return bArtist == (Target == TEXT("cape")) || Action(PatternStudy);
    }
    if (Name == TEXT("seam"))
        return Action(Target == TEXT("zip")    ? Slider
                      : Target == TEXT("tie")  ? Knot
                      : Target == TEXT("tear") ? Rip
                      : Target == TEXT("pull") ? Pull
                                               : Mend);
    if (Name == TEXT("layers"))
    {
        if (Mode == Exit && Target == TEXT("soak"))
            return false;
        if (Target == TEXT("animation") || Target == TEXT("live"))
            return bBaseline == (Target == TEXT("animation")) || Action(Reference);
        return Action(Target == TEXT("cloth")          ? Cloth
                      : Target == TEXT("guides")       ? Guides
                      : Target == TEXT("water")        ? Water
                      : Target == TEXT("tissue")       ? Tissue
                      : Target == TEXT("wind")         ? Wind
                      : Target == TEXT("soak")         ? Drip
                      : Target == TEXT("feedback")     ? Feedback
                      : Target == TEXT("shell")        ? Shell
                      : Target == TEXT("transmission") ? Optics
                                                       : DrawDebug);
    }
    if (Name == TEXT("profile"))
    {
        int Want = Target == TEXT("lite") ? 1 : Target == TEXT("balanced") ? 2 : 3;
        while (Level != Want)
            if (!Action(Quality))
                return false;
        return true;
    }
    if (Name == TEXT("lens"))
    {
        if (Target == TEXT("surface") && Mode != Exit)
            return false;
        Lens = Target == TEXT("surface")  ? 6
               : Target == TEXT("follow") ? 0
               : Target == TEXT("front")  ? 1
               : Target == TEXT("side")   ? 2
               : Target == TEXT("rear")   ? 3
               : Target == TEXT("detail") ? 4
                                          : 5;
        Angle = Elevation = 0;
        CameraZoom = 1;
        Lab.CutView();
        return true;
    }
    if (Name == TEXT("lab_view") && Target == TEXT("panel"))
        return Action(Hud);
    return false;
}
void FShoreLab::Input(APlayerController* PC)
{
    auto Tap = [PC](FKey Key) { return PC->WasInputKeyJustPressed(Key); };
    auto Down = [PC](FKey Key) { return PC->IsInputKeyDown(Key); };
    for (auto Item : TArray<TPair<FKey, int32>>{
             {EKeys::One, Pool},    {EKeys::Two, Vest},       {EKeys::Three, Hair},     {EKeys::Four, Press},
             {EKeys::Five, Stride}, {EKeys::C, PatternStudy}, {EKeys::J, Slider},       {EKeys::K, Knot},
             {EKeys::U, Rip},       {EKeys::Enter, Pull},     {EKeys::BackSpace, Mend}, {EKeys::R, Replay},
             {EKeys::B, Reference}, {EKeys::P, Pause},        {EKeys::SpaceBar, Pause}, {EKeys::F5, StepFrame},
             {EKeys::T, Slow},      {EKeys::F6, CycleLight},  {EKeys::H, Hud},          {EKeys::V, Camera},
             {EKeys::X, Shell},     {EKeys::O, Optics},       {EKeys::G, DrawDebug},    {EKeys::Tab, Actor},
             {EKeys::F2, Quality},  {EKeys::F3, Cloth},       {EKeys::F4, Guides},      {EKeys::F1, Feedback},
             {EKeys::Eight, Drip},  {EKeys::Nine, Wind},      {EKeys::Zero, Motion}})
        if (Tap(Item.Key))
            Action(Item.Value);
    if (Tap(EKeys::F9))
        Lab.SaveStill();
    if (Tap(EKeys::E))
        Lab.ShowNote(WriteLive() ? TEXT("CSV saved / Measurements") : TEXT("CSV not saved"));
    float X = 0, Y = 0;
    bool Left = Down(EKeys::LeftMouseButton), Right = Down(EKeys::RightMouseButton);
    if (!PC->GetMousePosition(X, Y))
    {
        if (!Left && bDrag)
        {
            bDrag = false;
            Driver = 0;
            TailSide = -1;
            Extension = Grip = 0;
            Garment->ReleaseVertex();
        }
        return;
    }
    Lab.Mouse = FVector2D(X, Y) / Lab.ControlScale;
    float Wheel = PC->GetInputAnalogKeyState(EKeys::MouseWheelAxis);
    if (FMath::IsNearlyZero(Wheel))
        Wheel = float(Tap(EKeys::MouseScrollUp)) - float(Tap(EKeys::MouseScrollDown));
    Wheel += float(Tap(EKeys::Equals)) - float(Tap(EKeys::Hyphen));
    if (Driver == 1 || Driver == 4 || (Driver == 3 && TailSide >= 0))
        Depth = FMath::Clamp(Depth + Wheel * 1.6f, -14.f, 22.f);
    else if (Wheel != 0)
        CameraZoom = FMath::Clamp(CameraZoom * FMath::Pow(.893f, Wheel), .49f, 2.4f);
    if (Right && bOrbiting)
    {
        Angle = FRotator::NormalizeAxis(Angle - float(Lab.Mouse.X - PrevMouse.X) * .32f);
        Elevation = FMath::Clamp(Elevation + float(Lab.Mouse.Y - PrevMouse.Y) * .23f, -25.f, 48.f);
    }
    // Rotating the view must not pull the seam or change the pressure target.
    if (Left && bDrag && (bOrbiting || Right))
    {
        if (Driver == 1 || Driver == 4 || (Driver == 3 && TailSide >= 0))
        {
            DragStart = af::vector(Driver == 1 ? Garment->Grip.target : Goal);
            Depth = 0;
        }
        DragBegin = Lab.Mouse;
        PrevMouse = Lab.Mouse;
        bOrbiting = Right;
        return;
    }
    bOrbiting = Right;
    PrevMouse = Lab.Mouse;
    if (Tap(EKeys::LeftMouseButton))
    {
        for (auto& Hit : Lab.Hits)
            if (Lab.Mouse.X >= Hit.X && Lab.Mouse.X < Hit.X + Hit.W && Lab.Mouse.Y >= Hit.Y
                && Lab.Mouse.Y < Hit.Y + Hit.H)
            {
                Action(Hit.Id);
                return;
            }
        if (Lab.bPanel
            && ((Lab.Mouse.X >= Lab.PanelLeft() && Lab.Mouse.X < Lab.PanelLeft() + 268
                 && Lab.Mouse.Y < Lab.PanelTop() + 636)
                || (Lab.Mouse.X >= Lab.ScreenWidth / Lab.ControlScale - 276 && Lab.Mouse.Y < Lab.PanelTop() + 656)))
            return;
        if (!Enabled(af::Fabric) || !Enabled(af::Touch))
            return;
        DragBegin = Lab.Mouse;
        ActionTime = -1;
        Grip = Extension = Depth = 0;
        Driver = 0;
        TailSide = -1;
        FMinimalViewInfo V;
        Lab.CalcCamera(0, V);
        float D = .5f * Lab.ScreenWidth / FMath::Tan(FMath::DegreesToRadians(V.FOV * .5f));
        FVector Ray = V.Rotation.RotateVector(
            FVector(D, X - .5f * Lab.ScreenWidth, .5f * Lab.ScreenHeight - Y).GetSafeNormal());
        af::RayHit Hit = Garment->Cloth.pick(af::point(V.Location), af::point(Ray));
        const auto Near = [&](af::Point P) { return (Lab.ProjectPoint(af::vector(P)) - Lab.Mouse).Size() < 32.; };
        if (Mode == Pressure)
        {
            Driver = 4;
            DragStart = AtJoint(2) + FVector(22, 0, 6);
        }
        else if (Fastening == 0 && Near(LatchPoint))
            Driver = 2;
        else if (Fastening == 1 && (Near(Garment->Cords.tails[0].end()) || Near(Garment->Cords.tails[1].end())))
        {
            // After release either loose end remains directly manipulable. Do not pull its neighbour.
            Driver = 3;
            const auto Gap = [&](int Id)
            { return (Lab.ProjectPoint(af::vector(Garment->Cords.tails[Id].end())) - Lab.Mouse).SizeSquared(); };
            TailSide = Gap(0) < Gap(1) ? 0 : 1;
            Goal = Garment->Cords.tails[TailSide].end();
            DragStart = af::vector(Goal);
            Garment->HoldCordEnd(TailSide != 0, DragStart);
        }
        else if (Fastening == 1 && Garment->ClosedStitches() > 0 && Near(LatchPoint))
            Driver = 3;
        else if (Fastening == 2
                 && Near(af::mix(Garment->Cloth.p[Garment->Cloth.stitches.front().a],
                                 Garment->Cloth.p[Garment->Cloth.stitches.front().b], .5f)))
        {
            Driver = 5;
            ActionStart = 0;
        }
        else if (Hit.vertex >= 0)
        {
            if (Fastening == 2 && Garment->Cloth.stitchId[Hit.vertex] >= 0)
            {
                Driver = 5;
                ActionStart = float(Garment->Cloth.stitchId[Hit.vertex])
                              / FMath::Max(1, int(Garment->Cloth.stitches.size()) - 1);
            }
            else
            {
                DragStart = af::vector(Garment->Cloth.p[Hit.vertex]);
                if (Garment->HoldVertex(Hit.vertex, DragStart))
                    Driver = 1;
            }
        }
        bDrag = Driver != 0;
        if (bDrag)
            Lab.bPaused = false;
    }
    if (!Left)
    {
        if (bDrag)
        {
            Garment->ReleaseVertex();
            Extension = Grip = 0;
            bDrag = false;
            Driver = 0;
            TailSide = -1;
        }
        return;
    }
    if (!bDrag)
        return;
    const auto Move = Lab.Mouse - DragBegin;
    if (Driver == 2)
    {
        const auto& W = Garment->Cloth;
        const auto Top = Lab.ProjectPoint(af::vector(W.anchor[W.stitches.front().a].guide));
        const auto Bottom = Lab.ProjectPoint(af::vector(W.anchor[W.stitches.back().a].guide));
        Zipper = FMath::Clamp(float(FVector2D::DotProduct(Lab.Mouse - Top, Bottom - Top)
                                    / FMath::Max(1., (Bottom - Top).SizeSquared())),
                              0.f, 1.f);
    }
    else if ((Driver == 3 && TailSide < 0) || Driver == 5)
    {
        Extension = FMath::Min(26.f, float(Move.Size()) * .12f);
    }
    else
    {
        FMinimalViewInfo V;
        Lab.CalcCamera(0, V);
        FVector Fwd = V.Rotation.Vector();
        float Scale = 2.f * FMath::Tan(FMath::DegreesToRadians(V.FOV * .5f))
                      * float((DragStart - V.Location).Dot(Fwd)) * Lab.ControlScale / Lab.ScreenWidth;
        FVector Want = DragStart + V.Rotation.RotateVector(FVector(-Depth, Move.X * Scale, -Move.Y * Scale));
        Goal = af::point(Want);
        if (Driver == 3)
            Extension = FMath::Min(26.f, float((Want - DragStart).Size()));
        if (Driver == 1)
            Garment->HoldVertex(Garment->Grip.id, Want);
    }
}
