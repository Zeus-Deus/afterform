#include "CowlStudy.h"
#include "LabPawn.h"
#include "ShoalStudy.h"
#include "ShoreLab.h"
#include "AfterformThreads.h"
#include "Camera/CameraTypes.h"
#include "Components/RectLightComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformTime.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/App.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "ProceduralMeshComponent.h"
#include "Serialization/MemoryReader.h"

namespace
{
const FVector Studio(0., 0., -30000.);
constexpr float Dt = 1.f / 60;
// Layout written by Tools/Shore/cowl.py: rings of cloth from neckline to hem, then two straps of
// 26 rows, three points wide, that meet the neckline ring at these columns.
constexpr int32 Ring = 96, Rows = 42, StrapRows = 26, PanelFaces = (Rows - 1) * Ring * 2;
constexpr int32 StrapEnds[2][2] = {{9, 38}, {87, 58}};
constexpr int32 CordSides = 8;
const TCHAR* const Views[] = {TEXT("front"), TEXT("neckline"), TEXT("side"), TEXT("back")};
using Mat = std::array<double, 9>;

// The study data is right handed, in cm, facing -Y. Unreal mirrors Y.
FVector World(af::Point P)
{
    return FVector(P.x, -P.y, P.z);
}
af::Point Local(const FVector& P)
{
    return {float(P.X), float(-P.Y), float(P.Z)};
}
Mat Multiply(const Mat& A, const Mat& B)
{
    Mat R{};
    for (int I = 0; I < 3; ++I)
        for (int J = 0; J < 3; ++J)
            for (int K = 0; K < 3; ++K)
                R[I * 3 + J] += A[I * 3 + K] * B[K * 3 + J];
    return R;
}
FVector3d Apply(const Mat& R, const FVector3d& P)
{
    return {R[0] * P.X + R[1] * P.Y + R[2] * P.Z, R[3] * P.X + R[4] * P.Y + R[5] * P.Z,
            R[6] * P.X + R[7] * P.Y + R[8] * P.Z};
}
Mat AboutX(double Degrees)
{
    const double A = FMath::DegreesToRadians(Degrees), C = FMath::Cos(A), S = FMath::Sin(A);
    return {1, 0, 0, 0, C, -S, 0, S, C};
}
Mat AboutY(double Degrees)
{
    const double A = FMath::DegreesToRadians(Degrees), C = FMath::Cos(A), S = FMath::Sin(A);
    return {C, 0, S, 0, 1, 0, -S, 0, C};
}
Mat AboutZ(double Degrees)
{
    const double A = FMath::DegreesToRadians(Degrees), C = FMath::Cos(A), S = FMath::Sin(A);
    return {C, -S, 0, S, C, 0, 0, 0, 1};
}
Mat Between(FVector3d From, FVector3d To)
{
    From.Normalize();
    To.Normalize();
    const FVector3d X = From.Cross(To);
    const double K = 1 / FMath::Max(1.e-6, 1 + From.Dot(To));
    return {1 - K * (X.Y * X.Y + X.Z * X.Z), -X.Z + K * X.X * X.Y, X.Y + K * X.X * X.Z,  X.Z + K * X.X * X.Y,
            1 - K * (X.X * X.X + X.Z * X.Z), -X.X + K * X.Y * X.Z, -X.Y + K * X.X * X.Z, X.X + K * X.Y * X.Z,
            1 - K * (X.X * X.X + X.Y * X.Y)};
}
void Frame(const af::Skin& Skin, int32 Face, af::Point& T, af::Point& B, af::Point& N)
{
    const unsigned* Id = &Skin.faces[Face];
    const af::Point A = Skin.now[Id[1]] - Skin.now[Id[0]];
    N = A.cross(Skin.now[Id[2]] - Skin.now[Id[0]]).unit({0, 0, 1});
    T = A.unit({1, 0, 0});
    B = N.cross(T);
}
} // namespace

bool ALabPawn::OpenCowl()
{
    if (Cowl || !bReady)
        return false;
    if (Shoal && !CloseShoal(false))
        return false;
    if (Shore)
        CloseShore();
    if (bHolding)
        ReleaseContact(true);
    Drag = INDEX_NONE;
    Hits.Reset();
    auto Next = MakeShared<FCowlStudy>(*this);
    if (!Next->Start())
    {
        CowlObjects.Reset();
        return false;
    }
    MessageTTL = 0.f;
    Cowl = MoveTemp(Next);
    return true;
}
void ALabPawn::CloseCowl(bool bReturnToLab)
{
    if (!Cowl)
        return;
    if (bReturnToLab && bDeferredLab && !PrepareLabAssets())
    {
        Cowl->bExit = false;
        return;
    }
    Cowl.Reset();
    CowlObjects.Reset();
    Hits.Reset();
    LastMouse = {-1, -1};
    if (bReturnToLab && bDeferredLab)
    {
        bLightRoom = true;
        StartMovementLab();
    }
}

// Temporal smoothing needs motion vectors, which a mesh rebuilt every frame does not have. Thin
// straps then break up as they move. Draw larger and smooth each frame on its own instead.
void FCowlStudy::Smoothing(bool bOn)
{
    auto* Method = IConsoleManager::Get().FindConsoleVariable(TEXT("r.AntiAliasingMethod"));
    auto* Scale = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage"));
    if (!Method || !Scale || bOn == (OldMethod >= 0))
        return;
    if (bOn)
    {
        OldMethod = Method->GetInt();
        OldScale = Scale->GetFloat();
    }
    Method->Set(bOn ? 1 : OldMethod, ECVF_SetByCode);
    Scale->Set(bOn ? 150.f : OldScale, ECVF_SetByCode);
    if (!bOn)
        OldMethod = -1;
}

FCowlStudy::~FCowlStudy()
{
    Smoothing(false);
    for (auto& Prop : Props)
        if (Prop.IsValid())
            Prop->DestroyComponent();
    for (auto& Lamp : Lamps)
        if (Lamp.IsValid())
            Lamp->DestroyComponent();
}

