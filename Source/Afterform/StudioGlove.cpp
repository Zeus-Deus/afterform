#include "LabPawn.h"
#include "Camera/CameraTypes.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"

bool ALabPawn::GloveReady() const
{
    return Glove && Glove->GetSkeletalMeshAsset() != nullptr;
}

void ALabPawn::DrawGlove()
{
    using Tool = afterform::LocalContact;
    // Only read the solved hit. All pointer modes, including the small 2D hand,
    // share the exact same triangle, integrated loads and recorded commands.
    const bool Pulse = HandMode == Tool::Tap || HandMode == Tool::Slap || HandMode == Tool::Punch;
    const bool Live = Held.Valid() && (bHolding || (Pulse && ContactAge < .245));
    const FSurfaceHit& Hit = Live ? Held : Hovered;
    const bool Visible = bDisplayGlove && !bClearSight && GloveReady() && HasHand() && StillPath.IsEmpty()
                         && !bNoPanel && (Live || (bShowHand && bPalmOver)) && Hit.Valid();
    if (bGloveVisible != Visible)
    {
        bGloveVisible = Visible;
        Glove->SetVisibility(Visible);
    }
    if (!Visible)
        return;
    if (bCapture && ViewFrame >= 0)
    {
        ++GloveFrames;
        GloveTools |= 1u << (HandMode - 1);
    }

    FMinimalViewInfo V;
    CalcCamera(0, V);
    const FRotationMatrix View(V.Rotation);
    const FVector Right = View.GetUnitAxis(EAxis::Y), Up = View.GetUnitAxis(EAxis::Z);
    const FVector Touch = Hit.Point + (Live ? Pressure : FVector::ZeroVector);
    const FVector Toward = (Touch - V.Location).GetSafeNormal();
    // Use a real, lit mesh in the world. The wrist follows the screen diagonal
    // but inclines toward the surface, and rolls through a short swept gesture.
    // Bound the apparent size in close-up so that the indentation remains legible.
    const double FocalPx = .5 * ScreenWidth / FMath::Tan(FMath::DegreesToRadians(.5 * V.FOV));
    const double PxPerCm = FocalPx / FMath::Max(8., (Touch - V.Location).Dot(V.Rotation.Vector())) / ControlScale;
    const double Scale = FMath::Clamp(4.8 / PxPerCm, .095, .92);
    const double Age = Live ? ContactAge : 1.;
    const double Reach = Pulse  ? FMath::SmoothStep(.0, .040, Age) * (1. - FMath::SmoothStep(.070, .206, Age))
                         : Live ? FMath::SmoothStep(0., .078, Age)
                                : 0.;
    const bool Grip = HandMode == Tool::Grab, Fist = HandMode == Tool::Punch;
    const bool Open = HandMode == Tool::Slap || HandMode == Tool::Press;
    const double Sweep = Live && HandMode == Tool::Slap ? FMath::Sin(PI * FMath::Clamp(Age / .23, 0., 1.)) : 0.;
    const double Roll = FMath::DegreesToRadians((Fist ? 49. : Grip ? 44. : 38.) + 31. * Sweep);
    const double Tilt = FMath::DegreesToRadians((Fist ? 47. : Grip ? 22. : Open ? 16. : 37.) + 6. * Reach);
    const FVector In = (Toward * .815 - Hit.Normal * .185).GetSafeNormal();
    const FVector Diagonal = Up * FMath::Cos(Roll) - Right * FMath::Sin(Roll);
    const FVector Across = FVector::CrossProduct(Diagonal, In).GetSafeNormal();
    const FVector Length = FVector::CrossProduct(In, Across) * FMath::Cos(Tilt) + In * FMath::Sin(Tilt);
    const FQuat Rotation = FRotationMatrix::MakeFromXZ(Across, Length).ToQuat();
    // FBX coordinates: X across the knuckles, +Y toward the glove back, +Z
    // along the fingers. These five support points come from the posed shell.
    const FVector Point(-3.10, -.61, 19.42), Palm(1.34, -.91, 19.44), Knuckle(-.97, -5.35, 11.96);
    const FVector Rest(1.02, -3.2, 18.72), Pinch(1.22, -5.31, 12.12);
    const FVector Support = Fist ? Knuckle : Open ? Palm : Grip ? FMath::Lerp(Rest, Pinch, Reach) : Point;
    const FVector Retreat = (Right * 2.45 - Up * 1.72) * (1. - Reach) - Right * (1.5 * Sweep);
    const FVector Tip = Touch + (Retreat - Toward * (.78 + (Fist ? 7.6 : 4.8) * (1. - Reach))) * Scale;
    Glove->SetWorldTransform(FTransform(Rotation, Tip - Rotation.RotateVector(Support * Scale), FVector(Scale)));
    Glove->SetMorphTarget(TEXT("Point"), HandMode == Tool::Tap ? 1.f : 0.f);
    Glove->SetMorphTarget(TEXT("Spread"), Open ? 1.f : 0.f);
    Glove->SetMorphTarget(TEXT("Clasp"), Grip ? float(Reach) : 0.f);
    Glove->SetMorphTarget(TEXT("Fist"), Fist ? 1.f : 0.f);
}
