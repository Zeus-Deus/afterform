#include "ShorePool.h"
#include "ShoreLab.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/RectLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Camera/CameraTypes.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureCube.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/Paths.h"
#include "Misc/FileHelper.h"
#include "Serialization/MemoryReader.h"

bool FShorePool::LoadMotion()
{
    if (!ReadMotion(Owner.Lab.Athlete, Frames))
        return false;
    Rate = MotionRate;
    return true;
}
bool FShorePool::ReadMotion(int32 Athlete, TArray<FSample>& Out)
{
    // Standalone optional track; never append bytes to the legacy four-clip file.
    TArray<uint8> Raw;
    FString Name = Athlete ? TEXT("Theo.afa") : TEXT("Mira.afa");
    if (!FFileHelper::LoadFileToArray(Raw, *(FPaths::ProjectContentDir() / TEXT("Motion") / Name))
        || Raw.Num() < 12)
        return false;
    FMemoryReader Ar(Raw);
    uint32 Magic = 0, Count = 0;
    float Hz = 0;
    Ar << Magic << Count << Hz;
    if (Magic != 0x31414641 || Count < 2 || Count > 12000 || Hz != MotionRate
        || Raw.Num() != int32(12 + Count * 86 * 4))
        return false;
    TArray<FSample> New;
    New.Reserve(Count);
    auto Position = [&]()
    {
        float X, Y, Z;
        Ar << X << Y << Z;
        return FVector(X, Y, Z);
    };
    for (uint32 I = 0; I < Count; ++I)
    {
        auto& Fr = New.AddDefaulted_GetRef();
        Fr.Root = Position();
        Fr.Body.Translation = Position();
        if (Fr.Root.ContainsNaN() || Fr.Body.Translation.ContainsNaN() || Fr.Root.Size() > 1800
            || Fr.Body.Translation.Size() > 140)
            return false;
        Fr.Body.Rotation.SetNum(20);
        for (auto& Q : Fr.Body.Rotation)
        {
            float X1, Y1, Z1, W;
            Ar << X1 << Y1 << Z1 << W;
            Q = FQuat(X1, Y1, Z1, W);
            if (Q.ContainsNaN() || FMath::Abs(Q.SizeSquared() - 1.) > .005)
                return false;
            Q.Normalize();
        }
    }
    if (!Ar.AtEnd() || Ar.IsError())
        return false;
    Out = MoveTemp(New);
    return true;
}
bool FShorePool::Setup()
{
    auto& L = Owner.Lab;
    Room = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Hall/Shore/SM_Natatorium.SM_Natatorium"));
    auto* Vista = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Hall/SM_Vista.SM_Vista"));
    auto* View = Owner.Mat(TEXT("Alpine"));
    if (!Room || !Vista || !View)
        return false;
    L.ShoreObjects.Add(Room);
    Sky = NewObject<UStaticMeshComponent>(&L);
    L.ShoreObjects.Add(Sky);
    Sky->SetMobility(EComponentMobility::Movable);
    Sky->SetAbsolute(true, true, true);
    Sky->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Sky->SetCastShadow(false);
    Sky->SetStaticMesh(Vista);
    Sky->SetMaterial(0, View);
    Sky->RegisterComponent();
    Sky->SetWorldLocationAndRotation(FVector(-1110, 0, -253), FRotator(0, -26, 0));
    Sky->SetVisibility(false);
    Pool = Owner.Mat(TEXT("Depth"));
    Cheap = Owner.Mat(TEXT("Lagoon"));
    Ceramic = Owner.Mat(TEXT("Glaze"));
    Spray = Owner.Mat(TEXT("Spray"));
    Deck = Owner.Mat(TEXT("Deck"));
    if (!Pool || !Cheap || !Ceramic || !Spray || !Deck)
        return false;
    Lake = Owner.Part();
    Foam = Owner.Part();
    Lake->SetCastShadow(false);
    Foam->SetCastShadow(false);
    Foam->SetMaterial(0, Spray);
    Foam->SetMaterial(1, Spray);
    Foam->SetTranslucentSortPriority(4);
    Lake->SetVisibility(false);
    Foam->SetVisibility(false);
    return true;
}
void FShorePool::Mount(bool Enabled)
{
    if (!Sky || !Lake || !Foam)
        return;
    auto& L = Owner.Lab;
    bInPool = Enabled;
    Sky->SetVisibility(Enabled);
    Lake->SetVisibility(Enabled);
    Foam->SetVisibility(Enabled);
    L.StageMesh->SetCastShadow(Enabled);
    if (!Enabled)
    {
        L.KeyLight->SetDynamicShadowDistanceMovableLight(2850.f);
        L.KeyLight->SetShadowBias(.39f);
        L.KeyLight->ContactShadowLength = 7.8f;
        L.UpdateLights();
        return;
    }
    L.StageMesh->EmptyOverrideMaterials();
    L.PoolSurface = nullptr;
    L.StageMesh->SetStaticMesh(Room);
    L.StageMesh->SetVisibility(true);
    L.StageMesh->SetMaterial(Room->GetMaterialIndex(TEXT("Glaze")), Ceramic);
    L.StageMesh->SetMaterial(Room->GetMaterialIndex(TEXT("Deck")), Deck);
    L.Sky->SetIntensity(.94f);
    L.Sky->SetLowerHemisphereColor(FLinearColor(.29f, .42f, .48f));
    L.KeyLight->SetWorldRotation(FVector(-.52, -1., -.39).Rotation());
    L.KeyLight->SetLightColor(FLinearColor(1., .904, .759));
    L.KeyLight->SetIntensity(4.12f);
    L.KeyLight->SetLightSourceAngle(3.2f);
    L.KeyLight->SetDynamicShadowDistanceMovableLight(3710.f);
    L.KeyLight->SetShadowBias(.21f);
    L.KeyLight->ContactShadowLength = 9.3f;
    // Broad wrap from the bright opposite wall. Keep the two existing lab reflectors;
    // UpdateLights restores their full configuration on leaving this room.
    if (L.Reflectors.Num() == 2)
    {
        auto* Fill = L.Reflectors[0].Get();
        const FVector Offset(265, -195, 180);
        Fill->SetRelativeLocationAndRotation(Offset, (FVector(0, 0, 89) - Offset).Rotation());
        Fill->SetLightColor(FLinearColor(1., .952, .9), false);
        Fill->SetIntensity(24.f);
        auto* Edge = L.Reflectors[1].Get();
        Edge->SetIntensity(11.f);
    }
}
void FShorePool::Reset()
{
    Random.Initialize(17261);
    Drops.Reset();
    Wave = {};
    LastTime = -1;
    Peak = 0;
    FabricDrops = SkinDrops = HairDrops = 0;
    HemNodes.Reset();
    if (Owner.Mode == FShoreLab::Exit && Owner.Garment)
    {
        const auto& Pattern = Owner.Garment->Source();
        for (size_t I = 0; I < Pattern.vertices.size(); ++I)
        {
            const auto& V = Pattern.vertices[I];
            if (V.pin < .99f && V.rest.z <= Owner.HemThreshold)
                HemNodes.Add(int32(I));
        }
    }
    Impacts.Reset();
    Footfalls = DeckDrops = Supported = 0;
    Planted[0] = Planted[1] = false;
    for (auto& Mark : Marks)
        Mark = FLinearColor::Transparent;
    Emissions = Waves = 0;
    bFirst = true;
    bFirstPose = true;
    bHadWake = false;
    X.Reset();
    Y.Reset();
    Surface.Clear();
    Weight = 0;
}
void FShorePool::Sample(FStudioFrame& Out)
{
    auto& L = Owner.Lab;
    if (Frames.Num() < 2)
        return;
    float SampleAt = FMath::Clamp(Owner.Seconds * Rate, 0.f, float(Frames.Num() - 1));
    int32 A = int32(SampleAt), B = FMath::Min(A + 1, Frames.Num() - 1);
    FVector Before = L.At;
    Out = Frames[A].Body;
    Out.Mix(Frames[B].Body, SampleAt - A);
    L.At = FMath::Lerp(Frames[A].Root, Frames[B].Root, double(SampleAt - A));
    L.Speed = bFirstPose ? 0.f : FMath::Min(300.f, float((L.At - Before).Size2D() * 120.));
    bFirstPose = false;
    L.MotionSpeed = L.Speed;
    L.PeakSpeed = FMath::Max(L.PeakSpeed, L.Speed);
    L.Phase = SampleAt / 143.;
    L.WalkFrac = af::sat(L.Speed / 75.f);
    L.Heading = 0;
    L.CamLift = 0;
}
void FShorePool::Emit(const FVector& Origin, float Amount, float Speed, bool bSpray)
{
    int32 Count = FMath::Min(12, FMath::FloorToInt(FMath::Max(0.f, Amount) + Random.FRand()));
    int32 Cap = Owner.Level == 1 ? 66 : Owner.Level == 2 ? 152 : 304;
    for (int K = 0; K < Count && Drops.Num() < Cap; ++K)
    {
        FVector Jitter(Random.FRandRange(-1, 1), Random.FRandRange(-1, 1), Random.FRandRange(0, 1));
        FVector P = Origin + Jitter * (bSpray ? 3.5 : 1.36);
        FVector V = Jitter * Speed + FVector(bSpray ? 5 : 12, 0, bSpray ? 40 : -24);
        Drops.Add({P, V, bSpray ? Random.FRandRange(.115f, .52f) : Random.FRandRange(.09f, .285f), 1.3f});
        ++Emissions;
    }
}
double FShorePool::Floor(double X)
{
    return X >= 0 ? 0. : -19. * FMath::Min(9., FMath::CeilToDouble(-X / 36.));
}
void FShorePool::Evolve(float Dt)
{
    auto& S = Owner;
    if (!bInPool || !S.Enabled(af::Water) || S.Mode != FShoreLab::Exit || S.Lab.ViewFrame < 0)
        return;
    float H = S.WaterZ;
    // Sample along the joint spans between landmarks too. A wake based only on end
    // points cuts off as the surface passes the middle of an arm or shin.
    const float Scale = S.Lab.Athlete ? 1.12f : 1.f;
    auto Cross = [&](int Id, FVector Here, float Rx, float Ry)
    {
        if (!bFirst && Here.X < 0)
        {
            const FVector Offset(216, 0, 0);
            Wave.displace(af::point(Previous[Id] + Offset), af::point(Here + Offset), Rx * Scale, Ry * Scale, H,
                          Dt);
        }
        Previous[Id] = Here;
    };
    Cross(20, FMath::Lerp(S.AtJoint(3), S.AtJoint(4), .50), 13.f, 18.f);
    Cross(21, FMath::Lerp(S.AtJoint(7), S.AtJoint(14), .50), 11.f, 19.f);
    Cross(22, S.AtJoint(4), 7.f, 7.6f);
    int Probe = 23;
    for (int Start : {7, 8, 10, 11, 14, 15, 17, 18})
    {
        const float Radius = Start == 10 || Start == 17 ? 8.2f : Start == 11 || Start == 18 ? 5.5f : 4.7f;
        Cross(Probe++, FMath::Lerp(S.AtJoint(Start), S.AtJoint(Start + 1), .5), Radius, Radius);
    }
    static constexpr int Joints[] = {1, 2, 3, 5, 7, 9, 10, 11, 12, 14, 16, 17, 18, 19};
    for (int J : Joints)
    {
        FVector Here = S.AtJoint(J);
        if (J == 12 || J == 19)
            Here += FVector(5, 0, -3.3);
        FVector Delta = bFirst ? FVector::ZeroVector : Here - Previous[J];
        const float Rx = J == 1 || J == 2 || J == 3 ? 12.f : J == 5 ? 9.8f : J == 10 || J == 17 ? 8.f : 5.7f;
        Cross(J, Here, Rx, J <= 3 ? 16.8f : J == 5 ? 8.2f : Rx);
        if (Here.X >= 0)
            continue;
        float Distance = float(Here.Z - H);
        float Speed = FMath::Min(165.f, float(Delta.Size() / Dt));
        float Width = J == 1 || J == 3 ? 23.f : J == 5 ? 13.f : 7.8f;
        if (FMath::Abs(Distance) < Width)
        {
            float Strength = af::sat(Speed / 70.f) * af::ease(1 - FMath::Abs(Distance) / Width);
            FVector Crest(Here.X, Here.Y, H);
            float Phase = J * 1.704f + S.Seconds * 11.f;
            FVector Rise = FVector(FMath::Cos(Phase), FMath::Sin(Phase), 0) * Width * .68;
            Wave.impulse(af::point(Crest + Rise + FVector(216, 0, 0)), Strength * Dt * 13.5f);
            Wave.impulse(af::point(Crest - Rise + FVector(216, 0, 0)), Strength * Dt * 8.f);
            Emit(Crest + Rise, Strength * Dt * 87.f, 62.f + Speed * .28f, true);
        }
        if (Distance > 0 && Distance < 4 && Delta.Z > Distance)
            Emit(Here, 9, 126, true);
    }
    bFirst = false;
    // A shell dries much sooner than skin or hair. Never gate all three sources on cloth.
    int32 Before = Emissions;
    const float Water = S.Damp;
    if (Water > .055f && !HemNodes.IsEmpty())
    {
        const auto& W = S.Garment->Cloth;
        for (int I = 0; I < 6; ++I)
        {
            const int32 Id = HemNodes[Random.RandRange(0, HemNodes.Num() - 1)];
            if (Id < 0 || Id >= int(W.p.size()) || Id >= int(W.anchor.size()) || W.anchor[Id].wet < .05f)
                continue;
            FVector P = af::vector(W.p[Id]);
            if (P.Z > H + 1.5)
                Emit(P, Dt * W.anchor[Id].wet * (S.bTechnical ? 4.f : 9.85f), 13, false);
        }
    }
    FabricDrops += Emissions - Before;
    Before = Emissions;
    if (S.BodyFilm.moisture > .055f)
        for (int J : {9, 16})
        {
            FVector P = S.AtJoint(J) + FVector(0, 0, -13);
            if (P.Z > H + 2)
                Emit(P, 7.2f * S.BodyFilm.moisture * Dt, 11, false);
        }
    SkinDrops += Emissions - Before;
    Before = Emissions;
    if (S.bLong && S.HairFilm.moisture > .055f && !S.Tail->Bundle.p.empty())
    {
        FVector Tip = af::vector(S.Tail->Bundle.p.back());
        if (Tip.Z > H + 1)
            Emit(Tip, 12.f * S.HairFilm.moisture * Dt, 12, false);
    }
    HairDrops += Emissions - Before;
    for (int I = Impacts.Num() - 1; I >= 0; --I)
    {
        Impacts[I].Age += Dt;
        if (Impacts[I].Age >= .46f)
            Impacts.RemoveAtSwap(I, 1, EAllowShrinking::No);
    }
    for (int K = Drops.Num() - 1; K >= 0; --K)
    {
        auto& D = Drops[K];
        D.Life -= Dt;
        D.V.Z -= 980.665 * Dt;
        D.P += D.V * Dt;
        bool Splash = D.P.X < 0 && D.P.Z <= H + .36;
        if (Splash && D.V.Z < 0)
            Wave.impulse(af::point(D.P + FVector(216, 0, 0)), D.Radius * .34f);
        if (D.P.X >= 0 && D.P.Z <= 0 && D.V.Z < 0 && Impacts.Num() < (S.Level == 1 ? 12 : 42))
        {
            ++DeckDrops;
            Impacts.Add(FImpactRing{{D.P.X, D.P.Y, .125}, 0.f, 1.52f + D.Radius * 7.f});
        }
        if (Splash || D.P.Z <= Floor(D.P.X) || D.Life <= 0)
            Drops.RemoveAtSwap(K, 1, EAllowShrinking::No);
    }
    Wave.advance(Dt);
    ++Waves;
    Peak = FMath::Max(Peak, Wave.energy());
}
void FShorePool::UpdateDeck(bool Live)
{
    auto& S = Owner;
    const auto& Rig = S.Lab.Library[S.Lab.Athlete];
    Supported = 0;
    static const FName Names[] = {TEXT("SupportA"), TEXT("SupportB")};
    for (int I = 0; I < 2; ++I)
    {
        const auto& Foot = Rig.Ground[1][I];
        if (!S.Bones.IsValidIndex(Foot.Joint))
            continue;
        const FVector Ankle = S.AtJoint(Foot.Joint);
        const auto& Bone = S.Bones[Foot.Joint];
        FVector Centre = Ankle + FVector(Bone.TransformVector(FVector3f(0, 6.65f, -6.f)));
        float Z = 100.f;
        if (Ankle.X >= -5. && Ankle.Z < 32.)
        {
            const auto Axis = Bone.GetRotation().UnrotateVector(FVector3f::UpVector);
            for (const auto& P : Foot.Points)
                Z = FMath::Min(Z, float(Ankle.Z) + FVector3f::DotProduct(Axis, P));
        }
        const float Contact = af::ease(1.f - FMath::Max(0.f, Z) * .16f);
        Deck->SetVectorParameterValue(Names[I], FLinearColor(Centre.X, Centre.Y, Contact, 0));
        const bool Down = Z < .42f && Centre.X > 0 && Ankle.Z > -1;
        if (Live && Down && !Planted[I])
        {
            // Avoid stamping again while the heel rolls or on a one-frame LOD change.
            if (!Footfalls
                || FVector2D::Distance(FVector2D(Centre),
                                       FVector2D(Marks[(Footfalls - 1) % 6].R, Marks[(Footfalls - 1) % 6].G))
                       > 8.)
            {
                Marks[Footfalls % 6] = FLinearColor(Centre.X, Centre.Y, 1.f + S.Seconds, 0.f);
                ++Footfalls;
            }
        }
        Planted[I] = Down;
        Supported += Down;
    }
    static const FName PrintNames[] = {TEXT("Print0"), TEXT("Print1"), TEXT("Print2"),
                                       TEXT("Print3"), TEXT("Print4"), TEXT("Print5")};
    for (int I = 0; I < 6; ++I)
        Deck->SetVectorParameterValue(PrintNames[I], Live ? Marks[I] : FLinearColor::Transparent);
    Deck->SetScalarParameterValue(TEXT("PoolTime"), S.Seconds);
}
void FShorePool::Render()
{
    if (!bInPool)
        return;
    auto& S = Owner;
    const float Now = S.Seconds;
    bool Live = S.Enabled(af::Water) && S.Mode == FShoreLab::Exit;
    int Detail = S.Level == 1 ? 12 : 6;
    const bool Rebuild = Weight != Detail;
    if (Rebuild)
    {
        Lake->SetMaterial(0, S.Level > 1 ? Pool : Cheap);
        Surface.Clear();
        X.Reset();
        Y.Reset();
        Weight = Detail;
        for (float V = -2500; V < -495; V += Detail * 8)
            X.Add(V);
        for (int V = -480; V <= 0; V += Detail)
            X.Add(V);
        for (int V = -780; V < -255; V += Detail * 4)
            Y.Add(V);
        for (int V = -240; V <= 240; V += Detail)
            Y.Add(V);
        for (int V = 264; V < 780; V += Detail * 4)
            Y.Add(V);
        Y.Add(780);
    }
    const int NX = X.Num(), NY = Y.Num();
    auto& M = Surface;
    if (!Live && bHadWake)
    {
        Wave = {};
        Drops.Reset();
        bFirst = true;
        Impacts.Reset();
        Footfalls = DeckDrops = 0;
        for (auto& Mark : Marks)
            Mark = FLinearColor::Transparent;
    }
    const bool Changed = Live != bHadWake;
    bHadWake = Live;
    if (!Rebuild && !Changed && Now == LastTime)
        return;
    if (Rebuild || Changed || Now != LastTime)
    {
        for (int J = 0; J < NY; ++J)
            for (int I = 0; I < NX; ++I)
            {
                const float X0 = X[I], Y0 = Y[J];
                int Id = J * NX + I;
                // Low swells in both comparison takes; only live impulses disturb the contact patch.
                float Z = S.WaterZ + .215f * FMath::Sin(.056f * X0 + .036f * Y0 + 2.55f * Now)
                          + .11f * FMath::Cos(.033f * X0 - .084f * Y0 - 3.1f * Now);
                float WakeHeight = Live ? Wave.sample(X0 + 216, Y0) : 0;
                const float Rim = Live ? Wave.foamAt(X0 + 216, Y0) : 0.f;
                Z += WakeHeight + Rim * .76f;
                float Crest = af::sat(FMath::Abs(WakeHeight) * .75f);
                FColor Color(uint8(af::ease((Crest - .23f) * 1.5f) * 190), uint8(Crest * 255), uint8(255 * Rim),
                             255);
                if (Rebuild)
                {
                    M.Vertex({X0, Y0, Z}, FVector::UpVector, {X0 / 302., Y0 / 302.}, Color, FVector::ForwardVector);
                    if (J && I)
                        M.Quad(Id - NX - 1, Id - 1, Id, Id - NX);
                }
                else
                {
                    M.P[Id].Z = Z;
                    M.Colors[Id] = Color;
                }
            }
        { // Both takes show identical animated far-field water; only local wakes are optional.
            for (int J = 1; J < NY - 1; J++)
                for (int I = 1; I < NX - 1; ++I)
                {
                    int Id = J * NX + I;
                    FVector Across = M.P[Id + 1] - M.P[Id - 1], Up = M.P[Id + NX] - M.P[Id - NX];
                    M.N[Id] = FVector::CrossProduct(Across, Up).GetSafeNormal();
                    M.T[Id] = FProcMeshTangent(Across.GetSafeNormal(), false);
                }
            M.Flush(Lake, 0, !Rebuild);
        }
        for (auto* Mtl : {Pool, Cheap, Ceramic})
            Mtl->SetScalarParameterValue(TEXT("PoolTime"), Now);
        LastTime = Now;
    }
    Particles.Clear();
    if (Live)
        for (const auto& D : Drops)
        {
            double R = D.Radius;
            uint8 Alpha = uint8(255 * af::sat(D.Life * 4.f));
            Particles.Bead(D.P, FVector(R, R, R * (1 + FMath::Min(3., FMath::Abs(D.V.Z) * .009))),
                           FColor(Alpha, uint8(60 + 178 * af::sat(D.Radius * 2)), 0, 255), 5, 3);
        }
    Particles.Flush(Foam, 0, true);
    UpdateDeck(Live);
    Rings.Clear();
    if (Live)
        for (const auto& Drop : Impacts)
        {
            const float U = af::sat(Drop.Age / .46f);
            const double D = Drop.Radius * (.17 + .83 * FMath::Sqrt(U));
            const FColor Color(uint8(232 * (1 - U) * (1 - U)), 61, 255, 255);
            const int Base = Rings.P.Num();
            for (int I = 0; I < 4; ++I)
            {
                double Sx = I > 1 ? 1. : 0., Sy = I == 1 || I == 2 ? 1. : 0.;
                Rings.Vertex(Drop.At + FVector((Sx * 2 - 1) * D, (Sy * 2 - 1) * D, 0), FVector::UpVector, {Sx, Sy},
                             Color);
            }
            Rings.Quad(Base, Base + 1, Base + 2, Base + 3);
        }
    Rings.Flush(Foam, 1, true);
}
void FShorePool::Camera(FMinimalViewInfo& V, float Aspect) const
{
    const auto& S = Owner;
    auto& L = S.Lab;
    const double Z = L.At.Z, Scale = L.Athlete ? 1.09 : 1.;
    const double Rise = af::ease(float((Z + 171.) / 171.));
    const double Top = Z + 163. * Scale;
    const double H = FMath::Max(-9., FMath::Lerp(Top - 26., Z + 92. * Scale, Rise));
    const double Exit = af::ease(float((L.At.X + 296) / 460.));
    // Keep the lens between the rails until the swimmer passes the last tread.
    double A = FMath::Lerp(6., -6., Exit) - 12. * af::ease(float((L.At.X + 55.) / 210.));
    double Pitch = FMath::Lerp(14., 6., Rise), Span = FMath::Lerp(93., 224. * Scale, Rise);
    FVector Aim = L.At;
    Aim.Z = H;
    Aim.X += 7;
    if (S.Lens == 1)
    {
        A = 0;
        Pitch = 12;
        Span = 222 * Scale;
        Aim.Z = FMath::Max(-4., Z + 87 * Scale);
    }
    if (S.Lens == 2)
    {
        A = -68;
        Pitch = 10;
        Span = 131 * Scale;
        Aim.Z = FMath::Max(-8., Z + 117 * Scale);
    }
    if (S.Lens == 3)
    {
        A = 158;
        Pitch = 12;
        Span = 94 * Scale;
        Aim.Z = FMath::Max(-9., Top - 26.);
    }
    if (S.Lens == 4)
    {
        A = 4.;
        Pitch = 6;
        Span = 89 * Scale;
        Aim.Z = FMath::Max(-11., Z + 118. * Scale);
    }
    if (S.Lens == 5)
    {
        A = 9.;
        Pitch = 5;
        Span = 56 * Scale;
        Aim.Z = FMath::Max(-12., Top - 7.);
    }
    if (S.Lens == 6)
    {
        // Follow from the deep end; no wall, stair or deck crosses the submerged camera.
        A = 168. - 12. * Rise;
        Pitch = FMath::Lerp(0., 11., Rise);
        Span = FMath::Lerp(111., 184., Rise) * Scale;
        Aim.Z = Z + 120. * Scale;
    }
    Span *= S.CameraZoom;
    A += S.Angle;
    Pitch = FMath::Clamp(Pitch + S.Elevation, -11., 68.);
    if (L.bPanel)
    {
        Aim += FRotationMatrix(FRotator(0, A + 180, 0)).GetUnitAxis(EAxis::Y) * (-.039 * Aspect * Span);
        Aim.Z -= Span * .01;
        Span *= 1.025;
    }
    V.Location = Aim + FRotator(Pitch, A, 0).Vector() * (Span / .444);
    if (S.Lens != 6)
        V.Location.Z = FMath::Max(V.Location.Z, 15.);
    else
    {
        V.Location.Z = FMath::Max(V.Location.Z, -148.);
        if (V.Location.Z < 13.)
            V.Location.X = FMath::Min(-337., V.Location.X);
    }
    V.Rotation = (Aim - V.Location).Rotation();
    double Dist = FVector::Dist(Aim, V.Location);
    V.FOV = 2 * FMath::RadiansToDegrees(FMath::Atan(Span * .5 * Aspect / Dist));
    auto& PP = V.PostProcessSettings;
    PP.DepthOfFieldFocalDistance = Dist - 7.;
    PP.DepthOfFieldFstop = 2.12f;
    PP.VignetteIntensity = .235f;
    PP.BloomIntensity = .14f;
    PP.AutoExposureBias += .4f;
    PP.AmbientOcclusionIntensity = .86f;
    const float Depth = af::ease(float((S.WaterZ + 4. - V.Location.Z) / 15.));
    if (Depth > 0)
    {
        PP.bOverride_SceneColorTint = true;
        PP.SceneColorTint = FLinearColor(1. - .54 * Depth, 1. + .045 * Depth, 1. + .125 * Depth);
        PP.bOverride_ColorOffset = true;
        PP.ColorOffset = FVector4(0., .019 * Depth, .036 * Depth, 0.);
        PP.AutoExposureBias += .21f * Depth;
        PP.BloomIntensity += .085f * Depth;
        V.PerspectiveNearClipPlane = 1.6f;
    }
}
