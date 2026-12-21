#include "ShoalStudy.h"
#include "ShoalSheet.h"
#include "ProceduralMeshComponent.h"

namespace
{
using station::Crown;
FVector ToUE(af::Point P)
{
    return FVector(P.x, P.y, P.z);
}
} // namespace

void FShoalStudy::PrepareSpray()
{
    // Fixed topology. No mesh/texture allocation when a contact occurs or every time a droplet lands.
    const int RimFacets = Crown::slices(DrawingLevel()), Bands = Crown::bands(DrawingLevel());
    const int BeadVertices = 4 * station::Spindrift::capacity(Quality);
    const int BufferSize = BeadVertices + (RimFacets + 1) * (Bands + 1);
    DropletPositions.Init(FVector::ZeroVector, BufferSize);
    DropletColors.Init(FColor(0, 0, 0, 0), BufferSize);
    TArray<FVector2D> UV;
    TArray<int32> I;
    UV.Reserve(BufferSize);
    for (int K = 0; K < BeadVertices; K += 4)
    {
        I.Append({K, K + 1, K + 2, K + 2, K + 1, K + 3});
        UV.Append({FVector2D(0, 0), FVector2D(1, 0), FVector2D(0, 1), FVector2D(1, 1)});
    }
    for (int J = 0; J <= RimFacets; ++J)
    {
        for (int B = 0; B <= Bands; ++B)
        {
            int K = BeadVertices + J * (Bands + 1) + B;
            if (J < RimFacets && B < Bands)
            {
                int N = K + Bands + 1;
                I.Append({K, K + 1, N, N, K + 1, N + 1});
            }
            UV.Emplace(double(J) / RimFacets, double(B) / Bands);
        }
    }
    // Give the translucent vertex factory a zero-opacity quad during load. A hidden component
    // does not submit its first draw until the first splash, which can miss a cold pipeline.
    // This is geometry only: no particles, impulses, clock reads from the renderer or dummy splash.
    const auto Camera = Lens();
    const FVector Mid = 100. * ToUE(Camera.eye + Camera.forward * .34f);
    const FVector Side = ToUE(Camera.right) * .4, Up = ToUE(Camera.up) * .4;
    DropletPositions[0] = Mid - Side - Up;
    DropletPositions[1] = Mid + Side - Up;
    DropletPositions[2] = Mid - Side + Up;
    DropletPositions[3] = Mid + Side + Up;
    Beads->CreateMeshSection(0, DropletPositions, I, {}, UV, DropletColors, {}, false);
    WarmSpray = 12;
}

void FShoalStudy::DrawSpray(const station::Lens& Viewport)
{
    const double Age = Curtain.age(Site.elapsed());
    const bool bCrown = Curtain.active(Site.elapsed());
    if (!bCrown && !Plume.count())
    {
        if (WarmSpray > 0)
            --WarmSpray;
        else if (Beads->IsMeshSectionVisible(0))
            Beads->SetMeshSectionVisible(0, false);
        return;
    }
    WarmSpray = 0;
    const FVector Right = ToUE(Viewport.right), Up = ToUE(Viewport.up);
    for (int I = 0; I < Plume.count(); ++I)
    {
        const auto& Drop = Plume[I];
        FVector P = ToUE(Drop.position), V = ToUE(Drop.velocity);
        FVector2D Axis(V.Dot(Right), V.Dot(Up));
        if (!Axis.Normalize())
            Axis = FVector2D(0, 1);
        double Radius = .405 * Drop.diameterCm;
        FVector Along = (Axis.X * Right + Axis.Y * Up) * (Radius + V.Size() * .002);
        FVector Cross = (Axis.Y * Right - Axis.X * Up) * Radius;
        const int K = 4 * I;
        DropletPositions[K] = P - Along - Cross;
        DropletPositions[K + 1] = P - Along + Cross;
        DropletPositions[K + 2] = P + Along - Cross;
        DropletPositions[K + 3] = P + Along + Cross;
        // Do not key lighting by the slot: an expired particle can be swapped with a live one.
        double Highlight = .53 + .46 * FMath::Sin(19.2 * Drop.diameterCm + V.Z * .011 + V.X * .025);
        double Opacity = FMath::Clamp(.44 + .59 * Radius, 0., 1.);
        const FColor State(uint8(255 * Opacity), uint8(Highlight * 250), 0, 255);
        for (int J = 0; J < 4; ++J)
            DropletColors[K + J] = State;
    }
    const int BeadVertices = 4 * station::Spindrift::capacity(Quality);
    for (int I = 4 * Plume.count(); I < (bCrown ? BeadVertices : DropletPositions.Num()); ++I)
    {
        DropletPositions[I] = FVector::ZeroVector;
        DropletColors[I] = FColor(0, 0, 0, 0);
    }
    if (bCrown)
    {
        const int RimFacets = Crown::slices(DrawingLevel()), Bands = Crown::bands(DrawingLevel());
        for (int J = 0; J <= RimFacets; ++J)
        {
            const auto Wall = Crown::section(J, RimFacets, float(Age), Curtain.phase);
            const FVector Radial(Wall.dx, Wall.dy, 0.);
            const FVector Tangent(-Wall.dy, Wall.dx, 0.);
            const FVector Root = CrownOrigin + Radial * Wall.base;
            const float X = Root.X * .01f, Y = Root.Y * .01f;
            const auto Ground = Site.water(X, Y);
            const double Level = Ground.hasSurface() ? Ground.surface.z + Site.wake(X, Y).heightCm : CrownOrigin.Z;
            const double Top = CrownOrigin.Z + Wall.rise;
            const double Visible = Ground.hasSurface() ? FMath::Clamp((Top - Level) * .27, 0., 1.) : 0.;
            for (int B = 0; B <= Bands; ++B)
            {
                const int K = BeadVertices + J * (Bands + 1) + B;
                const auto Stripe = Wall.at(float(B) / Bands);
                FVector V = CrownOrigin + Radial * Stripe.r + Tangent * Stripe.cross;
                V.Z = FMath::Lerp(Level - 1.25, Top, double(Stripe.t));
                DropletPositions[K] = V;
                DropletColors[K] = FColor(uint8(255 * Stripe.alpha * Visible), uint8(255 * Stripe.light), 255, 255);
            }
        }
    }
    Beads->UpdateMeshSection(0, DropletPositions, {}, {}, DropletColors, {});
    if (!Beads->IsMeshSectionVisible(0))
        Beads->SetMeshSectionVisible(0, true);
}
