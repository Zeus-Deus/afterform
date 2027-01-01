#include "AfterformDrapeComponent.h"
#include "AFConvert.h"
#include "AFCorners.h"
#include "AfterformThreads.h"
#include "Animation/MorphTarget.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/Actor.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformTime.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Rendering/SkeletalMeshLODRenderData.h"
#include "Rendering/SkeletalMeshRenderData.h"

namespace
{
bool Refuse(const TCHAR* Why)
{
    UE_LOG(LogTemp, Warning, TEXT("Afterform Drape: %s"), Why);
    return false;
}
// Merge vertices that share a cell and face the same way, so a thin limb keeps both its sides.
void Thin(const TArray<FVector3f>& Points, const TArray<FVector3f>& Facing, const TArray<int32>& Faces, float Cell,
          TArray<int32>& Keep, TArray<int32>& Out)
{
    TMap<FIntVector4, int32> Table;
    TArray<int32> Home;
    Home.Init(INDEX_NONE, Points.Num());
    Keep.Reset();
    Out.Reset();
    for (int32 I : Faces)
    {
        if (Home[I] != INDEX_NONE)
            continue;
        const FVector3f P = Points[I] / Cell, N = Facing[I];
        const FVector3f A = N.GetAbs();
        const int32 Axis = A.X > A.Y && A.X > A.Z ? 0 : A.Y > A.Z ? 1 : 2;
        const FIntVector4 Key(FMath::FloorToInt32(P.X), FMath::FloorToInt32(P.Y), FMath::FloorToInt32(P.Z),
                              Axis * 2 + (N[Axis] > 0));
        if (const int32* Found = Table.Find(Key))
            Home[I] = *Found;
        else
        {
            Home[I] = Keep.Add(I);
            Table.Add(Key, Home[I]);
        }
    }
    for (int32 F = 0; F < Faces.Num(); F += 3)
    {
        const int32 A = Home[Faces[F]], B = Home[Faces[F + 1]], C = Home[Faces[F + 2]];
        if (A != B && B != C && A != C)
            Out.Append({A, B, C});
    }
}
} // namespace

UAfterformDrapeComponent::UAfterformDrapeComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.TickGroup = TG_PostPhysics;
}
void UAfterformDrapeComponent::BeginPlay()
{
    Super::BeginPlay();
    if (bAutoBind && !PatternName.IsEmpty() && GetOwner())
        Fit(GetOwner()->FindComponentByClass<USkeletalMeshComponent>(), PatternName, Material);
}
void UAfterformDrapeComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    if (IsValid(Surface))
        Surface->DestroyComponent();
    Surface = nullptr;
    Super::EndPlay(Reason);
}

af::Point UAfterformDrapeComponent::Local(const FVector& World) const
{
    return af::point(World - Origin);
}