af::Point FCowlStudy::Along(const Mat& R, af::Point P, bool Inverse)
{
    if (Inverse)
        return {float(R[0] * P.x + R[3] * P.y + R[6] * P.z), float(R[1] * P.x + R[4] * P.y + R[7] * P.z),
                float(R[2] * P.x + R[5] * P.y + R[8] * P.z)};
    return {float(R[0] * P.x + R[1] * P.y + R[2] * P.z), float(R[3] * P.x + R[4] * P.y + R[5] * P.z),
            float(R[6] * P.x + R[7] * P.y + R[8] * P.z)};
}
int32 FCowlStudy::Bone(const TCHAR* Name) const
{
    return Joints.IndexOfByPredicate([&](const FJoint& J) { return J.Name == Name; });
}

// Cowl.afd is written by Tools/Shore/cowl.py. Every count is checked before it is used.
bool FCowlStudy::Load()
{
    TArray<uint8> Bytes;
    if (!FFileHelper::LoadFileToArray(Bytes, *(FPaths::ProjectContentDir() / TEXT("Motion/Cowl.afd"))))
        return false;
    FMemoryReader In(Bytes);
    int32 Head[12] = {};
    In.Serialize(Head, sizeof(Head));
    const int32 NJ = Head[1], NV = Head[2], NT = Head[3], NS = Head[4], NF = Head[5], NG = Head[6], NC = Head[7],
                NL = Head[8], NM = Head[9], NN = Head[10], ND = Head[11];
    if (Head[0] != 0x31444641 || NJ < 1 || NJ > 200 || NV < 3 || NV > 60000 || NT < 1 || NT > 200000 || NS < 3
        || NS > NV || NF < 1 || NF > NT || NG < 3 || NG > 20000 || NC < 1 || NC > 60000 || NL < 1 || NL > 200000
        || NM < 1 || NM > 64 || NN < 1 || NN > 200 || ND < 1 || ND > 400)
        return false;
    auto Read = [&](auto& A, int64 N)
    {
        A.resize(N);
        In.Serialize(A.data(), N * sizeof(A[0]));
    };
    auto ReadArray = [&](auto& A, int64 N)
    {
        A.SetNumUninitialized(N);
        In.Serialize(A.GetData(), N * sizeof(A[0]));
    };
    for (int32 I = 0; I < NJ; ++I)
    {
        FJoint& J = Joints.AddDefaulted_GetRef();
        ANSICHAR Name[25] = {};
        double P[3];
        In.Serialize(&J.Parent, 4);
        In.Serialize(Name, 24);
        In.Serialize(P, sizeof(P));
        J.Name = ANSI_TO_TCHAR(Name);
        J.Head = {P[0], P[1], P[2]};
        if (J.Parent >= I)
            return false; // parents first
    }
    ReadArray(Rest, NV);
    ReadArray(Weights, NV);
    ReadArray(BodyFaces, NT * 3);
    ReadArray(SkinIds, NS);
    Read(SkinFaces, NF * 3);
    Read(Fade, NS);
    Read(Cloth, NG);
    Read(Mass, NG);
    Read(Pin, NG);
    Read(ClothFaces, NC * 3);
    ReadArray(Tight, NL);
    Links.resize(NL);
    for (auto& L : Links)
    {
        int32 Bend = 0;
        In.Serialize(&L.a, 4);
        In.Serialize(&L.b, 4);
        In.Serialize(&L.rest, 4);
        In.Serialize(&L.compliance, 4);
        In.Serialize(&Bend, 4);
        L.bend = Bend != 0;
        if (int32(L.a) >= NG || int32(L.b) >= NG)
            return false;
    }
    for (auto& Seam : Seams)
    {
        int32 N = 0;
        In.Serialize(&N, 4);
        if (N < 1 || N > 100)
            return false;
        ReadArray(Seam, N);
        for (const auto& G : Seam)
            if (int32(G.Point) >= NG || G.Face < 0 || G.Face + 2 >= NF * 3)
                return false;
    }
    ReadArray(Neck, NN);
    ReadArray(Side, ND);
    Basis.modes = NM;
    Basis.points = NS;
    Read(Basis.omega, NM);
    Read(Basis.shape, int64(NS) * NM * 3);
    Read(Basis.linear, NM * 3);
    Read(Basis.affine, NM * 9);
    double P[3];
    In.Serialize(P, sizeof(P));
    Pivot = {P[0], P[1], P[2]};
    if (In.IsError() || In.Tell() != In.TotalSize())
        return false;
    for (int32 I : BodyFaces)
        if (I < 0 || I >= NV)
            return false;
    for (int32 I : SkinIds)
        if (I < 0 || I >= NV)
            return false;
    for (unsigned I : SkinFaces)
        if (int32(I) >= NS)
            return false;
    for (unsigned I : ClothFaces)
        if (int32(I) >= NG)
            return false;
    for (auto* Ids : {&Neck, &Side})
        for (int32 I : *Ids)
            if (I < 0 || I >= NG)
                return false;
    for (const auto& W : Weights)
        for (int32 B : W.Bone)
            if (B < 0 || B >= NJ)
                return false;
    Chest = Bone(TEXT("spine_03"));
    return Chest >= 0 && Tissue.bind(Basis);
}

