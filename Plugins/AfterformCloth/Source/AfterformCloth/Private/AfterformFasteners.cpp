#include "AfterformGarmentComponent.h"
#include "AFConvert.h"

void UAfterformGarmentComponent::RebaseCords()
{
    const int32 Last = FMath::Max(0, int32(Cloth.stitches.size()) - 1);
    Cords.reset(Cloth, Placket, unsigned(FMath::Clamp(TieRow, 0, Last)));
    LoopTravel = 0;
}
void UAfterformGarmentComponent::AdvanceCords(const af::Step& Step, const af::Point* BothTargets)
{
    if (!Cords.ready)
        return;
    Cords.advance(Cloth, Placket, Step, BothTargets);
    if (Cords.held >= 0)
        LoopTravel = Cords.travel;
}
bool UAfterformGarmentComponent::GetCordPoints(bool SideB, TArray<FVector>& PositionsCm) const
{
    PositionsCm.Reset();
    if (!Cords.ready || Cloth.seam.mode != af::Closure::Knot)
        return false;
    for (auto P : Cords.tails[SideB ? 1 : 0].p)
        PositionsCm.Add(af::vector(P));
    return true;
}
bool UAfterformGarmentComponent::HoldCordEnd(bool SideB, FVector WorldTarget)
{
    if (WorldTarget.ContainsNaN() || !Cords.hold(Cloth, Placket, SideB ? 1 : 0, af::point(WorldTarget)))
        return false;
    Grip = {};
    TearRow = -1;
    return true;
}
void UAfterformGarmentComponent::ReleaseCordEnd()
{
    Cords.release();
    LoopTravel = 0;
}
bool UAfterformGarmentComponent::MoveZipTo(FVector WorldPoint)
{
    if (Cloth.seam.mode != af::Closure::Slider || Cloth.stitches.size() < 2 || WorldPoint.ContainsNaN())
        return false;
    SetZipOpen(Placket.fraction(Cloth, af::point(WorldPoint)));
    return true;
}
bool UAfterformGarmentComponent::ZipLocation(FVector& WorldPoint) const
{
    WorldPoint = FVector::ZeroVector;
    if (Cloth.stitches.empty() || Cloth.seam.mode != af::Closure::Slider)
        return false;
    WorldPoint = af::vector(FastenerPoint());
    return true;
}
af::Point UAfterformGarmentComponent::FastenerPoint() const
{
    if (Cloth.stitches.empty())
        return {};
    if (Cloth.seam.mode == af::Closure::Knot)
    {
        const auto F = Placket.frame(Cloth, Cords.row);
        return F.at + F.normal * .58f;
    }
    const unsigned Last = unsigned(Cloth.stitches.size() - 1);
    const float Distance = Cloth.seam.aperture * Last;
    const unsigned A = unsigned(Distance), B = FMath::Min(Last, A + 1);
    auto Track = [&](unsigned Row)
    {
        const auto F = Placket.frame(Cloth, Row);
        // A separating slider remains attached to its own rail at the bottom.
        const float Free = af::ease((Cloth.seam.aperture - .94f) / .06f);
        return af::mix(F.at, Cloth.p[Cloth.stitches[Row].a], Free) + F.normal * .58f;
    };
    return af::mix(Track(A), Track(B), Distance - A);
}

