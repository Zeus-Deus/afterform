#include "ShoreLab.h"
#include "ShorePool.h"
#include "Camera/CameraTypes.h"
#include "Components/SkeletalMeshComponent.h"

void FShoreLab::Trim()
{
    // Fastener geometry is supplied by AfterformCloth, including for exported garments.
    Mesh.Clear();
    if (bShowFingers)
    {
        FVector Centre = FVector::ZeroVector;
        for (const auto& C : Fingers.tips)
            Centre += af::vector(C.a) / 5.;
        for (const auto& C : Fingers.tips)
        {
            FVector A = af::vector(C.a), B = af::vector(C.b);
            Mesh.Bead(A, FVector(C.radius, C.radius, C.radius), FColor::White, 12, 8);
            Mesh.Tube(A, B + FVector(1.4, 0, 0), C.radius * .78, 9);
        }
        Mesh.Flush(Hand, 0, true);
        Mesh.Clear();
        for (const auto& C : Fingers.tips)
        {
            FVector A = af::vector(C.b) + FVector(1.3, 0, 0), B = Centre + FVector(9, 0, 2) + (A - Centre) * .65;
            Mesh.Tube(A, B, .53, 9);
            Mesh.Tube(B, Centre + FVector(13, 0, 1), .51, 9);
            Mesh.Bead(B, FVector(.67));
        }
        Mesh.Bead(Centre + FVector(13, 0, 1), FVector(3.21, 4.4, 2.1));
    }
    Mesh.Flush(Hand, 1, true);
    Hand->SetVisibility(bShowFingers);
}
void FShoreLab::Ribbons()
{
    Locks->SetVisibility(bLong);
    if (!bLong)
        return;
    auto& B = Tail->Bundle;
    if (B.p.empty())
        return;
    unsigned Count = unsigned(B.p.size()) / B.stride;
    Mesh.Clear();
    if (!bDebug)
    {
        const int Density = Level == 1 ? 4 : Level == 2 ? 6 : 9;
        const int Segments = Level == 1 ? 12 : Level == 2 ? 19 : 28;
        auto Radius = 1. - .24 * HairFilm.moisture;
        for (unsigned J = 0; J < Count; ++J)
        {
            for (int L = 0; L < Density; ++L)
            {
                // Interior ribbons cover the volume; narrow, varying flyaways catch the light.
                double A = 2.39996323 * (J * Density + L), Twist = .9 * FMath::Cos(1.3 * A);
                int Seed = J * Density + L;
                double Root = Radius * (L == 0 ? .71 : (L < 4 ? .397 : .085 + .087 * (Seed % 4) / 4.));
                if (Level == 1)
                    Root *= 1.83;
                FColor Tint(61 + (Seed * 47) % 132, 0, 0, 255);
                // Two crossing cards form one coherent lock, sharing a tip even when
                // viewed edge-on. The finer breakup fibres finish inside that lock.
                const bool CoreLock = L < 2;
                const double Reach = .924 + .071 * FMath::Cos(J * 2.741 + .4);
                double End = CoreLock ? Reach : Reach * (.835 + .063 * FMath::Cos(Seed * 1.737));
                for (int K = 0; K <= Segments; ++K)
                {
                    double t = double(K) / Segments;
                    float S = float(End * t);
                    FVector P = af::vector(B.curve(J, S));
                    FVector Direction = af::vector(B.curve(J, S + .012f) - B.curve(J, S - .012f)).GetSafeNormal();
                    const double AxisAngle = CoreLock ? J * 2.39996323 : A;
                    double Phi = AxisAngle + (CoreLock ? .46 : Twist) * t + .31 * FMath::Sin(t * 8. + AxisAngle);
                    if (L == 1)
                        Phi += UE_DOUBLE_PI * .5;
                    FVector Span =
                        FVector::VectorPlaneProject(FVector(FMath::Cos(Phi), FMath::Sin(Phi), 0), Direction)
                            .GetSafeNormal();
                    FVector Face = FVector::CrossProduct(Span, Direction).GetSafeNormal();
                    P += Face
                         * (!CoreLock ? Radius * (.28 + (.26 + .27 * FMath::Sin(Seed * 13.8)) * t)
                                    * FMath::Sin(3. * t + A * 2)
                              : 0.);
                    // A cubic ease to zero leaves the last several centimetres below
                    // one pixel. End each card in a short linear point instead.
                    double Tip = FMath::Max(0., (t - .65) / .35);
                    double WidthAt = Root * (1.05 - .25 * t) * (1. - .985 * Tip * (.60 + .40 * Tip));
                    // Narrow the bundle inside its elastic, not the free tips.
                    WidthAt *= .30 + .70 * af::ease(float(t / .23));
                    int Id = Mesh.Vertex(P - Span * WidthAt, Face, {0, t}, Tint, Span);
                    Mesh.Vertex(P + Span * WidthAt, Face, {1, t}, Tint, Span);
                    if (K)
                        // Unreal faces use (C - A) x (B - A). Keep each ribbon's front normal
                        // aligned with its winding on both sides, even around the falling tips.
                        Mesh.Quad(Id - 2, Id, Id + 1, Id - 1);
                }
            }
        }
    }
    Mesh.Flush(Locks, 0, true);
    Mesh.Clear();
    FVector Tie = FVector::ZeroVector;
    for (unsigned J = 0; J < Count; ++J)
        Tie += af::vector(B.p[J * B.stride]) / Count;
    auto Axis = FVector(Bones[5].TransformVectorNoScale(FVector3f(0, -.55, -.84))).GetSafeNormal();
    const FVector LoopU = FVector(Bones[5].TransformVectorNoScale(FVector3f(1, 0, 0))).GetSafeNormal();
    const FVector LoopV = FVector::CrossProduct(Axis, LoopU).GetSafeNormal();
    Mesh.Tube(Tie - Axis * .70, Tie + Axis * .55, 1.65, 24, FColor::White, 1.54);
    Mesh.Bead(Tie - Axis * .51, FVector(1.62, 1.59, 1.08), FColor::White, 18, 8);
    Mesh.Flush(Locks, 1, true);
    Mesh.Clear();
    if (bDebug)
    {
        for (unsigned J = 0; J < Count; ++J)
            for (unsigned K = 1; K < B.stride; ++K)
            {
                FVector P = af::vector(B.p[J * B.stride + K]);
                Mesh.Tube(af::vector(B.p[J * B.stride + K - 1]), P, .088, 6);
                Mesh.Bead(P, FVector(.132), FColor::White, 5, 4);
            }
    }
    else
    {
        FVector Offset = Axis * .27;
        for (int I = 0; I < 14; I++)
        {
            auto Loop = [&](double A)
            { return Tie + Offset + LoopU * (1.58 * FMath::Cos(A)) + LoopV * (1.58 * FMath::Sin(A)); };
            Mesh.Tube(Loop(I * UE_DOUBLE_PI / 14), Loop((I + 1) * UE_DOUBLE_PI / 14), .12, 6);
        }
    }
    Mesh.Flush(Locks, 2, true);
}
void FShoreLab::FrameCamera(FMinimalViewInfo& V, float Aspect) const
{
    if (Hall && Mode == Exit)
    {
        Hall->Camera(V, Aspect);
        return;
    }
    const auto& L = Lab;
    double Head = L.Athlete ? 172. : 158.;
    double Size = L.Athlete ? 1.09 : 1.;
    double A = Mode == Swing ? 147. : Mode == Pressure ? -63. : Mode == Fitting ? 14. : 23.;
    double Pitch = Mode == Fitting ? 3.7 : 8., Height = Mode == Swing      ? Head - 9.
                                                        : Mode == Fitting  ? 117. * Size
                                                        : Mode == Pressure ? 107. * Size
                                                                           : 88. * Size;
    double Span = Mode == Swing ? 65. : Mode == Pressure ? 47. : Mode == Fitting ? 110. * Size : 208. * Size;
    if (bArtist && Mode == Fitting)
    {
        Height = 124.;
        Span = 105.;
    }
    if (Lens == 1)
    {
        A = 0;
        Span = 205 * Size;
        Height = 87 * Size;
    }
    if (Lens == 2)
    {
        A = 68;
        Span = 108 * Size;
        Height = 119. * Size;
    }
    if (Lens == 3)
    {
        A = 176;
        Span = 90 * Size;
        Height = Head - 18;
    }
    if (Lens == 4)
    {
        A = 4.;
        Span = 81 * Size;
        Height = 113 * Size;
    }
    if (Lens == 5)
    {
        A = 18.;
        Span = 46 * Size;
        Height = Head + 1.;
    }
    Span *= CameraZoom;
    A += Angle;
    Pitch = FMath::Clamp(Pitch + Elevation, -12., 65.);
    FVector Aim = L.At + FVector(Mode == Fitting ? 3. : Mode == Pressure ? 13. : 0., 0., Height);
    FVector Offset = FRotator(Pitch, A, 0).Vector();
    if (L.bPanel)
        Aim += FRotationMatrix(FRotator(0, A + 180, 0)).GetUnitAxis(EAxis::Y) * (-.021 * Aspect * Span);
    V.Location = Aim + Offset * (Span / .403);
    V.Rotation = (Aim - V.Location).Rotation();
    V.FOV = 2 * FMath::RadiansToDegrees(FMath::Atan(.2015 * Aspect));
    auto& PP = V.PostProcessSettings;
    PP.DepthOfFieldFocalDistance = FVector::Distance(Aim, V.Location) - 3;
    PP.DepthOfFieldFstop = 3.3f;
    PP.VignetteIntensity = .24f;
    PP.BloomIntensity = .1f;
}