// The wearer's triangles near the garment, welded across texture seams and thinned to the budget.
bool UAfterformDrapeComponent::ReadBody(const USkeletalMesh& Mesh, const FBox3f& Around, FBodyMesh& Out) const
{
    const FSkeletalMeshRenderData* Data = Mesh.GetResourceForRendering();
    if (!Data || !Data->LODRenderData.Num())
        return Refuse(TEXT("the wearer's mesh has no render data"));
    const auto& Lod = Data->LODRenderData[FMath::Clamp(BodyLOD, 0, Data->LODRenderData.Num() - 1)];
    const auto& Source = Lod.StaticVertexBuffers.PositionVertexBuffer;
    const FSkinWeightVertexBuffer* Weights = Lod.GetSkinWeightVertexBuffer();
#if !WITH_EDITOR
    if (!Weights || !Weights->GetNeedsCPUAccess())
        return Refuse(TEXT("turn on Allow CPU Access in the wearer's mesh LOD settings, then cook again"));
#endif
    TArray<uint32> Index;
    Lod.MultiSizeIndexContainer.GetIndexBuffer(Index);
    const int32 Count = int32(Source.GetNumVertices());
    if (!Weights || !Count || Index.Num() < 3 || !Source.GetVertexData()
        || int32(Weights->GetNumVertices()) != Count)
        return Refuse(TEXT("the wearer's vertices cannot be read"));

    const auto& Ref = Mesh.GetRefSkeleton();
    TBitArray<> Skip(false, Ref.GetNum());
    for (int32 B = 0; B < Ref.GetNum(); ++B)
    {
        const int32 Parent = Ref.GetParentIndex(B);
        Skip[B] = IgnoreBones.Contains(Ref.GetBoneName(B)) || (Parent >= 0 && Skip[Parent]);
    }
    TArray<int32> Weld;
    TArray<FVector3f> Points;
    TArray<FSkinPoint> Skinned;
    TArray<int32> First; // the render vertex each welded point came from
    TBitArray<> Drop;
    TMap<FIntVector, int32> Seen;
    Weld.SetNumUninitialized(Count);
    for (const auto& Section : Lod.RenderSections)
        for (uint32 I = Section.BaseVertexIndex;
             I < Section.BaseVertexIndex + Section.NumVertices && int32(I) < Count; ++I)
        {
            const FVector3f P = Source.VertexPosition(I);
            const FIntVector Key(FMath::RoundToInt32(P.X * 200), FMath::RoundToInt32(P.Y * 200),
                                 FMath::RoundToInt32(P.Z * 200));
            if (const int32* Found = Seen.Find(Key))
            {
                Weld[I] = *Found;
                continue;
            }
            // The four strongest bones are plenty for a contact surface.
            FSkinPoint V{P, {}, {}};
            const FSkinWeightInfo Info = Weights->GetVertexSkinWeights(I);
            for (int32 K = 0; K < MAX_TOTAL_INFLUENCES; ++K)
            {
                const float W = Info.InfluenceWeights[K];
                if (W <= 0 || !Section.BoneMap.IsValidIndex(Info.InfluenceBones[K]))
                    continue;
                int32 Low = 0;
                for (int32 J = 1; J < 4; ++J)
                    if (V.Weight[J] < V.Weight[Low])
                        Low = J;
                if (W > V.Weight[Low])
                {
                    V.Weight[Low] = W;
                    V.Bone[Low] = Section.BoneMap[Info.InfluenceBones[K]];
                }
            }
            const float Sum = V.Weight[0] + V.Weight[1] + V.Weight[2] + V.Weight[3];
            int32 Main = 0;
            for (int32 J = 0; J < 4; ++J)
            {
                V.Weight[J] = Sum > 0 ? V.Weight[J] / Sum : float(J == 0);
                if (V.Weight[J] > V.Weight[Main])
                    Main = J;
            }
            Weld[I] = Points.Add(P);
            First.Add(int32(I));
            Seen.Add(Key, Weld[I]);
            Skinned.Add(V);
            Drop.Add(Skip[V.Bone[Main]]);
        }

    TArray<FVector3f> Facing;
    Facing.Init(FVector3f::ZeroVector, Points.Num());
    TArray<int32> Faces;
    double Volume = 0;
    for (int32 F = 0; F + 2 < Index.Num(); F += 3)
    {
        const int32 A = Weld[Index[F]], B = Weld[Index[F + 1]], C = Weld[Index[F + 2]];
        if (A == B || B == C || A == C)
            continue;
        const FVector3f N = (Points[B] - Points[A]).Cross(Points[C] - Points[A]);
        Volume += N.Dot(Points[A]);
        Facing[A] += N;
        Facing[B] += N;
        Facing[C] += N;
        if (!Drop[A] && !Drop[B] && !Drop[C]
            && (Around.IsInside(Points[A]) || Around.IsInside(Points[B]) || Around.IsInside(Points[C])))
            Faces.Append({A, B, C});
    }
    for (auto& N : Facing)
        N.Normalize();
    if (Faces.IsEmpty())
        return Refuse(TEXT("no part of the wearer is near the garment, check that it was fitted to this mesh"));
    TArray<int32> Keep, Thinned;
    const int32 Limit = FMath::Clamp(BodyTriangles, 500, 60000) * 3;
    float Cell = .05f;
    Thin(Points, Facing, Faces, Cell, Keep, Thinned);
    while (Thinned.Num() > Limit && Cell < 20)
    {
        Cell = FMath::Max(Cell * 1.2f, .3f);
        Thin(Points, Facing, Faces, Cell, Keep, Thinned);
    }
    // Thinning cuts corners. Lift the contact surface until it covers the skin it stands in for.
    TArray<FVector3f> Lift;
    Lift.Init(FVector3f::ZeroVector, Keep.Num());
    {
        const bool bInward = Volume < 0;
        std::vector<af::Point> Flat;
        std::vector<unsigned> Ids;
        for (int32 I : Keep)
            Flat.push_back({Points[I].X, Points[I].Y, Points[I].Z});
        for (int32 F = 0; F < Thinned.Num(); F += 3)
            for (int32 K : {0, bInward ? 2 : 1, bInward ? 1 : 2})
                Ids.push_back(unsigned(Thinned[F + K]));
        af::Skin Thin;
        Thin.cell = FMath::Max(Cell * 1.4f, 1.f);
        Thin.bind(Flat, Ids);
        if (!Ids.empty())
        {
            TArray<float> Need;
            Need.Init(0.f, Keep.Num());
            for (int32 I : TSet<int32>(Faces))
            {
                const af::Point P{Points[I].X, Points[I].Y, Points[I].Z};
                const auto Hit = Thin.nearest(P, Cell * 2);
                if (Hit.face < 0)
                    continue;
                const unsigned* Id = &Thin.faces[size_t(Hit.face)];
                const af::Point N = af::Skin::blend(Thin.normal, Id, Hit.weight).unit({0, 0, 1});
                const float Proud = FMath::Min((P - af::Skin::blend(Thin.now, Id, Hit.weight)).dot(N), .6f);
                for (int32 K = 0; K < 3; ++K)
                    Need[Id[K]] = FMath::Max(Need[Id[K]], Proud);
            }
            for (int32 I = 0; I < Keep.Num(); ++I)
                Lift[I] = FVector3f(af::vector(Thin.normal[I].unit({0, 0, 1}))) * Need[I];
        }
    }
    for (int32 I = 0; I < Keep.Num(); ++I)
        Skinned[Keep[I]].Rest += Lift[I];
    TMap<uint32, int32> Kept;
    for (int32 I : Keep)
        Kept.Add(uint32(First[I]), Out.Points.Add(Skinned[I]));
    // Body sliders, breathing and tissue are morph targets. Contact has to follow them too.
    for (const auto& Morph : Mesh.GetMorphTargets())
    {
        if (!Morph)
            continue;
        FShape Shape;
        Shape.Name = Morph->GetFName();
        // An empty morph never reports its end in editor builds, so ask for the count first.
        const int32 Level = FMath::Clamp(BodyLOD, 0, Data->LODRenderData.Num() - 1);
        if (Morph->GetNumDeltasForLOD(Level) <= 0)
            continue;
        for (auto It = Morph->GetDeltaIteratorForLOD(Level); !It.AtEnd(); ++It)
            if (const int32* I = Kept.Find(It->SourceIdx); I && It->PositionDelta.SizeSquared() > 1.e-6f)
                Shape.Moves.Emplace(*I, It->PositionDelta);
        if (Shape.Moves.Num())
            Out.Shapes.Add(MoveTemp(Shape));
    }
    // Unreal winds faces clockwise and the solver wants outward normals. The volume settles which way.
    const bool bFlip = Volume < 0;
    for (int32 F = 0; F < Thinned.Num(); F += 3)
        for (int32 K : {0, bFlip ? 2 : 1, bFlip ? 1 : 2})
            Out.Faces.push_back(unsigned(Thinned[F + K]));
    return !Out.Faces.empty();
}