// Three optional batched sections, no actor per tooth, stitch or rope point.
// A game supplying its own fasteners can leave FastenerMaterial unset.
void UAfterformGarmentComponent::PresentTrim()
{
    const int Rows = int(Cloth.stitches.size());
    if (!FastenerMaterial || !Rows)
    {
        if (bHadTrim)
        {
            for (int I = 2; I <= 4; ++I)
            {
                Surface->ClearMeshSection(I);
                Surface->SetMaterial(I, nullptr);
            }
            bHadTrim = false;
        }
        return;
    }
    bHadTrim = true;
    auto Set = [&](int Id, UMaterialInterface* Mat)
    {
        if (Surface->GetMaterial(Id) != Mat)
            Surface->SetMaterial(Id, Mat);
    };
    Set(2, TapeMaterial ? TapeMaterial.Get() : FastenerMaterial.Get());
    Set(3, FastenerMaterial);
    Set(4, CordMaterial ? CordMaterial.Get() : FastenerMaterial.Get());
    const bool Zip = Cloth.seam.mode == af::Closure::Slider, Tie = Cloth.seam.mode == af::Closure::Knot;
    const bool Lite = Quality == EAfterformQuality::Lite || Quality == EAfterformQuality::Dormant;
    auto Edge = [&](int Row, int Side)
    {
        const auto Pair = Cloth.stitches[Row];
        const auto Id = Side ? Pair.b : Pair.a;
        return af::vector(Cloth.p[Id] + Cloth.anchor[Id].normal * .25f);
    };
    // Avoid unbounded procedural geometry on imported ultra-dense seams.
    const int Stride = FMath::Max(1, FMath::DivideAndRoundUp(Rows, Lite ? 48 : 128));
    Trim.Clear();
    for (int Side : {0, 1})
        for (int I = 0; I < Rows - 1; I += Stride)
            Trim.Tube(Edge(I, Side), Edge(FMath::Min(I + Stride, Rows - 1), Side), .187, Lite ? 4 : 7);
    Trim.Flush(Surface, 2, true);
    Trim.Clear();
    const int Row = Tie ? int(Cords.row) : FMath::Min(Rows - 1, int(Cloth.seam.aperture * Rows));
    const auto F = Placket.frame(Cloth, Row);
    const auto N = af::vector(F.normal), Across = af::vector(F.across), Down = af::vector(F.along);
    const auto Latch = af::vector(FastenerPoint());
    const FVector Tab = Latch + N * .86 + Across * .22 + Down * 2.46;
    if (Zip)
    {
        const int Density = Lite ? 1 : 4;
        for (int I = 0; I < Rows - 1; I += Stride)
        {
            const auto Axis = Placket.frame(Cloth, I);
            for (int Side : {0, 1})
            {
                FVector A = Edge(I, Side), B = Edge(FMath::Min(I + Stride, Rows - 1), Side);
                for (int J = 0; J < Density; ++J)
                {
                    const FVector P =
                        FMath::Lerp(A, B, (J + .22 + Side * .4) / Density) + af::vector(Axis.normal) * .155;
                    const FVector Delta = af::vector(Axis.across) * .15;
                    Trim.Tube(P - Delta, P + Delta, .083, 5);
                }
            }
        }
        FVector P = Latch + N * .27;
        Trim.Bead(P, FVector(.48, .67, .87));
        for (double K : {-.45, .45})
            Trim.Tube(P + N * .1 + Across * K, Tab + Across * K, .156);
        Trim.Tube(Tab - Across * .52, Tab + Across * .52, .22);
    }
    else if (Tie)
    {
        for (int Side : {0, 1})
        {
            auto& Tail = Cords.tails[Side];
            const FVector Tip = af::vector(Tail.end());
            Trim.Bead(af::vector(Tail.p[0]), FVector(.53, .65, .61));
            Trim.Tube(Tip, Tip + (Tip - af::vector(Tail.p[af::Cord::Count - 2])).GetSafeNormal() * 1.41, .26);
        }
    }
    else
    {
        for (int I = 0; I < Rows; I += Stride)
        {
            const auto B = Placket.frame(Cloth, I);
            const FVector Normal = af::vector(B.normal), Span = af::vector(B.across), Tangent = af::vector(B.along);
            const auto A = Edge(I, 0), Z = Edge(I, 1);
            if (Cloth.seam.closed(I))
                Trim.Tube(A + Normal * .07 - Span * .5 - Tangent * .23,
                          Z + Normal * .07 + Span * .5 + Tangent * .23, .127, 5);
            else
                for (int Side : {0, 1})
                {
                    FVector P = Side ? Z : A;
                    Trim.Tube(P,
                              P + Normal * .51 + Span * (Side ? -.78 : .78)
                                  + Tangent * (.32 + .42 * FMath::Sin(1.7 * I)),
                              .076, 4, FColor::White, .026);
                }
        }
    }
    Trim.Flush(Surface, 3, Zip || Tie);
    Trim.Clear();
    if (Tie)
    {
        for (int Side : {0, 1})
        {
            const auto& P = Cords.tails[Side].p;
            TArray<FVector, TInlineAllocator<af::Cord::Count>> Points;
            for (auto Q : P)
                Points.Add(af::vector(Q));
            Trim.Strand(Points, .212, Lite ? 5 : 8);
            if (Cloth.seam.engaged())
            {
                const double Slack = FMath::Clamp(1. - LoopTravel / FMath::Max(.5f, Cloth.seam.releaseCm), .01, 1.);
                TArray<FVector, TInlineAllocator<23>> Loop;
                for (int J = 0; J <= 22; ++J)
                {
                    double T = J * 2. * UE_DOUBLE_PI / 22.;
                    Loop.Add(Latch + N * (.63 + .32 * FMath::Sin(T))
                             + Across * ((Side ? 1. : -1.) * (1. - FMath::Cos(T)) * 3.5 * Slack)
                             - Down * (Slack * (1.68 * FMath::Sin(T) + .4 * FMath::Cos(T))));
                }
                Trim.Strand(Loop, .195, 6);
            }
        }
        if (Cloth.seam.engaged())
            Trim.Bead(Latch + N * .39, FVector(.66, .93, .8));
    }
    else if (Zip)
    {
        const FVector Tip = Tab + N * .12 + Down * 2.22;
        Trim.Tube(Tab, Tip, .24);
        Trim.Bead(Tip, FVector(.32, .44, .47));
    }
    else if (MarkedStitch >= 0 && MarkedStitch < Rows)
    {
        for (int Side : {0, 1})
        {
            FVector P = Edge(MarkedStitch, Side) + N * .54;
            Trim.Bead(P, FVector(.62, 1., .72));
            Trim.Tube(P, P + N + Across * (Side ? 2.45 : -2.45), .44, 7);
        }
    }
    Trim.Flush(Surface, 4, Zip || Tie);
}