bool FCowlStudy::Start()
{
    if (!Load())
    {
        UE_LOG(LogTemp, Error, TEXT("COWL data missing or damaged"));
        return false;
    }
    if (auto* PC = Cast<APlayerController>(Lab.GetController()))
        bDown = PC->IsInputKeyDown(EKeys::LeftMouseButton);
    bHud = !Lab.bNoPanel;
    for (int32 I = 0; I < SkinIds.Num(); ++I)
    {
        const FVector3f& P = Rest[SkinIds[I]];
        for (int32 S = 0; S < 2; ++S)
            if ((S ? -P.X : P.X) > 1 && P.Z > 108 && P.Z < 128 && P.Y < Rest[SkinIds[Apex[S]]].Y)
                Apex[S] = I;
    }
    if (!Dress())
        return false;
    if (FApp::CanEverRender() && !GUsingNullRHI)
    {
        auto* Fabric = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Hall/Shore/M_Slip.M_Slip"));
        if (!Fabric)
            return false;
#if WITH_EDITOR
        Fabric->EnsureIsComplete();
#endif
        auto Add = [&](float Roughness)
        {
            auto* Mesh = NewObject<UProceduralMeshComponent>(&Lab);
            auto* Look = UMaterialInstanceDynamic::Create(Fabric, &Lab);
            Look->SetScalarParameterValue(TEXT("Roughness"), Roughness);
            Lab.CowlObjects.Add(Mesh);
            Lab.CowlObjects.Add(Look);
            Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Mesh->SetMaterial(0, Look);
            Mesh->SetMaterial(1, Look);
            Mesh->SetWorldLocation(Studio);
            Mesh->RegisterComponent();
            Props.Add(Mesh);
            return Mesh;
        };
        BodyMesh = Add(.58f);
        DressMesh = Add(.40f);
        auto* Wall = Add(.95f);
        const double Y = -170;
        Wall->CreateMeshSection(0, {{-700, Y, -100}, {700, Y, -100}, {700, Y, 500}, {-700, Y, 500}},
                                {0, 1, 2, 0, 2, 3, 2, 1, 0, 3, 2, 0}, {}, {}, TArray<FColor>(), {}, false);
        TArray<FVector> V = {{-700, Y, -100}, {700, Y, -100}, {700, Y, 500}, {-700, Y, 500}};
        TArray<FVector> N;
        TArray<FColor> C;
        N.Init({0, 1, 0}, 4);
        C.Init(FLinearColor(.20f, .19f, .187f).ToFColor(false), 4);
        Wall->UpdateMeshSection(0, V, N, {}, C, {});
        Set = Wall;
        auto Lamp = [&](FVector From, FVector To, float Size, float Candela, FLinearColor Tint)
        {
            auto* L = NewObject<URectLightComponent>(&Lab);
            L->SetMobility(EComponentMobility::Movable);
            L->SetIntensityUnits(ELightUnits::Candelas);
            L->SetIntensity(Candela);
            L->SetLightColor(Tint);
            L->SetSourceWidth(Size);
            L->SetSourceHeight(Size);
            L->SetAttenuationRadius(900);
            L->SetWorldLocationAndRotation(Studio + From, (To - From).Rotation());
            L->RegisterComponent();
            // The set turns with the camera, so every angle has a wall behind it and the same light.
            L->AttachToComponent(Wall, FAttachmentTransformRules::KeepWorldTransform);
            Lab.CowlObjects.Add(L);
            Lamps.Add(L);
        };
        Lamp({-150, 190, 250}, {0, 10, 118}, 90, 16.f, {1.f, .95f, .90f});
        Lamp({190, 130, 150}, {0, 0, 112}, 140, 3.6f, {.80f, .88f, 1.f});
        Lamp({120, -120, 235}, {0, 0, 128}, 60, 12.f, {1.f, .90f, .82f});
        Lamp({0, -60, 200}, {0, -170, 140}, 60, 3.f, {1.f, .85f, .75f});
    }
    if (BodyMesh.IsValid())
        Smoothing(true);
    Draw();
    UE_LOG(LogTemp, Display, TEXT("COWL READY %s"), *Status());
    return true;
}

// Both solvers begin from the same settled dress in the same upright pose.
bool FCowlStudy::Dress()
{
    LetGo();
    Want = At = Rate = FVector::ZeroVector;
    Clock = -2.;
    History = Steps = 0;
    Bank = 0;
    Tissue.bind(Basis);
    for (int32 S = 0; S < 2; ++S)
    {
        Lumps[S].reset();
        LumpLoad[S].clear();
        Smooth[S] = {};
    }
    Offset.assign(SkinIds.Num(), {});
    Pose(-2.f);
    SkinPoints.resize(SkinIds.Num());
    SkinBody();
    Skin.cell = 2.2f;
    Skin.bind(SkinPoints, SkinFaces);
    if (!Free.build(Cloth, ClothFaces))
        return false;
    // Tailored rest lengths replace the ones measured from the settled shape.
    auto Loose = Links;
    for (size_t I = 0; I < Links.size(); ++I)
        Loose[I].rest = Tight[I];
    if (!Free.setLinks(std::move(Loose)))
        return false;
    Free.mass = Mass;
    for (unsigned I = 0; I < Mass.size(); ++I)
        Free.release(I);
    Hold();
    for (const auto& Seam : Seams)
    {
        std::vector<unsigned> Ids;
        for (const auto& G : Seam)
            Ids.push_back(G.Point);
        Free.tether(Ids);
    }
    // Tethers are measured before the elastic side band is drawn in.
    if (!Free.setLinks(Links))
        return false;
    std::vector<af::Node> Nodes(Cloth.size());
    Ties.SetNum(int32(Cloth.size()));
    for (size_t I = 0; I < Nodes.size(); ++I)
    {
        auto& N = Nodes[I];
        auto& T = Ties[int32(I)];
        T.Rest = Cloth[I];
        T.Hit = Skin.nearest(Cloth[I], 30.f);
        if (T.Hit.face < 0)
            return false;
        const unsigned* Id = &Skin.faces[T.Hit.face];
        N.guide = Cloth[I];
        N.skin = af::Skin::blend(Skin.now, Id, T.Hit.weight);
        N.normal = af::Skin::blend(Skin.normal, Id, T.Hit.weight).unit({0, 0, 1});
        N.pin = Pin[I];
        N.region = N.skin.y < -8 && N.skin.z > 106 && N.skin.z < 130 ? (N.skin.x > 0 ? 0 : 1) : -1;
        af::Point X, Y, Z;
        Frame(Skin, T.Hit.face, X, Y, Z);
        const af::Point O = Cloth[I] - N.skin;
        T.Local = {O.dot(X), O.dot(Y), O.dot(Z)};
    }
    return Old.build(Nodes, ClothFaces);
}