bool UAfterformDrapeComponent::Fit(USkeletalMeshComponent* Wearer, const FString& Name,
                                   UMaterialInterface* SurfaceMaterial)
{
    if (!GetOwner() || !IsValid(Wearer) || !Wearer->GetSkeletalMeshAsset())
        return Refuse(TEXT("no skeletal mesh to dress"));
    if (!SurfaceMaterial)
        return Refuse(TEXT("assign a material"));
    if (Name.IsEmpty() || Name.Len() > 64
        || Name.GetCharArray().ContainsByPredicate(
            [](TCHAR C) { return C != 0 && !FChar::IsAlnum(C) && C != '_' && C != '-'; }))
        return Refuse(TEXT("the pattern name must be a file stem of letters, digits, _ or -"));
    const FString Path = FPaths::ProjectContentDir() / TEXT("Motion") / (Name + TEXT(".afw"));
    const int64 Size = IFileManager::Get().FileSize(*Path);
    TArray<uint8> Bytes;
    af::Pattern Pattern;
    if (Size <= 0 || Size > 9 * 1024 * 1024 || !FFileHelper::LoadFileToArray(Bytes, *Path)
        || !Pattern.parse(Bytes.GetData(), Bytes.Num()))
        return Refuse(*FString::Printf(TEXT("%s is missing or damaged"), *Path));
    const FString Side = FPaths::ChangeExtension(Path, TEXT("afu"));
    const bool bIslands = IFileManager::Get().FileExists(*Side);
    if (bIslands
        && (IFileManager::Get().FileSize(*Side) != 8 + int64(Pattern.indices.size()) * 8
            || !FFileHelper::LoadFileToArray(Bytes, *Side)))
        return Refuse(TEXT("the .afu file does not belong to this pattern"));
    af::Corners Draw;
    if (!Draw.build(Pattern, bIslands ? Bytes.GetData() : nullptr, bIslands ? Bytes.Num() : 0))
        return Refuse(TEXT("the texture coordinates cannot be read"));

    const auto& Ref = Wearer->GetSkeletalMeshAsset()->GetRefSkeleton();
    TArray<FTransform> Rest;
    TArray<FTransform3f> Inverse;
    for (int32 J = 0; J < Ref.GetNum(); ++J)
    {
        const int32 Parent = Ref.GetParentIndex(J);
        const auto& Bone = Ref.GetRefBonePose()[J];
        Rest.Add(Parent >= 0 ? Bone * Rest[Parent] : Bone);
        Inverse.Add(FTransform3f(Rest[J].Inverse()));
    }
    TArray<int32> Joint;
    for (const auto& Label : Pattern.bones)
    {
        Joint.Add(Ref.FindBoneIndex(FName(UTF8_TO_TCHAR(Label.c_str()))));
        if (Joint.Last() == INDEX_NONE)
            return Refuse(*FString::Printf(TEXT("the wearer has no bone called %s"), UTF8_TO_TCHAR(Label.c_str())));
    }

    std::vector<af::Point> Points;
    TArray<FSkinPoint> Skinned;
    TArray<int32> Fixed;
    FBox3f Around(ForceInit);
    for (const auto& V : Pattern.vertices)
    {
        FSkinPoint S{{V.rest.x, V.rest.y, V.rest.z}, {}, {}};
        for (int32 K = 0; K < 4; ++K)
        {
            S.Bone[K] = Joint[V.joint[K]];
            S.Weight[K] = V.weight[K];
        }
        if (V.pin > .5f)
            Fixed.Add(int32(Points.size()));
        Points.push_back(V.rest);
        Skinned.Add(S);
        Around += S.Rest;
    }
    if (Fixed.IsEmpty())
        return Refuse(TEXT("nothing holds the garment up, paint AF_Pin where it is attached"));
    af::Drape Next;
    // Bending gives in cm per dyn: limp silk folds a thousand times more easily than canvas.
    const float Bend = .3f * FMath::Pow(.001f, FMath::Clamp(Stiffness, 0.f, 1.f));
    if (!Next.build(Points, Pattern.indices, FMath::Clamp(WeightGsm, 20.f, 1000.f) * 1.e-4f, 1.e-5f, Bend))
        return Refuse(TEXT("the garment has empty triangles or repeated points"));
    // Every patch of pinned points is one attachment. Many small ones are treated as a single band.
    TMap<int32, int32> Group;
    for (int32 I : Fixed)
        Group.Add(I, I);
    for (bool bAgain = true; bAgain;)
    {
        bAgain = false;
        for (const auto& L : Next.links())
        {
            int32 *A = Group.Find(int32(L.a)), *B = Group.Find(int32(L.b));
            if (A && B && *A != *B)
            {
                *A = *B = FMath::Min(*A, *B);
                bAgain = true;
            }
        }
    }
    TMap<int32, std::vector<unsigned>> Patches;
    for (const auto& Entry : Group)
        Patches.FindOrAdd(Entry.Value).push_back(unsigned(Entry.Key));
    if (Patches.Num() > 4)
        Next.tether(std::vector<unsigned>(Fixed.GetData(), Fixed.GetData() + Fixed.Num()));
    else
        for (const auto& Patch : Patches)
            Next.tether(Patch.Value);

    FBodyMesh Mesh;
    if (!ReadBody(*Wearer->GetSkeletalMeshAsset(), Around.ExpandBy(25.f), Mesh))
        return false;

    if (Driver)
        RemoveTickPrerequisiteComponent(Driver);
    Driver = Wearer;
    BoundMesh = Wearer->GetSkeletalMeshAsset();
    AddTickPrerequisiteComponent(Wearer);
    PatternName = Name;
    Material = SurfaceMaterial;
    Cloth = std::move(Next);
    Spacing = Cloth.spacing();
    ClothSkin = MoveTemp(Skinned);
    BodySkin = MoveTemp(Mesh.Points);
    Shapes = MoveTemp(Mesh.Shapes);
    Pins = MoveTemp(Fixed);
    BodyRest.Reset();
    for (const auto& P : BodySkin)
        BodyRest.Add(P.Rest);
    PinSkin.Reset();
    for (int32 I : Pins)
    {
        int32 Best = 0;
        for (int32 K = 1; K < BodyRest.Num(); ++K)
            if (FVector3f::DistSquared(BodyRest[K], ClothSkin[I].Rest)
                < FVector3f::DistSquared(BodyRest[Best], ClothSkin[I].Rest))
                Best = K;
        PinSkin.Add(Best);
    }
    InverseReference = MoveTemp(Inverse);
    Held.Reset();
    // Size the search grid to the thinned triangles.
    double Edge = 0;
    for (size_t F = 0; F < Mesh.Faces.size(); F += 3)
        Edge += (BodySkin[Mesh.Faces[F]].Rest - BodySkin[Mesh.Faces[F + 1]].Rest).Size();
    Body = {};
    Body.cell = FMath::Clamp(float(Edge / (Mesh.Faces.size() / 3)) * 1.4f, 1.f, 8.f);
    Body.faces = std::move(Mesh.Faces);

    if (!IsValid(Surface))
    {
        Surface = NewObject<UProceduralMeshComponent>(GetOwner());
        Surface->SetMobility(EComponentMobility::Movable);
        Surface->SetAbsolute(true, true, true);
        Surface->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Surface->SetGenerateOverlapEvents(false);
        Surface->SetCanEverAffectNavigation(false);
        Surface->SetCastShadow(true);
        Surface->RegisterComponent();
    }
    Surface->ClearAllMeshSections();
    Surface->SetMaterial(0, Material);
    Triangles.Reset();
    Owners.Reset();
    Coordinates.Reset();
    for (unsigned I : Draw.indices)
        Triangles.Add(int32(I));
    for (const auto& V : Draw.nodes)
    {
        Owners.Add(int32(V.owner));
        Coordinates.Emplace(V.u, V.v);
    }
    Blends.Reset();
    if (bSmoothSurface)
        Refine(Pattern.indices);
    bRebuild = true;
    UE_LOG(LogTemp, Display,
           TEXT("Afterform Drape: %s, %d cloth points, %d pinned, %d contact triangles, %d body shapes"), *Name,
           ClothSkin.Num(), Pins.Num(), ContactTriangles(), Shapes.Num());
    EnableMotion(true);
    return true;
}

