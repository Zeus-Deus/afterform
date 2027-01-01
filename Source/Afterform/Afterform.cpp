#include "CoreMinimal.h"
#include "Modules/ModuleManager.h"
#if AF_WITH_RELAY && __has_include("PlayRelayPawn.h")
#include "PlayRelayPawn.h"
#include "ShoreLab.h"
#include "ShoalStudy.h"
#include "CowlStudy.h"
#include "AfterformDrapeComponent.h"
#endif

// Development-only player actions. No console, file paths, raw keys or editor commands.
class FAfterformGame : public FDefaultGameModuleImpl
{
#if defined(PLAYRELAY_PAWN_EXTENSIONS)
    FDelegateHandle Registered;
    static void RegisterLab(APawn& Pawn, PlayRelay::FPawnWorld& Driver, PlayRelay::FSession& Session)
    {
        using namespace PlayRelay;
        TWeakObjectPtr<ALabPawn> Weak(Cast<ALabPawn>(&Pawn));
        if (!Weak.IsValid())
            return;
        Driver.Objective = [Weak]() -> FString
        {
            if (Weak.IsValid() && Weak->Shoal)
                return Weak->Shoal->Status();
            if (Weak.IsValid() && Weak->Cowl)
                return Weak->Cowl->Status();
            if (Weak.IsValid() && Weak->Shore)
                return Weak->Shore->Status();
            if (const auto* L = Weak.Get())
                return FString::Printf(
                    TEXT("%s | studio %d | %s | %s | %s | drape %d %.1f ms"), L->Athlete ? TEXT("Theo") : TEXT("Mira"), L->Stage,
                    !L->Tissue->bSimulate ? TEXT("animation")
                    : L->Tissue->bNeural  ? TEXT("neural")
                                          : TEXT("spring"),
                    L->bPaused ? TEXT("paused") : TEXT("playing"), L->bLoading ? TEXT("warming") : TEXT("ready"),
                    L->DrapeWorn % 10, L->Drape && L->DrapeWorn ? L->Drape->SolveMs : 0.f);
            return TEXT("No athlete");
        };
        FMechanic Lab{
            TEXT("afterform.lab"),
            1,
            {{TEXT("studio"),
              TEXT("Choose a Movement Lab location"),
              true,
              TEXT("choice"),
              {TEXT("track"), TEXT("gym"), TEXT("deck"), TEXT("cove")}},
             {TEXT("lab_view"),
              TEXT("Frame the selected athlete"),
              true,
              TEXT("choice"),
              {TEXT("front"), TEXT("side"), TEXT("back"), TEXT("portrait"), TEXT("panel")}},
             {TEXT("transport"),
              TEXT("Control the lab clock or movement"),
              true,
              TEXT("choice"),
              {TEXT("pause"), TEXT("play"), TEXT("frame"), TEXT("walk"), TEXT("run"), TEXT("idle"), TEXT("jump")}},
             {TEXT("response"),
              TEXT("Select a tissue path"),
              true,
              TEXT("choice"),
              {TEXT("neural"), TEXT("spring"), TEXT("animation")}},
             {TEXT("study"),
              TEXT("Enter or restart a Waterline study, or return to the lab"),
              true,
              TEXT("choice"),
              {TEXT("exit"), TEXT("fasteners"), TEXT("hair"), TEXT("pressure"), TEXT("stride"), TEXT("return")}},
             {TEXT("cowl"), TEXT("Open the live cowl dress, switch its cloth solver, or return to the lab"), true,
              TEXT("choice"), {TEXT("open"), TEXT("new"), TEXT("released"), TEXT("pause"), TEXT("play"), TEXT("reset"),
                               TEXT("return")}},
             {TEXT("cowl_pose"), TEXT("In Cowl: lean the mannequin, or let it keep moving"), true, TEXT("choice"),
              {TEXT("move"), TEXT("upright"), TEXT("forward"), TEXT("back"), TEXT("left"), TEXT("right"),
               TEXT("twist_left"), TEXT("twist_right")}},
             {TEXT("cowl_tug"), TEXT("In Cowl: pull the hem for a second, then let go"), true, TEXT("choice"),
              {TEXT("left"), TEXT("right"), TEXT("front")}},
             {TEXT("cowl_view"), TEXT("In Cowl: change the camera, show contact load, or hide the strip"), true,
              TEXT("choice"), {TEXT("front"), TEXT("neckline"), TEXT("side"), TEXT("back"), TEXT("load"),
                               TEXT("fabric"), TEXT("hud"), TEXT("clean")}},
             {TEXT("shoal"), TEXT("Open a live coast, drop an impact, drive the water clock or return to the lab"),
              true, TEXT("choice"), {TEXT("swell"), TEXT("still"), TEXT("drop"), TEXT("pause"), TEXT("play"),
                                      TEXT("step"), TEXT("reset"), TEXT("return")}},
             {TEXT("water_view"), TEXT("In Shoal: change camera, hide or restore the instrument strip"), true,
              TEXT("choice"), {TEXT("shore"), TEXT("float"), TEXT("aerial"), TEXT("drift"), TEXT("impact"), TEXT("wash"), TEXT("hud"), TEXT("clean")}},
             {TEXT("water_light"), TEXT("Change coastal light without advancing or restarting water"), true,
              TEXT("choice"), {TEXT("day"), TEXT("dawn")}},
             {TEXT("water_cast"), TEXT("Restart with a moored buoy or with no buoy and no hidden wake"), true,
              TEXT("choice"), {TEXT("buoy"), TEXT("empty")}},
             {TEXT("water_optics"), TEXT("Change rendering without resetting the water or moving the clock"), true,
              TEXT("choice"), {TEXT("linked"), TEXT("low"), TEXT("medium"), TEXT("high")}},
             {TEXT("water_budget"), TEXT("Restart Shoal at a chosen simulation resolution"), true,
              TEXT("choice"), {TEXT("low"), TEXT("medium"), TEXT("high")}},
             {TEXT("pattern"),
              TEXT("Mira in Fasteners: fit the stock vest or the exported two-bone cape"),
              true,
              TEXT("choice"),
              {TEXT("vest"), TEXT("cape")}},
             {TEXT("seam"),
              TEXT("In Waterline, choose a closure, apply the test pull, or restore the seam"),
              true,
              TEXT("choice"),
              {TEXT("zip"), TEXT("tie"), TEXT("tear"), TEXT("pull"), TEXT("reset")}},
             {TEXT("layers"),
              TEXT("Waterline: select live or animation-only, or toggle a named layer"),
              true,
              TEXT("choice"),
              {TEXT("animation"), TEXT("live"), TEXT("cloth"), TEXT("guides"), TEXT("water"), TEXT("tissue"),
               TEXT("wind"), TEXT("soak"), TEXT("feedback"), TEXT("shell"), TEXT("transmission"), TEXT("debug")}},
             {TEXT("profile"),
              TEXT("Choose maximum physics detail in Waterline"),
              true,
              TEXT("choice"),
              {TEXT("lite"), TEXT("balanced"), TEXT("hero")}},
             {TEXT("lens"),
              TEXT("Choose a Waterline camera; surface requires Pool exit"),
              true,
              TEXT("choice"),
              {TEXT("follow"), TEXT("front"), TEXT("side"), TEXT("rear"), TEXT("detail"), TEXT("face"),
               TEXT("surface")}},
             {TEXT("drape"), TEXT("Movement Lab: wear a free-hanging garment, change the wind or show the weave"), true,
              TEXT("choice"), {TEXT("off"), TEXT("skirt"), TEXT("cape"), TEXT("wind"), TEXT("still"), TEXT("grid"),
                               TEXT("solid")}},
             {TEXT("athlete"),
              TEXT("Select a fitted athlete"),
              true,
              TEXT("choice"),
              {TEXT("mira"), TEXT("theo")}}},
            [Weak](IWorld& World, const FString& Name, const FString& Target) -> PlayRelay::FEvent
            {
                auto* L = Weak.Get();
                if (!L || !static_cast<FPawnWorld&>(World).CanAct() || !L->bReady || L->bLoading || L->bCapture
                    || L->bDemo || L->bTest)
                    return PlayRelay::FEvent::Refuse(TEXT("input_blocked"), Target);
                if (Name.StartsWith(TEXT("cowl")))
                {
                    if (!L->Cowl && Name == TEXT("cowl") && Target == TEXT("open"))
                        L->OpenCowl();
                    if (!L->Cowl || !L->Cowl->Command(Name, Target))
                        return PlayRelay::FEvent::Refuse(TEXT("cowl_unavailable"), Target);
                    if (L->Cowl->bExit)
                        L->CloseCowl();
                }
                else if (L->Cowl)
                    return PlayRelay::FEvent::Refuse(TEXT("return_from_cowl_first"), Target);
                else if (Name == TEXT("shoal") || Name == TEXT("water_view") || Name == TEXT("water_budget")
                    || Name == TEXT("water_cast") || Name == TEXT("water_light") || Name == TEXT("water_optics"))
                {
                    if (!L->Shoal && Name == TEXT("shoal") && (Target == TEXT("swell") || Target == TEXT("still")))
                        L->OpenShoal(0);
                    if (!L->Shoal || !L->Shoal->Command(Name, Target))
                        return PlayRelay::FEvent::Refuse(TEXT("water_unavailable"), Target);
                    if (L->Shoal->bExit && !L->CloseShoal())
                        return PlayRelay::FEvent::Refuse(L->Shoal->Hold == FShoalStudy::EHold::Assets
                                                            ? TEXT("room_assets") : TEXT("room_budget"), Target);
                }
                else if (L->Shoal)
                    return PlayRelay::FEvent::Refuse(TEXT("return_from_shoal_first"), Target);
                else if (Name == TEXT("study"))
                {
                    if (Target != TEXT("return") && Target != TEXT("exit") && Target != TEXT("fasteners")
                        && Target != TEXT("hair") && Target != TEXT("pressure") && Target != TEXT("stride"))
                        return PlayRelay::FEvent::Refuse(TEXT("invalid_target"), Target);
                    if (Target == TEXT("return"))
                    {
                        if (!L->Shore)
                            return PlayRelay::FEvent::Refuse(TEXT("not_in_study"), Target);
                        L->CloseShore();
                    }
                    else if (!L->OpenShore(Target == TEXT("exit")        ? 0
                                           : Target == TEXT("fasteners") ? 1
                                           : Target == TEXT("hair")      ? 2
                                           : Target == TEXT("pressure")  ? 3
                                                                         : 4))
                        return PlayRelay::FEvent::Refuse(TEXT("study_unavailable"), Target);
                }
                else if (L->Shore)
                {
                    if (!L->Shore->Relay(Name, Target))
                        return PlayRelay::FEvent::Refuse(TEXT("not_available_here"), Target);
                }
                else if (Name == TEXT("studio"))
                {
                    if (Target != TEXT("track") && Target != TEXT("gym") && Target != TEXT("deck")
                        && Target != TEXT("cove"))
                        return PlayRelay::FEvent::Refuse(TEXT("invalid_target"), Target);
                    L->Act(Target == TEXT("track")  ? 39
                           : Target == TEXT("gym")  ? 40
                           : Target == TEXT("deck") ? 41
                                                    : 42);
                }
                else if (Name == TEXT("lab_view"))
                {
                    if (Target != TEXT("front") && Target != TEXT("side") && Target != TEXT("back")
                        && Target != TEXT("portrait") && Target != TEXT("panel"))
                        return PlayRelay::FEvent::Refuse(TEXT("invalid_target"), Target);
                    L->Act(Target == TEXT("front")      ? 46
                           : Target == TEXT("side")     ? 47
                           : Target == TEXT("back")     ? 48
                           : Target == TEXT("portrait") ? 57
                                                        : 19);
                }
                else if (Name == TEXT("drape"))
                {
                    if (Target == TEXT("wind") || Target == TEXT("still"))
                        L->bDrapeWind = Target == TEXT("wind");
                    else if (Target == TEXT("grid") || Target == TEXT("solid"))
                        L->bDrapeGrid = Target == TEXT("grid");
                    else if (Target == TEXT("off") || Target == TEXT("skirt") || Target == TEXT("cape"))
                        L->ChooseDrape(Target == TEXT("off") ? 0 : Target == TEXT("skirt") ? 1 : 2);
                    else
                        return PlayRelay::FEvent::Refuse(TEXT("invalid_target"), Target);
                }
                else if (Name == TEXT("athlete"))
                    L->Act(Target == TEXT("theo") ? 11 : 10);
                else if (Name == TEXT("transport"))
                {
                    if (Target == TEXT("pause") || Target == TEXT("play"))
                    {
                        if (L->bPaused != (Target == TEXT("pause")))
                            L->Act(21);
                    }
                    else
                        L->Act(Target == TEXT("frame")  ? 68
                               : Target == TEXT("walk") ? 13
                               : Target == TEXT("run")  ? 14
                               : Target == TEXT("idle") ? 12
                                                        : 15);
                }
                else if (Name == TEXT("response"))
                {
                    if (L->Tissue->bSimulate != (Target != TEXT("animation")))
                        L->Act(16);
                    if (L->Tissue->bSimulate && L->Tissue->bNeural != (Target == TEXT("neural")))
                        L->Act(27);
                }
                else
                    return PlayRelay::FEvent::Refuse(TEXT("unsupported"), Target);
                return PlayRelay::FEvent{TEXT("selected"), Target, {}, Name};
            }};
        if (!Session.Register(MoveTemp(Lab)))
            UE_LOG(LogTemp, Error, TEXT("AF failed to register lab controls"));
    }

public:
    virtual void StartupModule() override { Registered = PlayRelay::OnPawnBinding().AddStatic(&RegisterLab); }
    virtual void ShutdownModule() override { PlayRelay::OnPawnBinding().Remove(Registered); }
#endif
};
IMPLEMENT_PRIMARY_GAME_MODULE(FAfterformGame, Afterform, "Afterform");
