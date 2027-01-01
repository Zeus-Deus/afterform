#include "LabPawn.h"
#include "AfterformDrapeComponent.h"
#include "Materials/MaterialInstanceDynamic.h"

// Free-hanging garments in the Movement Lab. One place decides what is worn, so every route in and
// out of the other studies ends in the right state.
void ALabPawn::ChooseDrape(int32 Which)
{
    DrapeChoice = FMath::Clamp(Which, 0, 2);
    if (Athlete == 1 && DrapeChoice == 1)
        DrapeChoice = 2; // the skirt is cut for Mira
    const TCHAR* Names[] = {TEXT("Drape off"), TEXT("Free skirt  /  0 for wind"), TEXT("Free cape  /  0 for wind")};
    ShowNote(Names[DrapeChoice]);
}
void ALabPawn::SyncDrape(float RealDt)
{
    const bool bRoom = bReady && !bLoading && !Shore && !Shoal && !Cowl;
    const int32 Which = Athlete == 1 && DrapeChoice == 1 ? 2 : DrapeChoice;
    const int32 Want = bRoom && Which ? Which + Athlete * 10 : 0;
    if (Want != DrapeWorn)
    {
        DrapeWorn = Want;
        if (!Want)
        {
            if (Drape)
                Drape->EnableMotion(false);
        }
        else
        {
            if (!Drape)
            {
                Drape = NewObject<UAfterformDrapeComponent>(this);
                Drape->bAutoBind = false;
                Drape->bFloor = true;
                Drape->RegisterComponent();
            }
            const bool bCape = Which == 2;
            // Arms hang beside a skirt, and lie under a cape.
            Drape->IgnoreBones = {TEXT("head"), TEXT("hand_l"), TEXT("hand_r")};
            Drape->Limbs.Reset();
            if (!bCape)
            {
                Drape->IgnoreBones = {TEXT("head"), TEXT("lowerarm_l"), TEXT("lowerarm_r")};
                Drape->Limbs = {{TEXT("lowerarm_l"), TEXT("hand_l"), 4.2f, 15.f},
                                {TEXT("lowerarm_r"), TEXT("hand_r"), 4.2f, 15.f}};
            }
            Drape->WeightGsm = bCape ? 160.f : 90.f;
            Drape->Stiffness = bCape ? .75f : .9f;
            Drape->Damping = bCape ? 60.f : 120.f;
            Drape->Billow = bCape ? 12.f : 5.f;
            auto* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Hall/Shore/M_Drape.M_Drape"));
            DrapeLook = Base ? UMaterialInstanceDynamic::Create(Base, this) : nullptr;
            if (DrapeLook)
            {
                DrapeLook->SetVectorParameterValue(TEXT("Colour"), bCape ? FLinearColor(.36f, .012f, .022f)
                                                                         : FLinearColor(.015f, .11f, .15f));
                DrapeLook->SetVectorParameterValue(TEXT("Lining"), bCape ? FLinearColor(.17f, .010f, .016f)
                                                                         : FLinearColor(.010f, .07f, .10f));
            }
            const TCHAR* Name = !bCape ? TEXT("MiraSkirt") : Athlete ? TEXT("TheoCape") : TEXT("MiraCape");
            if (!Drape->Fit(Body, Name, DrapeLook))
            {
                Drape->EnableMotion(false);
                DrapeChoice = 0;
                ShowNote(TEXT("Check the drape pattern and material"));
            }
        }
        DrapeStage = Stage;
    }
    if (!Drape || !DrapeWorn)
        return;
    if (DrapeStage != Stage)
    {
        DrapeStage = Stage;
        Drape->ResetCloth();
    }
    // The cloth keeps the lab's clock: paused, slowed, or fixed when a take is recorded.
    const float LabDt = bPaused ? 0.f : (bCapture ? 1.f / FPS : FMath::Min(.08f, RealDt)) * (bSlow ? .35f : 1.f);
    Drape->TimeScale = RealDt > 0 ? LabDt / RealDt : 0.f;
    DrapeClock += LabDt;
    const double Gust = 1. + .22 * FMath::Sin(DrapeClock * 1.3) + .12 * FMath::Sin(DrapeClock * 3.1 + 1.);
    // Gusts come from ahead and to one side. Running on the spot adds the air she would be running into.
    const FVector Ahead = FRotator(0, Heading, 0).Vector(), Across = FRotator(0, Heading + 90, 0).Vector();
    const double Headwind = FMath::Max(0.f, MotionSpeed - Speed);
    Drape->WindCmS = -Ahead * Headwind;
    if (bDrapeWind)
        Drape->WindCmS += (-Ahead * 260. + Across * (70. * FMath::Sin(DrapeClock * .6))) * Gust;
    DrapeWipe = FMath::FInterpConstantTo(DrapeWipe, bDrapeGrid ? 1.f : 0.f, LabDt, .55f);
    DrapeLook->SetScalarParameterValue(TEXT("Grid"), DrapeWipe);
}

// Only the player's own controls are used here: turning, running, wind, slow motion and the grid.
void ALabPawn::FilmDrape()
{
    if (bLoading)
        return;
    const bool bSpin = DrapeShot == TEXT("spin"), bRun = DrapeShot == TEXT("run"),
               bWind = DrapeShot == TEXT("wind");
    if (!bDrapeShotReady)
    {
        bDrapeShotReady = true;
        bPanel = false;
        PanelShift = 0;
        ChangeAvatar(bWind ? 1 : 0);
        ChangeStage(bWind ? 3 : 0);
        ChooseDrape(bSpin ? 1 : 2);
        MessageTTL = 0;
        Preview = 0;
        if (bRun)
            At = FVector(-1650, 0, 0);
        bDrapeWind = bWind || DrapeShot == TEXT("grid");
    }
    const float T = FMath::Max(0, ViewFrame) / float(FPS), Dt = 1.f / FPS;
    const auto Ramp = [](float X) { return FMath::SmoothStep(0.f, 1.f, X); };
    if (bSpin)
    {
        // Wind up, whirl one way, stop dead so the skirt wraps, then whirl back.
        const float Rate = 430 * (Ramp((T - .6f) / .9f) - Ramp((T - 3.6f) / .35f))
                           - 430 * (Ramp((T - 5) / .8f) - Ramp((T - 8) / .35f));
        Heading = FRotator::NormalizeAxis(Heading + Rate * Dt);
        Orbit = 20 + 3 * T;
        Pitch = 3.f + 9 * Ramp((T - 5) / 3);
        TargetZoom = Zoom = .86f;
        Pan = -14;
    }
    else if (bRun)
    {
        // Down the length of the track, with the camera travelling alongside and dropping behind.
        Wanted = ViewFrame >= 0 ? FVector(1, 0, 0) : FVector::ZeroVector;
        bSprint = true;
        Orbit = 62 + 100 * Ramp((T - .5f) / 7);
        Pitch = 2 + 5 * Ramp(T / 7);
        TargetZoom = Zoom = .9f;
        Pan = 0;
    }
    else if (bWind)
    {
        Orbit = 28 + 15.5f * T;
        Pitch = -4.f + 7 * Ramp((T - 3) / 6);
        TargetZoom = Zoom = .98f + .06f * Ramp((T - 2) / 6);
        Pan = 4;
    }
    else
    {
        Orbit = 158 + 5 * T;
        Pitch = 5;
        TargetZoom = Zoom = .92f;
        Pan = 2;
        bDrapeGrid = T > 2 && T < 6.5f;
    }
}