// One level of Loop subdivision for drawing. Texture seams keep their own corners.
void UAfterformDrapeComponent::Refine(const std::vector<unsigned>& Faces)
{
    const int32 Count = int32(Cloth.p.size());
    struct FEdge
    {
        int32 Across[2] = {-1, -1};
        int32 Point = -1;
    };
    TMap<FIntPoint, FEdge> Edges;
    const auto Key = [](int32 A, int32 B) { return FIntPoint(FMath::Min(A, B), FMath::Max(A, B)); };
    for (size_t F = 0; F < Faces.size(); F += 3)
        for (int32 K = 0; K < 3; ++K)
        {
            auto& E = Edges.FindOrAdd(Key(int32(Faces[F + K]), int32(Faces[F + (K + 1) % 3])));
            E.Across[E.Across[0] < 0 ? 0 : 1] = int32(Faces[F + (K + 2) % 3]);
        }
    TArray<TArray<int32>> Around, Rim;
    Around.SetNum(Count);
    Rim.SetNum(Count);
    for (const auto& E : Edges)
        for (int32 Side = 0; Side < 2; ++Side)
        {
            const int32 A = Side ? E.Key.Y : E.Key.X, B = Side ? E.Key.X : E.Key.Y;
            Around[A].Add(B);
            if (E.Value.Across[1] < 0)
                Rim[A].Add(B);
        }
    Blends.Reset();
    for (int32 I = 0; I < Count; ++I)
    {
        FBlend B{};
        const auto& Near = Rim[I].Num() ? Rim[I] : Around[I];
        // A border follows its own two neighbours, so hems stay crisp lines.
        const bool bPlain = Rim[I].Num() ? Rim[I].Num() != 2 : (Near.Num() < 3 || Near.Num() > 7);
        const float Each = bPlain ? 0.f : Rim[I].Num() ? .125f : Near.Num() == 3 ? .1875f : .375f / Near.Num();
        B.Id[0] = I;
        B.Weight[0] = bPlain ? 1.f : 1.f - Each * Near.Num();
        B.Count = 1;
        if (!bPlain)
            for (int32 J : Near)
            {
                B.Id[B.Count] = J;
                B.Weight[B.Count++] = Each;
            }
        Blends.Add(B);
    }
    for (auto& E : Edges)
    {
        FBlend B{};
        const bool bRim = E.Value.Across[1] < 0;
        B.Count = bRim ? 2 : 4;
        B.Id[0] = E.Key.X;
        B.Id[1] = E.Key.Y;
        B.Weight[0] = B.Weight[1] = bRim ? .5f : .375f;
        if (!bRim)
            for (int32 K = 0; K < 2; ++K)
            {
                B.Id[2 + K] = E.Value.Across[K];
                B.Weight[2 + K] = .125f;
            }
        E.Value.Point = Blends.Add(B);
    }
    TMap<FIntPoint, int32> Middle;
    const auto Mid = [&](int32 A, int32 B)
    {
        if (const int32* Found = Middle.Find(Key(A, B)))
            return *Found;
        const int32 Id = Owners.Add(Edges[Key(Owners[A], Owners[B])].Point);
        const FVector2D Uv = (Coordinates[A] + Coordinates[B]) * .5;
        Coordinates.Add(Uv);
        Middle.Add(Key(A, B), Id);
        return Id;
    };
    const TArray<int32> Coarse = MoveTemp(Triangles);
    Triangles.Reset();
    for (int32 F = 0; F < Coarse.Num(); F += 3)
    {
        const int32 A = Coarse[F], B = Coarse[F + 1], C = Coarse[F + 2];
        const int32 U = Mid(A, B), V = Mid(B, C), W = Mid(C, A);
        Triangles.Append({A, U, W, U, B, V, W, V, C, U, V, W});
    }
}