void FCowlStudy::Pose(float Seconds)
{
    const double A = At.X, S = At.Y, Y = At.Z;
    Turn.SetNum(Joints.Num());
    Place.SetNum(Joints.Num());
    for (int32 I = 0; I < Joints.Num(); ++I)
    {
        const FString& N = Joints[I].Name;
        const int32 P = Joints[I].Parent;
        if (P < 0)
        {
            Turn[I] = AboutX(0);
            Place[I] = Joints[I].Head;
            continue;
        }
        Mat L = AboutX(0);
        if (N == TEXT("pelvis"))
            L = Multiply(Multiply(AboutX(A * .22), AboutY(S * .25)), AboutZ(Y * .2));
        else if (N.StartsWith(TEXT("spine")))
            L = Multiply(Multiply(AboutZ(Y * .27), AboutY(S * .25)), AboutX(A
                                                                            * (N.EndsWith(TEXT("1"))   ? .24
                                                                               : N.EndsWith(TEXT("2")) ? .26
                                                                                                       : .28)));
        else if (N == TEXT("neck_01"))
            L = Multiply(Multiply(AboutX(-A * .28), AboutY(-S * .3)), AboutZ(-Y * .35));
        else if (N == TEXT("head"))
            L = Multiply(Multiply(AboutX(-A * .30), AboutY(-S * .25)), AboutZ(-Y * .3));
        else if (N.StartsWith(TEXT("thigh")))
            L = Multiply(Multiply(AboutX(-A * .22), AboutY(-S * .25)), AboutZ(-Y * .2));
        Turn[I] = Multiply(Turn[P], L);
        Place[I] = Place[P] + Apply(Turn[P], Joints[I].Head - Joints[P].Head);
        if (N == TEXT("pelvis"))
            Place[I] += FVector3d(S * .12, A * .10, -A * .03);
        const bool Upper = N.StartsWith(TEXT("upperarm"));
        if (Upper || N.StartsWith(TEXT("lowerarm")))
        {
            const bool Left = N.EndsWith(TEXT("_l"));
            const double G = Left ? 1 : -1;
            const FString Next = (Upper ? TEXT("lowerarm") : TEXT("hand")) + N.Right(2);
            const FVector3d Aim =
                Upper ? FVector3d(G * .34, -.10 - .1 * FMath::Sin(.9 * Seconds + (Left ? 1 : 0)), -1)
                      : FVector3d(-G * .16, -.42, -1);
            Turn[I] = Multiply(Between(Apply(Turn[P], Joints[Bone(*Next)].Head - Joints[I].Head),
                                       Apply(Multiply(Turn[Chest], AboutX(-A * .45)), Aim)),
                               Turn[P]);
        }
    }
}

void FCowlStudy::SkinBody()
{
    for (size_t I = 0; I < SkinPoints.size(); ++I)
    {
        const FVector3f& P = Rest[SkinIds[I]];
        const auto& W = Weights[SkinIds[I]];
        const FVector3d V(P.X + Offset[I].x, P.Y + Offset[I].y, P.Z + Offset[I].z);
        FVector3d R = FVector3d::ZeroVector;
        for (int32 K = 0; K < 4; ++K)
            if (W.Amount[K] > 0)
                R += (Place[W.Bone[K]] + Apply(Turn[W.Bone[K]], V - Joints[W.Bone[K]].Head)) * W.Amount[K];
        SkinPoints[I] = {float(R.X), float(R.Y), float(R.Z)};
    }
}
void FCowlStudy::Hold()
{
    for (const auto& Seam : Seams)
        for (const auto& G : Seam)
        {
            const unsigned* Id = &Skin.faces[G.Face];
            Free.hold(G.Point, af::Skin::blend(Skin.now, Id, G.Weight)
                                   + af::Skin::blend(Skin.normal, Id, G.Weight).unit({0, 0, 1}) * .3f);
        }
}

void FCowlStudy::Step()
{
    const double From = FPlatformTime::Seconds();
    Clock += Dt;
    ++Steps;
    if (bMoving)
        Want = {17. + 13. * FMath::Sin(1.75 * Clock) + 3. * FMath::Sin(3.1 * Clock),
                9. * FMath::Sin(1.15 * Clock + 1.), 11. * FMath::Sin(.83 * Clock)};
    // Critically damped, so a sudden order from the player is still a movement a body could make.
    Rate += ((Want - At) * 49. - Rate * 14.) * Dt;
    At += Rate * Dt;
    Pose(float(Clock));
    const Mat& R = Turn[Chest];
    const FVector3d P = Place[Chest] + Apply(R, Pivot - Joints[Chest].Head);
    afterform::Triple Linear{};
    afterform::Matrix Affine{};
    if (History >= 2)
    {
        const double K = 1. / (double(Dt) * Dt);
        const FVector3d Acc = (P - LastPlace[0] * 2. + LastPlace[1]) * K + FVector3d(0, 0, 980.665);
        for (int I = 0; I < 3; ++I)
        {
            Linear[I] = -(R[I] * Acc.X + R[3 + I] * Acc.Y + R[6 + I] * Acc.Z) + (I == 2 ? 980.665 : 0);
            for (int J = 0; J < 3; ++J)
                for (int M = 0; M < 3; ++M)
                    Affine[I * 3 + J] -=
                        R[M * 3 + I] * (R[M * 3 + J] - 2 * LastTurn[0][M * 3 + J] + LastTurn[1][M * 3 + J]) * K;
        }
    }
    LastTurn[1] = LastTurn[0];
    LastPlace[1] = LastPlace[0];
    LastTurn[0] = R;
    LastPlace[0] = P;
    History = FMath::Min(History + 1, 2);
    if (Tug > 0 && --Tug == 0)
        LetGo();
    if (bFree)
    {
        Tissue.step(Dt, Linear, Affine);
        for (size_t I = 0; I < Offset.size(); ++I)
            if (Fade[I] > 0)
            {
                const auto O = Tissue.offset(unsigned(I));
                Offset[I] = {float(O[0]), float(O[1]), float(O[2])};
            }
    }
    else
    {
        afterform::Vec Shift[2];
        for (int32 S = 0; S < 2; ++S)
        {
            const FVector3d C = FVector3d(Rest[SkinIds[Apex[S]]]) - Pivot;
            double A[3];
            for (int I = 0; I < 3; ++I)
                A[I] = Linear[I] + Affine[I * 3] * C.X + Affine[I * 3 + 1] * C.Y + Affine[I * 3 + 2] * C.Z;
            LumpLoad[S].pressure({Smooth[S].x, -Smooth[S].y, Smooth[S].z});
            Shift[S] =
                Lumps[S].step(Dt, afterform::Vec{A[0], -A[1], A[2]} + LumpLoad[S].consume(Dt), {.68, .38, .4, .1});
        }
        for (size_t I = 0; I < Offset.size(); ++I)
        {
            const float B = af::ease((Rest[SkinIds[I]].X + 2) / 4);
            const auto V = Shift[0] * B + Shift[1] * (1 - B);
            Offset[I] = af::Point{float(V.x), float(-V.y), float(V.z)} * Fade[I];
        }
    }
    SkinBody();
    Skin.move(SkinPoints);
    if (bFree)
    {
        Hold();
        af::DrapeStep F;
        F.dt = Dt;
        F.substeps = 16;
        F.thickness = .3f;
        F.friction = .5f;
        F.buckling = 8;
        if (Held >= 0)
            Free.hold(Held, Local(HeldFrom + (HeldTo - HeldFrom).GetClampedToMaxSize(22.)));
        Free.advance(F, Skin, {}, {}, af::Threads{});
        for (size_t I = 0; I < Free.p.size(); ++I)
        {
            const auto& C = Free.contact[I];
            if (C.face < 0 || Free.load[I].sq() <= 0)
                continue;
            const af::Point L = Along(R, Free.load[I], true);
            for (int K = 0; K < 3; ++K)
                if (const unsigned Id = Skin.faces[C.face + K]; Fade[Id] > 0)
                    Tissue.push(Id,
                                {double(L.x * C.weight[K]), double(L.y * C.weight[K]), double(L.z * C.weight[K])});
        }
    }
    else
        StepOld();
    // The same ruler for both.
    const auto& Now = bFree ? Free.p : Old.p;
    auto Median = [&](const TArray<int32>& Ids)
    {
        TArray<float> G;
        for (int32 I : Ids)
            G.Add(10.f * Skin.nearest(Now[I], 12.f).distance);
        G.Sort();
        return G[G.Num() / 2];
    };
    SideMm = FMath::Lerp(SideMm, Median(Side), .15f);
    NeckMm = FMath::Lerp(NeckMm, Median(Neck), .15f);
    for (const auto& V : Now)
        if (!V.finite())
        {
            UE_LOG(LogTemp, Error, TEXT("COWL cloth lost at step %d"), Steps);
            Dress();
            return;
        }
    SolveMs = FMath::Lerp(SolveMs, float((FPlatformTime::Seconds() - From) * 1000.), .1f);
}

