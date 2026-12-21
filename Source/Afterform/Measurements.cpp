#include "LabPawn.h"
#include "Camera/CameraTypes.h"
#include "Engine/World.h"
#include "Components/SkeletalMeshComponent.h"
#include "Misc/DateTime.h"
#include "Misc/Paths.h"
#include "Misc/FileHelper.h"
#include "HAL/FileManager.h"
#include "UnrealClient.h"

// Always bounded: 20 seconds at 120 Hz. Captures contain solver outputs, never raw user input.
void ALabPawn::SampleHistory()
{
    if (bMeasurePerformance || bProbe || JointPositions.Num() != 20)
        return;
    if (History.Num() != 2400)
        History.SetNum(2400);
    auto& S = History[HistoryWrite];
    HistoryWrite = (HistoryWrite + 1) % History.Num();
    HistoryCount = FMath::Min(HistoryCount + 1, History.Num());
    S.Time = Clock;
    S.WalkPhase = Phase;
    S.Head = JointPositions[5];
    S.Who = Athlete;
    S.Kit = Kits[Athlete];
    S.Scene = Stage;
    S.Motion = JumpPhase >= 0. ? 3 : RunFrac >= .5f ? 2 : WalkFrac > .15f ? 1 : 0;
    S.PlaySpeed = Speed;
    S.Engine = Tissue->bSimulate ? (Tissue->bNeural ? 2 : 1) : 0;
    S.Tool = Held.Valid() ? HandMode : 0;
    S.ContactId = Held.Valid() ? ContactCount : 0;
    S.Holding = bHolding;
    S.Cap = HasCap();
    S.Lumen = UseLumen();
    S.Lighting = CurrentLighting();
    S.RepeatOf = bReplaying && Held.Valid() ? LastTake[Athlete].Id : 0;
    S.Triangle = Held.Valid() ? Held.Tri / 3 : -1;
    S.DragSize = Held.Valid() ? CurrentDrag : 0.f;
    S.Grip = GripDepth;
    S.Lid = Blink;
    S.Breath = LastShape[6];
    S.Hit = Held.Region;
    S.Surface = Held.Valid() ? Pressure.Dot(Held.Normal) * 10. : 0.;
    S.Force = Force;
    S.Params = Shape;
    S.Distance = Pressure.Size();
    S.Shear = Held.Valid() ? FVector::VectorPlaneProject(Pressure, Held.Normal).Size() : 0.;
    for (int k = 0; k < 9; ++k)
        S.Delta[k] = FVector3f(Tissue->GetOffset(k) * 10.);
}
bool ALabPawn::SaveHistory(const FString& Path) const
{
    if (!HistoryCount)
        return false;
    FString Data = TEXT(
        "seconds,athlete,kit,scene,motion,speed_cm_s,phase,head_x,head_y,head_z,solver,tool,contact_region,surface_"
        "mm,force,chest,abdomen,hips,arms,legs,shoulders,firmness,damping,support,response,distance_cm,shear_cm");
    for (const TCHAR* Label : {TEXT("chest_l"), TEXT("chest_r"), TEXT("abdomen"), TEXT("hip_l"), TEXT("hip_r"),
                               TEXT("leg_l"), TEXT("leg_r"), TEXT("arm_l"), TEXT("arm_r")})
        for (const TCHAR* Axis : {TEXT("x"), TEXT("y"), TEXT("z")})
            Data += FString::Printf(TEXT(",%s_%s_mm"), Label, Axis);
    Data += TEXT(",contact_id,held,grip_cm,blink,breath,cap,repeat_of,anchor_tri,drag_cm,lumen,light_yaw,light_"
                 "pitch,key_gain,fill_gain,rim_gain,warmth,exposure_ev\n");
    Data.Reserve(560 * HistoryCount + 1024);
    const TCHAR* Solver[] = {TEXT("off"), TEXT("spring"), TEXT("neural")};
    const TCHAR* Tools[] = {TEXT("none"), TEXT("tap"), TEXT("push"), TEXT("grab"), TEXT("slap"), TEXT("punch")};
    for (int k = 0; k < HistoryCount; ++k)
    {
        const auto& S = History[(HistoryWrite + History.Num() - HistoryCount + k) % History.Num()];
        Data.Appendf(TEXT("%.7f,%s,%d,%d,%d,%.4f,%.8f,%.5f,%.5f,%.5f,%s,%s,%d,%.5f,%.4f"), S.Time,
                     S.Who ? TEXT("Theo") : TEXT("Mira"), S.Kit, S.Scene, S.Motion, S.PlaySpeed, S.WalkPhase,
                     S.Head.X, S.Head.Y, S.Head.Z, Solver[S.Engine], Tools[S.Tool], S.Hit, S.Surface, S.Force);
        for (float V : S.Params.Knob)
            Data.Appendf(TEXT(",%.5f"), V);
        Data.Appendf(TEXT(",%.7f,%.7f"), S.Distance, S.Shear);
        for (auto V : S.Delta)
            Data.Appendf(TEXT(",%.6f,%.6f,%.6f"), V.X, V.Y, V.Z);
        Data.Appendf(TEXT(",%d,%d,%.5f,%.6f,%.6f,%d,%d,%d,%.5f"), S.ContactId, int32(S.Holding), S.Grip, S.Lid,
                     S.Breath, int32(S.Cap), S.RepeatOf, S.Triangle, S.DragSize);
        const auto& L = S.Lighting;
        Data.Appendf(TEXT(",%d,%.3f,%.3f,%.4f,%.4f,%.4f,%.4f,%.4f\n"), int32(S.Lumen), L.Yaw(), L.Pitch(), L.Key(),
                     L.Fill(), L.Rim(), L.Warmth(), L.Exposure());
    }
    return FFileHelper::SaveStringToFile(Data, *Path, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}
void ALabPawn::SaveStill()
{
    // Screenshot readback is opt-in. The HUD skips precisely this view and the
    // renderer keeps the player's actual pose, camera, garment and lighting.
    if (bCapture || !StillPath.IsEmpty() || FScreenshotRequest::IsScreenshotRequested())
        return;
    const FString Root = FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Stills"));
    if (!IFileManager::Get().MakeDirectory(*Root, true))
    {
        ShowNote(TEXT("Could not create Stills"));
        return;
    }
    const FString Who = Shoal ? TEXT("Shoal") : (Athlete ? TEXT("Theo") : TEXT("Mira"));
    StillPath = Root / (Who + TEXT("-") + FDateTime::Now().ToString(TEXT("%Y%m%d-%H%M%S-%s")) + TEXT(".png"));
    StillRequestedAt = FPlatformTime::Seconds();
    FScreenshotRequest::RequestScreenshot(StillPath, false, false);
}
void ALabPawn::ExportTrace()
{
    const FString Root = FPaths::ProjectSavedDir() / TEXT("Measurements");
    IFileManager::Get().MakeDirectory(*Root, true);
    FString Name = TEXT("Afterform-") + FDateTime::Now().ToString(TEXT("%Y%m%d-%H%M%S-%s")) + TEXT(".csv");
    if (SaveHistory(Root / Name))
        ShowNote(TEXT("CSV saved  /  Measurements"));
    else
        ShowNote(TEXT("Could not write measurements"));
}
void ALabPawn::TrialPair(float T)
{
    // Same camera, poses and settings with and without secondary motion. No contact applied.
    if (ViewFrame == 0 || ViewFrame == 6 * FPS)
    {
        int Index = ViewFrame == 0 ? 0 : 1;
        ChangeAvatar(Index);
        ProfilePreset(2);
        ChooseKit(Index ? 1 : 0);
        SetKnob(0, Index ? .63f : .74f);
        SetKnob(1, Index ? .72f : .41f);
        SetKnob(3, .68f);
        SetKnob(6, .30f);
        SetKnob(7, .32f);
        SetKnob(8, .19f);
        Shape = Profiles[Athlete];
        Act(13);
    }
    float Seconds = FMath::Fmod(T, 6.f);
    int K = ViewFrame % (6 * FPS);
    if (K == FMath::RoundToInt(FPS * 1.1f))
        Act(14);
    if (K == FMath::RoundToInt(FPS * 3.1f))
        Act(15);
    if (K == FMath::RoundToInt(FPS * 4.76f))
        Act(12);
    Orbit = 33.f + 29.f * FMath::Sin(Seconds * .95f);
    TargetZoom = Zoom = bPanel ? 1.06f : .993f;
    Pan = 0;
}
void ALabPawn::TrialSweep()
{
    // One projected click per trial. A bad hit counts as a failure, never an automatic retry.
    constexpr int Frames = 27;
    int N = ViewFrame / Frames, Frame = ViewFrame % Frames;
    if (N >= 180)
        return;
    int Who = (N / 45) % 2, Profile = N / 90, Region = (N / 5) % 9, Tool = 1 + N % 5;
    if (Frame == 0)
    {
        if (Who != Athlete)
            ChangeAvatar(Who);
        int Kit = (Region + Profile + Who) % 4;
        if (Kit != Kits[Athlete])
            ChooseKit(Kit);
        ProfilePreset(Profile ? 2 : 0);
        Shape = Profiles[Who];
        SelectHand(Tool);
        Force = .83f;
        const float Angles[] = {-15, 15, 0, -156, 156, -29, 29, -54, 54};
        Orbit = Angles[Region];
        Zoom = TargetZoom = 1.07;
        Pitch = 5.5f;
        Pan = 0;
        Preview = 0;
        TrialPeak = 0;
        TrialCorrect = false;
    }
    if (Frame == 4)
    {
        RefreshProxy();
        const auto& Surface = Contact[Athlete];
        const auto& Bind = Tissue->Bindings[Region];
        int J = AnchorIndices[Region];
        FVector Target = Body->GetComponentTransform().TransformPosition(
            JointPositions[J] + JointRotation[J].RotateVector(Bind.Offset));
        FMinimalViewInfo V;
        CalcCamera(0, V);
        double Best = -1.e6;
        FVector Desired = Target;
        for (int i = 0; i < Surface.Activity.Num(); ++i)
        {
            double W = Surface.Activity[i].Weights[Region];
            if (W < .5)
                continue;
            FVector P(Surface.Posed[i]);
            double Score = W * 12. - .019 * FVector::DistSquared(P, Target) - .52 * FVector::Dist(P, V.Location);
            if (Score > Best)
            {
                Best = Score;
                Desired = P;
            }
        }
        SweepPoint = ProjectPoint(Desired);
        Pointer(SweepPoint, true, true, false);
        TrialCorrect = Held.Valid() && Held.Region == Region;
        if (!TrialCorrect)
            UE_LOG(LogTemp, Warning, TEXT("AF trial wrong n=%d want=%d got=%d"), N, Region, Held.Region);
    }
    if (Frame > 4 && Frame <= 11)
    {
        FVector2D DragTo = SweepPoint
                           + (Tool == 3 || Tool == 4 ? FVector2D(38, -24) * FMath::Min(1., (Frame - 4) / 5.)
                                                     : FVector2D::ZeroVector);
        Pointer(DragTo, false, Frame < 11, false);
        TrialPeak = FMath::Max(TrialPeak, CurrentIndent);
    }
    if (Frame == Frames - 1)
    {
        if (!TrialCorrect || TrialPeak < .035f || bHolding || CurrentIndent > .15f)
        {
            ++SweepErrors;
            UE_LOG(LogTemp, Warning, TEXT("AF trial fail n=%d region=%d tool=%d peak=%.4f residue=%.4f"), N, Region,
                   Tool, TrialPeak, CurrentIndent);
        }
        ++ProfileChecks;
    }
}