void UAfterformDrapeComponent::ReadPose()
{
    Palette.SetNumUninitialized(InverseReference.Num());
    FTransform ToLocal = FTransform::Identity;
    ToLocal.SetTranslation(-Origin);
    for (int32 I = 0; I < Palette.Num(); ++I)
        Palette[I] = InverseReference[I] * FTransform3f(Driver->GetBoneTransform(I) * ToLocal);
}
// Apply the wearer's current morph weights to the contact surface, only when one has changed.
void UAfterformDrapeComponent::ReadShapes()
{
    bool bChanged = false;
    for (auto& Shape : Shapes)
    {
        const float Weight = Driver->GetMorphTarget(Shape.Name);
        bChanged |= FMath::Abs(Weight - Shape.Weight) > 1.e-4f;
        Shape.Weight = Weight;
    }
    if (!bChanged)
        return;
    for (int32 I = 0; I < BodySkin.Num(); ++I)
        BodySkin[I].Rest = BodyRest[I];
    for (const auto& Shape : Shapes)
        if (Shape.Weight != 0)
            for (const auto& Move : Shape.Moves)
                BodySkin[Move.Key].Rest += Move.Value * Shape.Weight;
}
// Where the rig carries a pinned point, including the shape of the skin under it.
af::Point UAfterformDrapeComponent::PinPoint(int32 Pin) const
{
    const auto& V = ClothSkin[Pins[Pin]];
    const FVector3f Rest = V.Rest + BodySkin[PinSkin[Pin]].Rest - BodyRest[PinSkin[Pin]];
    FVector3f P(0.f);
    for (int32 K = 0; K < 4; ++K)
        if (V.Weight[K] > 0)
            P += Palette[V.Bone[K]].TransformPosition(Rest) * V.Weight[K];
    return {P.X, P.Y, P.Z};
}
void UAfterformDrapeComponent::SkinPoints(const TArray<FSkinPoint>& From, std::vector<af::Point>& To) const
{
    To.resize(From.Num());
    af::Threads{}(size_t(From.Num()),
                  [&](size_t Begin, size_t End)
                  {
                      for (size_t I = Begin; I < End; ++I)
                      {
                          const auto& V = From[int32(I)];
                          FVector3f P(0.f);
                          for (int32 K = 0; K < 4; ++K)
                              if (V.Weight[K] > 0)
                                  P += Palette[V.Bone[K]].TransformPosition(V.Rest) * V.Weight[K];
                          To[I] = {P.X, P.Y, P.Z};
                      }
                  });
}
af::ContactFrame UAfterformDrapeComponent::ReadSolids() const
{
    af::ContactFrame Frame;
    for (const auto& L : Limbs)
        if (Driver->GetBoneIndex(L.From) != INDEX_NONE && Driver->GetBoneIndex(L.To) != INDEX_NONE)
        {
            const FVector A = Driver->GetBoneLocation(L.From), B = Driver->GetBoneLocation(L.To);
            Frame.add({Local(A), Local(B + (B - A).GetSafeNormal() * L.ExtendCm), L.RadiusCm, -1});
        }
    for (const auto& C : Contacts)
        if (!C.Start.ContainsNaN() && !C.End.ContainsNaN())
            Frame.add({Local(C.Start), Local(C.End), C.RadiusCm, C.Region});
    return Frame;
}
// Lay the cloth on the skinned garment at rest. Used on fitting, after a teleport and on reset.
void UAfterformDrapeComponent::Snap()
{
    ReleaseVertex();
    bCut = true;
    LastPlace = Driver->GetComponentLocation();
    Origin = LastPlace;
    ReadPose();
    ReadShapes();
    SkinPoints(ClothSkin, Guide);
    SkinPoints(BodySkin, BodyNow);
    Body.bind(BodyNow, Body.faces);
    for (int32 I = 0; I < Pins.Num(); ++I)
        Guide[Pins[I]] = PinPoint(I);
    Cloth.place(Guide);
    for (int32 I : Pins)
        Cloth.hold(unsigned(I), Guide[I]);
    // Let it fall from its cut shape before anything hanging beside it can get in the way.
    af::DrapeStep Fall = Fabric(1.f / 30);
    Fall.wind = {};
    for (int32 I = 0; I < SettleSteps; ++I)
        Cloth.advance(Fall, Body, {}, {}, af::Threads{});
    Solids = SolidsBefore = ReadSolids();
}
// Move the working origin along with a wearer who walks far, without disturbing the motion.
void UAfterformDrapeComponent::Shift(const FVector& NewOrigin)
{
    const af::Point By = af::point(Origin - NewOrigin);
    Origin = NewOrigin;
    for (auto& P : Cloth.p)
        P += By;
    for (auto& P : BodyNow)
        P += By;
    Body.bind(BodyNow, Body.faces);
    HeldAt += By;
    HeldGoal += By;
    for (unsigned I = 0; I < Solids.count; ++I)
    {
        Solids.shapes[I].a += By;
        Solids.shapes[I].b += By;
    }
}