void FCowlStudy::StepOld()
{
    for (size_t I = 0; I < Old.anchor.size(); ++I)
    {
        const auto& T = Ties[int32(I)];
        auto& N = Old.anchor[I];
        const unsigned* Id = &Skin.faces[T.Hit.face];
        N.skin = af::Skin::blend(Skin.now, Id, T.Hit.weight);
        N.normal = af::Skin::blend(Skin.normal, Id, T.Hit.weight).unit({0, 0, 1});
        af::Point X, Y, Z;
        Frame(Skin, T.Hit.face, X, Y, Z);
        N.guide = N.skin + X * T.Local.x + Y * T.Local.y + Z * T.Local.z;
        if (T.Local.z > .6f)
        {
            // Too far out for one small triangle to steer. Follow the bones under it instead.
            FVector3d P = FVector3d::ZeroVector;
            for (int32 C = 0; C < 3; ++C)
            {
                const auto& W = Weights[SkinIds[Id[C]]];
                for (int32 K = 0; K < 4; ++K)
                    if (W.Amount[K] > 0)
                        P += (Place[W.Bone[K]]
                              + Apply(Turn[W.Bone[K]],
                                      FVector3d(T.Rest.x, T.Rest.y, T.Rest.z) - Joints[W.Bone[K]].Head))
                             * (W.Amount[K] * T.Hit.weight[C]);
            }
            N.guide = af::mix(N.guide, {float(P.X), float(P.Y), float(P.Z)}, af::sat(T.Local.z - .6f));
        }
    }
    af::Step F;
    if (Held >= 0)
        F.grab = {Held, Local(HeldFrom + (HeldTo - HeldFrom).GetClampedToMaxSize(22.)), 1.f};
    for (int32 K = 0; K < 2; ++K)
        Old.advance(F);
    for (int32 S = 0; S < 2; ++S)
        Smooth[S] = af::mix(Smooth[S], Along(Turn[Chest], (Old.reaction[S] * 42.f).limit(1540.f), true),
                            1 - std::exp(-38 * Dt));
}

void FCowlStudy::Pull(int32 Id, const FVector& Target)
{
    // The skirt only, and never a point that already carries the dress.
    if (Id < 0 || Id >= int32(Cloth.size()) || Cloth[Id].z > 100)
        return;
    if (Held != Id)
    {
        LetGo();
        Held = Id;
        HeldFrom = World((bFree ? Free.p : Old.p)[Id]);
    }
    HeldTo = Target;
}
void FCowlStudy::LetGo()
{
    if (Held >= 0 && Free.p.size() == Cloth.size())
        Free.release(Held);
    Held = -1;
    Tug = 0;
}

void FCowlStudy::Tick(float RealDt)
{
    if (!bPaused)
    {
        // Drop time instead of falling behind: a slow machine sees slow motion, not a stall.
        Bank = FMath::Min(Bank + double(FMath::Clamp(RealDt, 0.f, .1f)), 2.2 * Dt);
        while (Bank >= Dt)
        {
            Bank -= Dt;
            Step();
        }
    }
    const float K = 1 - FMath::Exp(-6 * FMath::Clamp(RealDt, 0.f, .1f));
    const float Turns[] = {4, 4, 78, 176}, Spans[] = {142, 56, 142, 142}, Aims[] = {100, 118, 100, 100};
    ShowOrbit += FMath::FindDeltaAngleDegrees(ShowOrbit, Turns[View] + Orbit) * K;
    ShowSpan = FMath::Lerp(ShowSpan, Spans[View], K);
    ShowAim = FMath::Lerp(ShowAim, Aims[View] + Rise, K);
    if (Set.IsValid())
        Set->SetWorldRotation(FRotator(0, ShowOrbit, 0));
    Draw();
}

