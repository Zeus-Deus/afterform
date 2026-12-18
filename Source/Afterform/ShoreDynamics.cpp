#include "ShoreLab.h"
#include "AFPads.h"
#include "AFSeamTool.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Components/SkeletalMeshComponent.h"

float FShoreLab::Progress() const
{
    return ActionTime >= 0 ? ActionTime : (bDemo ? Seconds : -1.f);
}
void FShoreLab::FixedCue(float Dt)
{
    if (ActionTime >= 0)
        ActionTime += Dt;
    float t = Progress();
    if (t < 0 || bDrag || !Enabled(af::Touch))
        return;
    // These are tool targets, not resulting displacements. The solver is unchanged
    // between a mouse gesture and a repeatable camera take.
    if (Mode != Pressure && (ActionTime >= 0 || Mode == Fitting))
    {
        if (Fastening == 0)
        {
            Zipper = af::ease((t - .55f) / 1.82f) - af::ease((t - 5.22f) / 1.85f);
        }
        if (Fastening == 1)
            Extension = 20.f * af::ease((t - .58f) / 1.31f) * af::ease((2.38f - t) / .52f);
        if (Fastening == 2)
            Extension = 8.5f * af::ease((t - .58f) / .55f) * af::ease((3.9f - t) / .28f);
        Grip = af::ease((t - 2.67f) / .7f) * af::ease((4.63f - t) / .45f);
    }
    if (Mode == Pressure)
        PressureDepth = 6.75f * af::ease((t - .55f) / .78f) * af::ease((3.24f - t) / .61f);
}
void FShoreLab::Dress(af::Quality Q, float Dt, bool Active)
{
    using namespace af;
    auto& W = Garment->Cloth;
    const auto& Pattern = Garment->Source();
    for (int32 I = 0; I < ClothPose.Num(); ++I)
        ClothPose[I] = Bones[PatternBones[I]];
    Garment->Pose(ClothPose);
    const bool WetEnabled = Enabled(af::Water);
    const bool ContactEnabled = Enabled(af::Touch);
    const auto Kind = bTechnical ? Material::Shell : Material::Cotton;
    FabricBath Bath;
    Bath.kind = Kind;
    Bath.enabled = WetEnabled;
    Bath.waterline = Mode == Exit ? WaterZ : -100000.f;
    Bath.soaked = WetEnabled && bWet && Mode != Exit;
    Bath.airSpeed = bWind ? 180.f : 0.f;
    const float Clock = Seconds;
    Damp = 0;
    Immersion = 0;
    Force = 0;
    Step S;
    S.quality = Q;
    S.dt = Dt;
    S.contacts = BodyShapes;
    S.follow = bTechnical ? 138 : 106;
    S.bend = bTechnical ? .23f : .142f;
    S.drag = bTechnical ? 7.1f : 9.55f;
    S.stretch = .92f;
    S.clearance = .18f;
    S.thickness = .62f;
    const float Breeze = bWind ? 1.f : 0;
    S.wind = {32.f * Breeze, (302.f + 142.f * FMath::Sin(Clock * 5.4f)) * Breeze, 165.f * Breeze};
    Point Offsets[9]{};
    for (int K = 0; K < 9; ++K)
    {
        int J = Lab.Library[Lab.Athlete].Index(Lab.Tissue->Bindings[K].Bone);
        Offsets[K] = point(FVector(Bones[J].TransformVectorNoScale(FVector3f(Lab.Tissue->GetOffset(K)))));
    }
    if (Active && ContactEnabled)
    {
        W.seam.setSlider(Zipper);
        W.seam.strength = 3.35f;
        if (Fastening == 1)
        {
            if (bDrag && Driver == 3 && TailSide >= 0)
            {
                Garment->HoldCordEnd(TailSide != 0, af::vector(Goal));
                Garment->Cords.load(W, Garment->Placket, S);
                Extension = Garment->Cords.travel;
            }
            else
                Garment->PullTie(Extension);
        }
        if (Mode == Pressure)
        {
            // Approach, slide across the abdomen, withdraw. Occupancy of the five
            // pads, not an additional direct impulse, transfers force to the body.
            float R = FMath::Clamp(Seconds - 1.3f, 0.f, 1.35f);
            Point Spot =
                point(AtJoint(2))
                + Point{24.5f - PressureDepth, -7.3f + 6.6f * ease(R / 1.35f), 6.1f + .39f * PressureDepth};
            if (bDrag && Driver == 4)
                Spot = Goal;
            Thumb = Spot;
            Fingers.fan(Spot, {1, 0, 0}, {0, -.71f, .71f}, 1.f);
            bShowFingers = true;
            for (unsigned I = 0; I < Fingers.tips.count; ++I)
                Fingers.tips.shapes[I].radius *= 1.33f;
            SphereTests += Fingers.tips.count;
        }
        else
            bShowFingers = false;
        S.grab = Garment->Grip;
    }
    else
        bShowFingers = false;
    for (int K = 0; K < EaseOpen.Num(); ++K)
    {
        float Target = Active && !W.seam.closed(K) ? 1.f : 0.f;
        EaseOpen[K] = bReset ? 0.f : FMath::FInterpConstantTo(EaseOpen[K], Target, Dt, 2.1f);
    }
    // The sample pattern encodes correspondence to a deforming body plane. The
    // skirt stays independent: wet adhesion changes a force, not the pose itself.
    for (unsigned Id = 0; Id < W.p.size(); ++Id)
    {
        const auto& V = Pattern.vertices[Id];
        auto& N = W.anchor[Id];
        const float u = std::min(V.u, 1 - V.u), lower = sat(V.v);
        if (N.region >= 0 && N.region < 9)
        {
            float influence = bArtist ? 1.f
                                      : ease((.22f - u) / .15f)
                                            * (N.region == 2 ? ease((.8f - lower) / .13f) : ease(lower / .19f));
            Point offset = Offsets[N.region] * influence;
            N.guide += offset;
            N.skin += offset;
        }
        // Preserve room for the rendered skin above the decimated contact surface,
        // even at a partially unfastened placket. Never move the body plane to open a vest.
        if (!bArtist)
            N.skin += N.normal * (.32f * V.gap + .15f);
        N.leash = V.leash;
        N.pin = V.pin;
        if (Active && !bArtist)
        {
            const float edge = 1 - ease(u / .225f);
            const float sign = V.u > .5f ? 1.f : -1.f;
            // Tension at a released selvage: gravity, curvature and a small rest
            // bias for the folded-back placket. Stitches still dictate actual gap.
            int row =
                FMath::Clamp(FMath::RoundToInt(lower * (W.stitches.size() - 1)), 0, int(W.stitches.size()) - 1);
            bool opened = EaseOpen[row] > 0;
            if (opened && edge > 0)
            {
                float give = (1 - N.pin) * edge * ease(EaseOpen[row]);
                N.guide.y += sign * give * (6.75f + 1.3f * lower);
                N.guide.x += give * (2.5f + 1.5f * FMath::Sin(lower * 16));
                N.leash += give * 1.6f;
            }
        }
        Bath.coat(N, Film[Id], bReset ? N.guide.z : W.p[Id].z, Dt);
        Damp += N.wet;
        Immersion += N.immersed;
        if (!Active)
        {
            W.p[Id] = N.guide;
            W.velocity[Id] = {};
            W.previousGuide[Id] = N.guide;
        }
    }
    Damp /= float(Film.size());
    Immersion /= float(Film.size());
    if (bReset || bPreviousActive != Active)
    {
        W.snap();
        bPreviousActive = Active;
    }
    if (!Active)
    {
        W.reaction = {};
        W.pads.clear();
        PadDepth = PressAt = 0;
        Crack = -1;
    }
    if (Active && ContactEnabled)
    {
        if (Mode == Pressure)
        {
            // Locate each contact against the cloth target. The garment's actual
            // constraint reactions are the only path into the next tissue step.
            af::PadField Field;
            Field.paint(W, Fingers.tips, {1, 0, 0}, 4.75f);
            PressAt = Field.maximum;
            float Compliance = Enabled(af::Tissue) && bFeedback ? 1.f : 0;
            PadDepth = FMath::Lerp(PadDepth, af::sat(float(Loads[2].Size()) / 860.f) * Compliance * 2.35f,
                                   1.f - FMath::Exp(-22 * Dt));
            for (auto& Node : W.anchor)
            {
                auto D = Node.skin - Thumb;
                D.x = 0;
                float r = D.sq();
                if (r < 115 && Node.normal.x > .22f)
                {
                    Node.skin.x -= PadDepth * af::ease(1 - r / 115.f);
                    Node.skin.x += .6f * PadDepth * af::pressureKernel(r, 9.5f);
                    Node.guide.x += .55f * PadDepth * af::pressureKernel(r, 10.6f);
                }
            }
        }
        else
        {
            W.pads.clear();
            PadDepth = PressAt = 0;
        }
        Crack = -1;
        if (Fastening == 2 && Extension > .01f)
        {
            // Drive the crack only through the two grippers. The strain threshold
            // and accumulated overload decide when each stitch can no longer hold.
            int I = FMath::Clamp(FMath::RoundToInt(sat(ActionStart) * (W.stitches.size() - 1)), 0,
                                 int(W.stitches.size()) - 1);
            const auto Axis = bArtist ? Garment->Placket.frame(W, I).across : Point{0, 1, 0};
            Crack = af::pullApart(W, unsigned(I), Axis, Extension * .96f, S, .45f);
        }
        else if (Grip > .001f && !bDrag)
        {
            int Id = int(W.stitches.back().a) + (bArtist ? 0 : 3);
            if (Id >= int(W.anchor.size()))
                Id = int(W.stitches.back().a);
            Point Offset{10.f, -2.f + 2.6f * FMath::Sin(Clock * 4.6f), 7.4f};
            S.grab = {Id, W.anchor[Id].guide + Offset * Grip, Grip};
        }
    }
    if (Active && bArtist)
        Garment->Placket.relax(W, S, 6.35f);
    if (Active)
        W.advance(S);
    for (int K = 0; K < Loads.Num(); ++K)
    {
        FVector Want = FVector::ZeroVector;
        if (bFeedback && Active && Enabled(af::Tissue))
        {
            auto Sum = af::vector(W.reaction[K]);
            Want = (Sum * (Mode == Pressure && K == 2 ? 132. : 42.)).GetClampedToMaxSize(1540.);
        }
        Loads[K] = FMath::Lerp(Loads[K], Want, 1. - FMath::Exp(-38. * Dt));
        Force = FMath::Max(Force, float(Loads[K].Size()));
    }
    if (Force > .01f)
        ++FeedCount;
    Garment->MarkedStitch = Crack;
    if (Fastening == 1)
    {
        if (bReset || !Active)
            Garment->RebaseCords();
        if (Active)
        {
            Step Draw = S;
            Draw.contacts.add({point(AtJoint(2)) + Point{7, 0, 3}, point(AtJoint(3)) + Point{7, 0, 13}, 14.6f});
            const auto Axis = Garment->Placket.frame(W, Garment->Cords.row);
            Point Targets[2];
            for (int Side = 0; Side < 2; ++Side)
            {
                const Point Start = Garment->Cords.eyelet(W, Axis, Side);
                Targets[Side] = Start + Axis.normal * 2.1f
                                + Axis.across * ((Side ? 1.f : -1.f) * std::min(20.f, Extension))
                                + Axis.along * std::max(0.f, 13.f - Extension * .76f);
            }
            Garment->AdvanceCords(Draw, Extension > .15f ? Targets : nullptr);
        }
    }
    LatchPoint = Garment->FastenerPoint();
    Opening = 0;
    Hem = 0;
    for (auto PairAt : W.stitches)
        Opening = FMath::Max(Opening, (W.p[PairAt.a] - W.p[PairAt.b]).norm());
    for (size_t Id = 0; Id < W.p.size(); ++Id)
        if (bArtist ? Pattern.vertices[Id].rest.z < HemThreshold : Pattern.vertices[Id].v > .99f)
            Hem = FMath::Max(Hem, (W.p[Id] - W.anchor[Id].guide).norm());
}
void FShoreLab::ResetHair()
{
    int Count = af::profile(Tier()).strands;
    if (Count == 0)
        Count = 4;
    constexpr int Steps = 13;
    Styled.Reset();
    std::vector<af::Point> Points;
    for (int J = 0; J < Count; ++J)
    {
        float AngleAt = J * 2.39996323f;
        float U = FMath::Cos(AngleAt) * FMath::Sqrt((.5f + J) / Count),
              V = FMath::Sin(AngleAt) * FMath::Sqrt((.5f + J) / Count);
        for (int K = 0; K < Steps; ++K)
        {
            float T = float(K) / (Steps - 1), Spill = af::ease((T - .1f) / .5f);
            // Gather against the back of the cranium instead of extending the old rigid tail.
            // V is in the tilted cross-section through the cloth elastic, not on a flat XY disc.
            const float Cross = 1.08f * V;
            af::Point P{(1.12f + 2.10f * Spill) * U + .92f * T * FMath::Sin(T * 6 + AngleAt),
                        GatherBack - 7.86f * af::ease(T * 3.15f) + Cross * (.75f + 1.71f * Spill) - 1.9f * T,
                        GatherHeight - (37.5f + 2.45f * U + 2.96f * V) * T - .65f * Cross * (1.f - T)};
            Styled.Add(P);
            Points.push_back(af::point(FVector(Bones[5].TransformPosition(FVector3f(P.x, P.y, P.z)))));
        }
    }
    Tail->Bundle.bind(Points, Steps);
}
void FShoreLab::Comb(af::Quality Q, float Dt, bool Active)
{
    HairLag = 0;
    Width = 0;
    TipTravel = 0;
    if (!bLong)
        return;
    auto& B = Tail->Bundle;
    if (bReset || B.p.size() != FMath::Max(4u, Q.strands) * 13)
        ResetHair();
    for (int Id = 0; Id < Styled.Num(); ++Id)
    {
        auto P = Styled[Id];
        B.guide[Id] = af::point(FVector(Bones[5].TransformPosition(FVector3f(P.x, P.y, P.z))));
    }
    if (Active)
    {
        af::GuideStep Options;
        Options.quality = Q;
        Options.dt = Dt;
        Options.wet = HairFilm.moisture;
        Options.immersed =
            Enabled(af::Water) && Mode == Exit ? af::WaterField{WaterZ}.submerged(float(AtJoint(5).Z - 14)) : 0.f;
        Options.stiffness = Mode == Swing ? 63 : 82;
        Options.contacts = BodyShapes;
        Options.wind = {-27.f, bWind ? 470.f * FMath::Sin(Seconds * 3.1f) + 120.f : 0.f, 0};
        Options.contacts.add({af::point(AtJoint(4)), af::point(AtJoint(5)) + af::Point{0, 0, -2}, 5.6f});
        // Sample the back of the *moving garment*. It is not a collider on a fixed reference skeleton.
        if (!bArtist)
            for (int Row : {11, 14, 17, 20, 23, 26})
            {
                const auto& W = Garment->Cloth;
                int Center = Row <= 19 ? Row * 65 + 32 : 20 * 65 + (Row - 20) * 50 + 25;
                if (Center - 3 < 0 || Center + 3 >= int(W.p.size()))
                    continue;
                auto A = W.p[Center - 3], C = W.p[Center + 3];
                A.x += 1.55f;
                C.x += 1.55f;
                Options.contacts.add({A, C, 3.f});
            }
        B.advance(Options);
    }
    else
        B.snap();
    FVector Centre = FVector::ZeroVector;
    for (unsigned J = B.stride - 1; J < B.p.size(); J += B.stride)
    {
        HairLag = FMath::Max(HairLag, (B.p[J] - B.guide[J]).norm());
        Centre += af::vector(B.p[J]);
    }
    Centre /= double(B.p.size() / B.stride);
    TipTravel = Centre.Z;
    for (unsigned J = B.stride - 1; J < B.p.size(); J += B.stride)
        Width = FMath::Max(Width, float((af::vector(B.p[J]) - Centre).Size2D() * 2));
}