af::DrapeStep UAfterformDrapeComponent::Fabric(float Seconds) const
{
    af::DrapeStep Step;
    Step.dt = FMath::Clamp(Seconds, .001f, .05f);
    // Steps of about a millisecond at full quality. A slow frame gets more of them, up to a limit.
    const float Rate = Quality == EAfterformQuality::Hero       ? 960.f
                       : Quality == EAfterformQuality::Balanced ? 600.f
                                                                : 360.f;
    Step.substeps = unsigned(FMath::Clamp(FMath::RoundToInt32(Step.dt * Rate), 4, 24));
    Step.thickness = FMath::Clamp(ThicknessCm, .05f, 2.f);
    // Costs about a tenth of the step, so only the cheapest level goes without.
    Step.separation = Quality == EAfterformQuality::Lite ? 0.f
                      : FoldDistanceCm > 0               ? FMath::Min(FoldDistanceCm, 5.f)
                                                         : Spacing;
    Step.friction = FMath::Clamp(Friction, 0.f, 2.f);
    Step.billow = FMath::Clamp(Billow, 0.f, 40.f);
    Step.calm = FMath::Clamp(Damping, 0.f, 300.f);
    Step.wind = WindCmS.ContainsNaN() ? af::Point{} : af::point(WindCmS).limit(5000.f);
    if (bFloor && FMath::IsFinite(FloorCm))
        Step.floor = float(FloorCm - Origin.Z);
    if (GetWorld())
        Step.gravity = {0, 0, GetWorld()->GetGravityZ()};
    return Step;
}
void UAfterformDrapeComponent::Advance(float Seconds)
{
    if (!IsValid(Driver) || Driver->GetSkeletalMeshAsset() != BoundMesh || Cloth.p.empty()
        || !FMath::IsFinite(Seconds) || Seconds <= 0)
        return;
    const double From = FPlatformTime::Seconds();
    const FVector Place = Driver->GetComponentLocation();
    if (FVector::Dist(Place, LastPlace) > TeleportCm)
        Snap();
    else if (FVector::Dist(Place, Origin) > 5000)
        Shift(Place);
    LastPlace = Place;
    ReadPose();
    if (Quality == EAfterformQuality::Dormant)
    {
        SkinPoints(ClothSkin, Guide);
        Cloth.place(Guide);
        Present();
        return;
    }
    ReadShapes();
    SkinPoints(BodySkin, BodyNow);
    Body.move(BodyNow);
    const af::DrapeStep Step = Fabric(Seconds);
    // Only the pinned points follow the rig.
    for (int32 I = 0; I < Pins.Num(); ++I)
        Cloth.hold(unsigned(Pins[I]), PinPoint(I));
    if (Held.Num())
    {
        // A hand has a top speed too. Without one, a mouse flick would tear through the body.
        HeldAt += (HeldGoal - HeldAt).limit(400.f * Step.dt);
        for (int32 K = 0; K < Held.Num(); ++K)
            Cloth.hold(unsigned(Held[K]), HeldAt + HeldOffset[K]);
    }
    SolidsBefore = Solids;
    Solids = ReadSolids();
    if (SolidsBefore.count != Solids.count)
        SolidsBefore = Solids;
    Cloth.advance(Step, Body, Solids, SolidsBefore, af::Threads{});
    for (const auto& P : Cloth.p)
        if (!P.finite())
        {
            UE_LOG(LogTemp, Warning, TEXT("Afterform Drape: %s lost its shape and was reset"), *PatternName);
            Snap();
            break;
        }
    SolveMs = float((FPlatformTime::Seconds() - From) * 1000);
    Present();
}