void FCowlStudy::Draw()
{
    if (!BodyMesh.IsValid() || !DressMesh.IsValid())
        return;
    TArray<FVector3d> Shift;
    Shift.Init(FVector3d::ZeroVector, Rest.Num());
    for (int32 I = 0; I < SkinIds.Num(); ++I)
        Shift[SkinIds[I]] = {Offset[I].x, Offset[I].y, Offset[I].z};
    BodyV.SetNumUninitialized(Rest.Num());
    for (int32 I = 0; I < Rest.Num(); ++I)
    {
        const auto& W = Weights[I];
        const FVector3d V = FVector3d(Rest[I]) + Shift[I];
        FVector3d R = FVector3d::ZeroVector;
        for (int32 K = 0; K < 4; ++K)
            if (W.Amount[K] > 0)
                R += (Place[W.Bone[K]] + Apply(Turn[W.Bone[K]], V - Joints[W.Bone[K]].Head)) * W.Amount[K];
        BodyV[I] = {R.X, -R.Y, R.Z};
    }
    const auto& P = bFree ? Free.p : Old.p;
    DressV.SetNumUninitialized(int32(P.size()));
    for (int32 I = 0; I < DressV.Num(); ++I)
        DressV[I] = World(P[I]);
    auto Normals = [](const TArray<FVector>& V, auto Count, auto Index, TArray<FVector>& N)
    {
        N.Init(FVector::ZeroVector, V.Num());
        for (int32 I = 0; I < Count; I += 3)
        {
            const int32 A = Index(I), B = Index(I + 1), C = Index(I + 2);
            const FVector F = (V[C] - V[A]).Cross(V[B] - V[A]);
            N[A] += F;
            N[B] += F;
            N[C] += F;
        }
        for (auto& Q : N)
            Q = Q.GetSafeNormal(1.e-12, FVector::UpVector);
    };
    // Mirroring Y reverses the winding, and Unreal's front faces are clockwise: the order stays.
    Normals(BodyV, BodyFaces.Num(), [&](int32 I) { return BodyFaces[I]; }, BodyN);
    Normals(DressV, int32(ClothFaces.size()), [&](int32 I) { return int32(ClothFaces[I]); }, DressN);
    Paint.SetNumUninitialized(DressV.Num());
    for (int32 I = 0; I < Paint.Num(); ++I)
    {
        FLinearColor C(.36f, .030f, .055f);
        if (bLoad)
        {
            const float L = bFree ? af::sat(Free.load[I].norm() * .01f / 5.f) : 0.f;
            C = L < .3f
                    ? FMath::Lerp(FLinearColor(.035f, .022f, .045f), FLinearColor(.55f, .05f, .12f), L / .3f)
                    : FMath::Lerp(FLinearColor(.55f, .05f, .12f), FLinearColor(1.f, .75f, .25f), (L - .3f) / .7f);
        }
        Paint[I] = C.ToFColor(false); // the material reads vertex colour as linear
    }
    TArray<FColor> Clay;
    if (!BodyMesh->GetNumSections())
    {
        Clay.Init(FLinearColor(.52f, .50f, .485f).ToFColor(false), BodyV.Num());
        TArray<int32> Faces;
        // The straps are drawn as cords. Three points across is enough to simulate one, not to show it.
        const bool Known =
            int32(Cloth.size()) == Ring * Rows + StrapRows * 6 && int32(ClothFaces.size()) > PanelFaces * 3;
        const int32 Shown = Known ? PanelFaces * 3 : int32(ClothFaces.size());
        for (int32 I = 0; I < Shown; ++I)
            Faces.Add(int32(ClothFaces[I]));
        BodyMesh->CreateMeshSection(0, BodyV, BodyFaces, BodyN, {}, Clay, {}, false);
        DressMesh->CreateMeshSection(0, DressV, Faces, DressN, {}, Paint, {}, false);
        if (Known)
        {
            Cords();
            TArray<FColor> Trim;
            Trim.Init(FLinearColor(.30f, .022f, .042f).ToFColor(false), CordV.Num());
            DressMesh->CreateMeshSection(1, CordV, CordFaces, CordN, {}, Trim, {}, false);
        }
        return;
    }
    BodyMesh->UpdateMeshSection(0, BodyV, BodyN, {}, Clay, {});
    DressMesh->UpdateMeshSection(0, DressV, DressN, {}, Paint, {});
    if (DressMesh->GetNumSections() > 1)
    {
        Cords();
        DressMesh->UpdateMeshSection(1, CordV, CordN, {}, {}, {});
    }
}

// Two round straps and a rolled edge along the neckline.
void FCowlStudy::Cords()
{
    CordV.Reset();
    CordN.Reset();
    const bool First = CordFaces.IsEmpty();
    auto Tube = [&](TArray<FVector>& Path, float Radius, bool Closed)
    {
        const int32 N = Path.Num(), Base = CordV.Num();
        // The trim must stay on the edge it finishes, or skin shows between the two.
        for (int32 Pass = 0; Pass < (Closed ? 0 : 4); ++Pass)
        {
            const TArray<FVector> Was = Path;
            for (int32 I = 1; I < N - 1; ++I)
                Path[I] = (Was[I - 1] + Was[I] * 2 + Was[I + 1]) * .25;
        }
        FVector Up = FVector::ZeroVector;
        for (int32 I = 1; !Closed && I < N - 1; ++I)
        {
            // Smoothing cuts corners. Lift the cord back out of the skin.
            const auto Hit = Skin.nearest(Local(Path[I]), 4.f);
            if (Hit.face >= 0)
            {
                const unsigned* Id = &Skin.faces[Hit.face];
                const FVector On = World(af::Skin::blend(Skin.now, Id, Hit.weight));
                const FVector Out = World(af::Skin::blend(Skin.normal, Id, Hit.weight)).GetSafeNormal();
                const double Gap = (Path[I] - On).Dot(Out);
                if (Gap < Radius)
                    Path[I] += Out * (Radius - Gap);
            }
        }
        for (int32 I = 0; I < N; ++I)
        {
            const FVector T = (Path[Closed ? (I + 1) % N : FMath::Min(I + 1, N - 1)]
                               - Path[Closed ? (I + N - 1) % N : FMath::Max(I - 1, 0)])
                                  .GetSafeNormal();
            if (Up.IsZero())
                Up = FMath::Abs(T.Z) < .8 ? FVector::UpVector : FVector::RightVector;
            Up = (Up - T * Up.Dot(T)).GetSafeNormal(1.e-12, FVector::UpVector);
            const FVector Across = T.Cross(Up);
            for (int32 K = 0; K < CordSides; ++K)
            {
                const double A = 2 * UE_DOUBLE_PI * K / CordSides;
                const FVector Q = Up * FMath::Cos(A) + Across * FMath::Sin(A);
                CordV.Add(Path[I] + Q * Radius);
                CordN.Add(Q);
            }
        }
        if (First)
            for (int32 I = 0; I < (Closed ? N : N - 1); ++I)
                for (int32 K = 0; K < CordSides; ++K)
                {
                    const int32 J = (I + 1) % N, L = (K + 1) % CordSides;
                    const int32 A = Base + I * CordSides + K, B = Base + I * CordSides + L;
                    const int32 C = Base + J * CordSides + K, D = Base + J * CordSides + L;
                    CordFaces.Append({A, C, B, B, C, D});
                }
    };
    for (int32 S = 0; S < 2; ++S)
    {
        TArray<FVector> Path = {DressV[StrapEnds[S][0]]};
        for (int32 K = 0; K < StrapRows; ++K)
            Path.Add(DressV[Ring * Rows + (S * StrapRows + K) * 3 + 1]);
        Path.Add(DressV[StrapEnds[S][1]]);
        Tube(Path, .26f, false);
    }
    TArray<FVector> Edge(DressV.GetData(), Ring);
    Tube(Edge, .16f, true);
}

