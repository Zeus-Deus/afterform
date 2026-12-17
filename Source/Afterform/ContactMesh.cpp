#include "ContactMesh.h"
#include "Components/SkeletalMeshComponent.h"
#include "Misc/Paths.h"
#include "Misc/FileHelper.h"
#include "Serialization/MemoryReader.h"

bool FContactMesh::Load(const FString& Name)
{
    TArray<uint8> Bytes;
    if (!FFileHelper::LoadFileToArray(Bytes,
                                      *(FPaths::ProjectContentDir() / TEXT("Motion") / (Name + TEXT(".afc"))))
        || Bytes.Num() < 24)
        return false;
    FMemoryReader Ar(Bytes, true);
    uint32 Magic = 0;
    int32 N = 0, Indices = 0, M = 0, Source = 0;
    Ar << Magic << N << Indices << M << Source << SoleCm;
    if (Magic != 0x31434641 || N < 4 || N > 100000 || Indices < 3 || Indices > 600000 || Indices % 3 || M != 36
        || Source < 1 || !FMath::IsFinite(SoleCm))
        return false;
    if (Bytes.Num() < 24 + 32 * N + 4 * Indices)
        return false;
    static_assert(sizeof(FVector3f) == 12);
    Ref.SetNum(N);
    Posed.SetNum(N);
    Skin.SetNum(N);
    Activity.SetNum(N);
    Shapes.SetNum(M);
    Triangles.SetNum(Indices);
    Ar.Serialize(Ref.GetData(), 12 * N);
    for (auto& S : Skin)
        Ar.Serialize(S.Bone, 4);
    for (auto& S : Skin)
    {
        Ar.Serialize(S.Weight, 16);
        for (int J = 0; J < 4; ++J)
            if (S.Bone[J] >= 20 || !FMath::IsFinite(S.Weight[J]))
                return false;
    }
    Ar.Serialize(Triangles.GetData(), 4 * Indices);
    for (int I : Triangles)
        if (I < 0 || I >= N)
            return false;
    for (int I = 0; I < M; ++I)
    {
        auto& Shape = Shapes[I];
        char Label[25] = {};
        int K = 0;
        Ar.Serialize(Label, 24);
        Ar << K;
        Shape.Name = FName(UTF8_TO_TCHAR(Label));
        if (K < 0 || K > N || Ar.TotalSize() - Ar.Tell() < 16 * K)
            return false;
        Shape.Id.SetNum(K);
        Shape.Offset.SetNum(K);
        Ar.Serialize(Shape.Id.GetData(), 4 * K);
        Ar.Serialize(Shape.Offset.GetData(), 12 * K);
        for (int J = 0; J < K; ++J)
        {
            int ID = Shape.Id[J];
            if (!Activity.IsValidIndex(ID))
                return false;
            if (I >= 9)
            {
                auto& V = Activity[ID].Weights[(I - 9) / 3];
                V = FMath::Max(V, Shape.Offset[J].Size() / 4.f);
            }
        }
    }
    return Ar.AtEnd() && !Ar.IsError();
}
void FContactMesh::Update(const FStudioMotion& Rig, const TArray<FVector>& Position, const TArray<FQuat>& Rotations,
                          USkeletalMeshComponent* Mesh)
{
    if (Position.Num() != 20 || Rotations.Num() != 20 || !Mesh)
        return;
    Buffer = Ref;
    for (const auto& Shape : Shapes)
    {
        float Alpha = Mesh->GetMorphTarget(Shape.Name);
        if (FMath::Abs(Alpha) < .00001f)
            continue;
        for (int j = 0; j < Shape.Id.Num(); ++j)
            Buffer[Shape.Id[j]] += Shape.Offset[j] * Alpha;
    }
    FQuat4f Q[20];
    FVector3f T[20];
    const FTransform CM = Mesh->GetComponentTransform();
    for (int I = 0; I < 20; ++I)
    {
        Q[I] = FQuat4f(CM.GetRotation() * Rotations[I]);
        T[I] = FVector3f(CM.TransformPosition(Position[I])) - Q[I].RotateVector(FVector3f(Rig.Joints[I].Rest));
    }
    for (int i = 0; i < Buffer.Num(); ++i)
    {
        FVector3f P(0.f);
        const auto& Vertex = Skin[i];
        for (int j = 0; j < 4; ++j)
        {
            if (Vertex.Weight[j] < 1.e-5)
                continue;
            int k = Vertex.Bone[j];
            P += (T[k] + Q[k].RotateVector(Buffer[i])) * Vertex.Weight[j];
        }
        Posed[i] = P;
    }
}
FQuat FContactMesh::SurfaceFrame(const FSurfaceHit& H) const
{
    const int T = H.Tri;
    if (T < 0 || T + 2 >= Triangles.Num())
        return FQuat::Identity;
    const FVector A(Posed[Triangles[T]]), B(Posed[Triangles[T + 1]]), C(Posed[Triangles[T + 2]]);
    const FVector N = FVector::CrossProduct(B - A, C - A).GetSafeNormal();
    if (N.IsNearlyZero())
        return FQuat::Identity;
    return FRotationMatrix::MakeFromXZ(B - A, N).ToQuat().GetNormalized();
}
void FContactMesh::Follow(FSurfaceHit& H) const
{
    const int T = H.Tri;
    if (T < 0 || T + 2 >= Triangles.Num())
        return;
    const FVector A(Posed[Triangles[T]]), B(Posed[Triangles[T + 1]]), C(Posed[Triangles[T + 2]]);
    H.Point = A * H.Bary.X + B * H.Bary.Y + C * H.Bary.Z;
    FVector N = FVector::CrossProduct(B - A, C - A).GetSafeNormal();
    if (N.Dot(H.Normal) < 0.)
        N *= -1.;
    H.Normal = N;
}
FSurfaceHit FContactMesh::Pick(const FVector& Eye, const FVector& Dir) const
{
    FSurfaceHit H;
    double Best = 1.e7;
    for (int i = 0; i + 2 < Triangles.Num(); i += 3)
    {
        const FVector A(Posed[Triangles[i]]), U = FVector(Posed[Triangles[i + 1]]) - A,
                                              V = FVector(Posed[Triangles[i + 2]]) - A;
        const FVector Perp = FVector::CrossProduct(Dir, V);
        const double Det = U.Dot(Perp);
        if (FMath::Abs(Det) < 1.e-8)
            continue;
        const FVector D = Eye - A;
        const double a = D.Dot(Perp) / Det;
        if (a < 0. || a > 1.)
            continue;
        const FVector Q = FVector::CrossProduct(D, U);
        const double b = Dir.Dot(Q) / Det;
        if (b < 0. || a + b > 1.)
            continue;
        const double s = V.Dot(Q) / Det;
        if (s < 0. || s >= Best)
            continue;
        H.Tri = i;
        Best = s;
        H.Bary = {1. - a - b, a, b};
        H.Normal = -Dir;
    }
    if (H.Valid())
    {
        Follow(H);
        for (int k = 0; k < 9; ++k)
        {
            float a = 0;
            for (int j = 0; j < 3; ++j)
                a += H.Bary[j] * Activity[Triangles[H.Tri + j]].Weights[k];
            if (a > H.Mobility && a > .025f)
            {
                H.Region = k;
                H.Mobility = a;
            }
        }
    }
    return H;
}