void UAfterformDrapeComponent::TickComponent(float Dt, ELevelTick Type, FActorComponentTickFunction* Fn)
{
    Super::TickComponent(Dt, Type, Fn);
    if (bManualClock)
        return;
    if (!IsValid(Driver) || Driver->GetSkeletalMeshAsset() != BoundMesh)
    {
        EnableMotion(false);
        return;
    }
    if (TimeScale > 0)
        Advance(Dt * FMath::Min(TimeScale, 2.f));
}

void UAfterformDrapeComponent::Present()
{
    if (!IsValid(Surface) || Cloth.p.empty())
        return;
    Surface->SetWorldLocation(Origin);
    const int32 Count = Owners.Num();
    // How far each vertex moved since the last frame, for materials that write motion vectors.
    Swap(Positions, Earlier);
    Positions.SetNumUninitialized(Count);
    MovedXY.SetNumUninitialized(Count);
    MovedZ.SetNumUninitialized(Count);
    const bool bJump = bRebuild || bCut || Earlier.Num() != Count;
    bCut = false;
    Normals.SetNumUninitialized(Count);
    Tangents.SetNumUninitialized(Count);
    if (Blends.Num())
    {
        Drawn.resize(Blends.Num());
        af::Threads{}(Drawn.size(),
                      [&](size_t From, size_t To)
                      {
                          for (size_t I = From; I < To; ++I)
                          {
                              const auto& B = Blends[int32(I)];
                              af::Point P{};
                              for (int32 K = 0; K < B.Count; ++K)
                                  P += Cloth.p[B.Id[K]] * B.Weight[K];
                              Drawn[I] = P;
                          }
                      });
    }
    const auto& Now = Blends.Num() ? Drawn : Cloth.p;
    Smooth.Init(FVector::ZeroVector, int32(Now.size()));
    for (int32 J = 0; J < Count; ++J)
    {
        Positions[J] = af::vector(Now[Owners[J]]);
        const FVector By = bJump ? FVector::ZeroVector : Positions[J] - Earlier[J];
        MovedXY[J] = FVector2D(By.X, By.Y);
        MovedZ[J] = FVector2D(By.Z, 0);
    }
    for (int32 F = 0; F < Triangles.Num(); F += 3)
    {
        const int32 A = Triangles[F], B = Triangles[F + 1], C = Triangles[F + 2];
        const FVector N = FVector::CrossProduct(Positions[C] - Positions[A], Positions[B] - Positions[A]);
        Smooth[Owners[A]] += N;
        Smooth[Owners[B]] += N;
        Smooth[Owners[C]] += N;
    }
    for (int32 J = 0; J < Count; ++J)
    {
        const FVector N = Smooth[Owners[J]].GetSafeNormal(1.e-12, FVector::UpVector);
        Normals[J] = N;
        const FVector Axis = FMath::Abs(N.Z) < .99 ? FVector::UpVector : FVector::ForwardVector;
        Tangents[J] = FProcMeshTangent(FVector::CrossProduct(Axis, N).GetSafeNormal(), false);
    }
    if (bRebuild)
        Surface->CreateMeshSection(0, Positions, Triangles, Normals, Coordinates, MovedXY, MovedZ, {},
                                   TArray<FColor>(), Tangents, false);
    else
        Surface->UpdateMeshSection(0, Positions, Normals, Coordinates, MovedXY, MovedZ, {}, TArray<FColor>(),
                                   Tangents);
    bRebuild = false;
}