void FCowlStudy::Camera(FMinimalViewInfo& V, float Aspect) const
{
    const FVector Aim = Studio + FVector(0, View < 2 ? 16 : 2, ShowAim);
    const FRotator From(-9.f, ShowOrbit - 90.f, 0.f);
    constexpr float Half = .19f;
    V.Location = Aim - From.Vector() * (ShowSpan * .5f / Half);
    V.Rotation = From;
    V.FOV = 2.f * FMath::RadiansToDegrees(FMath::Atan(Half * Aspect));
    V.AspectRatioAxisConstraint = EAspectRatioAxisConstraint::AspectRatio_MaintainXFOV;
    V.bConstrainAspectRatio = false;
    V.PerspectiveNearClipPlane = 3.f;
    V.PostProcessBlendWeight = 1;
    auto& PP = V.PostProcessSettings;
    PP.bOverride_DynamicGlobalIlluminationMethod = true;
    PP.DynamicGlobalIlluminationMethod = EDynamicGlobalIlluminationMethod::None;
    PP.bOverride_ReflectionMethod = true;
    PP.ReflectionMethod = EReflectionMethod::None;
    PP.bOverride_AutoExposureMethod = true;
    PP.AutoExposureMethod = AEM_Manual;
    PP.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
    PP.AutoExposureApplyPhysicalCameraExposure = false;
    PP.bOverride_AutoExposureBias = true;
    PP.AutoExposureBias = 0;
    PP.bOverride_VignetteIntensity = true;
    PP.VignetteIntensity = .3f;
    PP.bOverride_MotionBlurAmount = true;
    PP.MotionBlurAmount = 0;
}

FString FCowlStudy::Readout() const
{
    return FString::Printf(TEXT("%s    sides %.1f mm    middle %.1f mm    %.1f ms"),
                           bFree ? TEXT("Free") : TEXT("Guided"), SideMm, NeckMm, SolveMs);
}
FString FCowlStudy::Status() const
{
    const auto& P = bFree ? Free.p : Old.p;
    float Hem = 0;
    if (P.size() == Cloth.size())
        for (size_t I = 0; I < P.size(); ++I)
            if (Cloth[I].z < 62)
                Hem = FMath::Max(Hem, (P[I] - Cloth[I]).norm());
    return FString::Printf(TEXT("Cowl | %s | %s | %s | %s | step %d | lean %.1f side %.1f twist %.1f | sides %.1f "
                                "mm | middle %.1f mm | "
                                "hem %.1f cm | %s | %.1f ms"),
                           bFree ? TEXT("new") : TEXT("released"), Views[View],
                           bPaused ? TEXT("paused") : TEXT("playing"), bMoving ? TEXT("moving") : TEXT("posed"),
                           Steps, At.X, At.Y, At.Z, SideMm, NeckMm, Hem,
                           Held >= 0 ? TEXT("pulling") : TEXT("loose"), SolveMs);
}