void UAfterformDrapeComponent::EnableMotion(bool bEnabled)
{
    if (!bEnabled)
    {
        ReleaseVertex();
        SetComponentTickEnabled(false);
        if (IsValid(Surface))
            Surface->SetVisibility(false);
        return;
    }
    if (!IsValid(Driver) || Driver->GetSkeletalMeshAsset() != BoundMesh || !IsValid(Surface))
        return;
    Snap();
    Present();
    Surface->SetVisibility(true);
    SetComponentTickEnabled(!bManualClock);
}
void UAfterformDrapeComponent::SetQualityLevel(EAfterformQuality Level)
{
    Quality = Level;
}
void UAfterformDrapeComponent::ResetCloth()
{
    if (!IsValid(Driver) || Driver->GetSkeletalMeshAsset() != BoundMesh || Cloth.p.empty())
        return;
    Snap();
    Present();
}

int32 UAfterformDrapeComponent::PickFabric(FVector Eye, FVector Ray) const
{
    if (Eye.ContainsNaN() || Ray.ContainsNaN() || !Ray.Normalize())
        return INDEX_NONE;
    const FVector From = Eye - Origin;
    double Nearest = 1.e9;
    int32 Best = INDEX_NONE;
    for (size_t F = 0; F < Cloth.indices.size(); F += 3)
    {
        const unsigned* Id = &Cloth.indices[F];
        const FVector A = af::vector(Cloth.p[Id[0]]), U = af::vector(Cloth.p[Id[1]]) - A,
                      V = af::vector(Cloth.p[Id[2]]) - A;
        const FVector H = Ray.Cross(V);
        const double Det = U.Dot(H);
        if (FMath::Abs(Det) < 1.e-9)
            continue;
        const FVector S = From - A, Q = S.Cross(U);
        const double B = S.Dot(H) / Det, C = Ray.Dot(Q) / Det, T = V.Dot(Q) / Det;
        if (B < 0 || C < 0 || B + C > 1 || T <= 0 || T >= Nearest)
            continue;
        Nearest = T;
        Best = int32(Id[B > .5 ? 1 : C > .5 ? 2 : 0]);
    }
    return Best;
}
bool UAfterformDrapeComponent::HoldVertex(int32 Vertex, FVector WorldTarget, float RadiusCm)
{
    if (Vertex < 0 || Vertex >= ClothSkin.Num() || WorldTarget.ContainsNaN() || Pins.Contains(Vertex))
        return false;
    if (Held.IsEmpty() || Held[0] != Vertex)
    {
        ReleaseVertex();
        HeldAt = Cloth.p[Vertex];
        Held.Add(Vertex);
        HeldOffset.Add({});
        const float Radius = FMath::Clamp(RadiusCm, 0.f, 10.f);
        for (int32 I = 0; I < ClothSkin.Num(); ++I)
            if (I != Vertex && FVector3f::Dist(ClothSkin[I].Rest, ClothSkin[Vertex].Rest) < Radius
                && (Cloth.p[I] - HeldAt).norm() < Radius * 1.5f && !Pins.Contains(I))
            {
                Held.Add(I);
                HeldOffset.Add(Cloth.p[I] - HeldAt);
            }
    }
    HeldGoal = Local(WorldTarget);
    return true;
}
void UAfterformDrapeComponent::ReleaseVertex()
{
    for (int32 I : Held)
        Cloth.release(unsigned(I));
    Held.Reset();
    HeldOffset.Reset();
}
FVector UAfterformDrapeComponent::VertexLocation(int32 Vertex) const
{
    return Vertex >= 0 && Vertex < int32(Cloth.p.size()) ? Origin + af::vector(Cloth.p[Vertex])
                                                         : FVector::ZeroVector;
}