bool FCowlStudy::Command(const FString& Name, const FString& Target)
{
    if (Name == TEXT("cowl_view"))
    {
        int32 Id = 0;
        while (Id < 4 && Target != Views[Id])
            ++Id;
        if (Id < 4)
        {
            View = Id;
            Orbit = Rise = 0;
        }
        else if (Target == TEXT("load") || Target == TEXT("fabric"))
            bLoad = Target == TEXT("load");
        else if (Target == TEXT("hud") || Target == TEXT("clean"))
            bHud = Target == TEXT("hud");
        else
            return false;
    }
    else if (Name == TEXT("cowl_pose"))
    {
        const TMap<FString, FVector> Poses = {{TEXT("upright"), {0, 0, 0}},       {TEXT("forward"), {32, 0, 0}},
                                              {TEXT("back"), {-9, 0, 0}},         {TEXT("left"), {8, 15, 0}},
                                              {TEXT("right"), {8, -15, 0}},       {TEXT("twist_left"), {10, 0, 24}},
                                              {TEXT("twist_right"), {10, 0, -24}}};
        if (Target == TEXT("move"))
            bMoving = true;
        else if (const auto* P = Poses.Find(Target))
        {
            bMoving = false;
            Want = *P;
        }
        else
            return false;
    }
    else if (Name == TEXT("cowl_tug"))
    {
        const double X = Target == TEXT("left") ? 1 : Target == TEXT("right") ? -1 : 0;
        if (!X && Target != TEXT("front"))
            return false;
        const auto& P = bFree ? Free.p : Old.p;
        int32 Best = 0;
        float Far = -1.e9f;
        for (size_t I = 0; I < Cloth.size(); ++I)
            if (Cloth[I].z < 66)
                if (const float D = X ? float(X) * P[I].x : -P[I].y - .5f * std::abs(P[I].x); D > Far)
                {
                    Far = D;
                    Best = int32(I);
                }
        LetGo();
        Pull(Best, World(P[Best]) + FVector(X * 18, X ? 0 : 18, 5));
        Tug = 55;
    }
    else if (Name == TEXT("cowl"))
    {
        if (Target == TEXT("new") || Target == TEXT("released"))
        {
            const FVector Keep = Want;
            const bool Moving = bMoving;
            bFree = Target == TEXT("new");
            if (!Dress())
                return false;
            Want = Keep;
            bMoving = Moving;
        }
        else if (Target == TEXT("pause") || Target == TEXT("play"))
            bPaused = Target == TEXT("pause");
        else if (Target == TEXT("reset"))
            return Dress();
        else if (Target == TEXT("return"))
            bExit = true;
        else if (Target != TEXT("open"))
            return false;
    }
    else
        return false;
    return true;
}
void FCowlStudy::Action(int32 Id)
{
    const TCHAR* Poses[] = {TEXT("move"), TEXT("upright"), TEXT("forward"), TEXT("left"), TEXT("right")};
    if (Id >= 100 && Id < 104)
        Command(TEXT("cowl_view"), Views[Id - 100]);
    else if (Id >= 110 && Id < 115)
        Command(TEXT("cowl_pose"), Poses[Id - 110]);
    else if (Id == 120)
        Command(TEXT("cowl"), bFree ? TEXT("released") : TEXT("new"));
    else if (Id == 121)
        bLoad = !bLoad;
    else if (Id == 122)
        bPaused = !bPaused;
    else if (Id == 123)
        Dress();
    else if (Id == 124)
        bExit = true;
}

void FCowlStudy::Input(APlayerController* PC)
{
    auto Tap = [PC](FKey Key) { return PC->WasInputKeyJustPressed(Key); };
    const TPair<FKey, int32> Keys[] = {{EKeys::One, 100},    {EKeys::Two, 101},      {EKeys::Three, 102},
                                       {EKeys::Four, 103},   {EKeys::M, 110},        {EKeys::B, 120},
                                       {EKeys::L, 121},      {EKeys::SpaceBar, 122}, {EKeys::R, 123},
                                       {EKeys::Escape, 124}, {EKeys::F1, 124}};
    for (const auto& Key : Keys)
        if (Tap(Key.Key))
            Action(Key.Value);
    if (Tap(EKeys::H))
        bHud = !bHud;
    if (Tap(EKeys::P))
        Lab.SaveStill();
    const FVector Lean(PC->IsInputKeyDown(EKeys::Down) - PC->IsInputKeyDown(EKeys::Up),
                       PC->IsInputKeyDown(EKeys::Right) - PC->IsInputKeyDown(EKeys::Left),
                       PC->IsInputKeyDown(EKeys::PageUp) - PC->IsInputKeyDown(EKeys::PageDown));
    if (!Lean.IsZero())
    {
        bMoving = false;
        Want = (Want + Lean * FVector(50, 36, 60) * PC->GetWorld()->GetDeltaSeconds())
                   .BoundToBox(FVector(-10, -16, -26), FVector(36, 16, 26));
    }
    PC->bShowMouseCursor = bHud;
    float X = 0, Y = 0;
    const bool Down = PC->IsInputKeyDown(EKeys::LeftMouseButton),
               Right = PC->IsInputKeyDown(EKeys::RightMouseButton);
    if (!PC->GetMousePosition(X, Y))
    {
        if (bDown && !Down && !Tug)
            LetGo();
        bDown = Down;
        bRight = bDragBody = false;
        return;
    }
    Lab.Mouse = {X / Lab.ControlScale, Y / Lab.ControlScale};
    const bool Pressed = Down && !bDown;
    bool Panel = false;
    if (bHud)
        for (const auto& Hit : Lab.Hits)
            if (Lab.Mouse.X >= Hit.X && Lab.Mouse.X <= Hit.X + Hit.W && Lab.Mouse.Y >= Hit.Y
                && Lab.Mouse.Y <= Hit.Y + Hit.H)
            {
                Panel = true;
                if (Pressed && Hit.Id != INDEX_NONE)
                    Action(Hit.Id);
                break;
            }
    FVector Eye, Ray;
    if (!Panel && PC->DeprojectScreenPositionToWorld(X, Y, Eye, Ray))
    {
        Eye -= Studio;
        if (Pressed)
        {
            // Nearest skirt point to the pointer, on the side that faces the lens.
            const auto& P = bFree ? Free.p : Old.p;
            int32 Best = -1;
            double Score = 3.5;
            for (size_t I = 0; I < Cloth.size(); ++I)
                if (Cloth[I].z < 100)
                {
                    const FVector D = World(P[I]) - Eye;
                    const double Miss = (D - Ray * D.Dot(Ray)).Size();
                    if (Miss < Score && DressN.IsValidIndex(int32(I)) && DressN[int32(I)].Dot(Ray) < 0)
                    {
                        Score = Miss;
                        Best = int32(I);
                    }
                }
            bDragBody = Best < 0;
            if (Best >= 0)
            {
                Pull(Best, World(P[Best]));
                HeldDepth = (World(P[Best]) - Eye).Dot(Ray);
            }
        }
        else if (Down && Held >= 0 && !Tug)
            Pull(Held, Eye + Ray * HeldDepth);
    }
    if (Down && bDown && bDragBody && Held < 0)
    {
        bMoving = false;
        Want = (Want + FVector((Y - LastY) * .16, (X - LastX) * .10, 0))
                   .BoundToBox(FVector(-10, -16, -26), FVector(36, 16, 26));
    }
    if (Right && bRight)
    {
        Orbit -= (X - LastX) * .35f;
        Rise = FMath::Clamp(Rise + (Y - LastY) * .12f, -45.f, 40.f);
    }
    if (!Down)
    {
        if (!Tug)
            LetGo();
        bDragBody = false;
    }
    LastX = X;
    LastY = Y;
    bDown = Down;
    bRight = Right;
}
