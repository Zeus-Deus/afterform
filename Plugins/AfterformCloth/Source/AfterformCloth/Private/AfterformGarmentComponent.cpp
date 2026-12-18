#include "AfterformGarmentComponent.h"
#include "AFConvert.h"
#include "AFCorners.h"
#include "AFSeamTool.h"
#include "AFPads.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/Actor.h"
#include "Misc/Paths.h"
#include "Misc/FileHelper.h"
#include "HAL/FileManager.h"

UAfterformGarmentComponent::UAfterformGarmentComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.TickGroup = TG_PostPhysics;
}
void UAfterformGarmentComponent::BeginPlay()
{
    Super::BeginPlay();
    if (bAutoBind && !PatternName.IsEmpty() && GetOwner()
        && !Fit(GetOwner()->FindComponentByClass<USkeletalMeshComponent>(), PatternName, Material))
        UE_LOG(LogTemp, Warning, TEXT("Afterform: check pattern name, UFS directory and rig bone names."));
}
void UAfterformGarmentComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    if (IsValid(Surface))
        Surface->DestroyComponent();
    Surface = nullptr;
    Super::EndPlay(Reason);
}
bool UAfterformGarmentComponent::Fit(USkeletalMeshComponent* Wearer, const FString& Name,
                                     UMaterialInterface* SurfaceMaterial)
{
    if (!GetOwner() || !IsValid(Wearer) || !Wearer->GetSkeletalMeshAsset() || !SurfaceMaterial || Name.IsEmpty()
        || Name.Len() > 64
        || Name.GetCharArray().ContainsByPredicate(
            [](TCHAR C) { return C != 0 && !FChar::IsAlnum(C) && C != '_' && C != '-'; }))
        return false;
    const FString Path = FPaths::ProjectContentDir() / TEXT("Motion") / (Name + TEXT(".afw"));
    const int64 Size = IFileManager::Get().FileSize(*Path);
    TArray<uint8> Bytes;
    af::Pattern Temp;
    if (Size <= 0 || Size > 9 * 1024 * 1024 || !FFileHelper::LoadFileToArray(Bytes, *Path)
        || !Temp.parse(Bytes.GetData(), Bytes.Num()))
        return false;
    // A selected UV island may use another texture coordinate without splitting the solver node.
    const FString SideFile = FPaths::ChangeExtension(Path, TEXT("afu"));
    const bool bHasIslands = IFileManager::Get().FileExists(*SideFile);
    if (bHasIslands
        && (IFileManager::Get().FileSize(*SideFile) != 8 + int64(Temp.indices.size()) * 8
            || !FFileHelper::LoadFileToArray(Bytes, *SideFile)))
        return false;
    af::Corners Draw;
    if (!Draw.build(Temp, bHasIslands ? Bytes.GetData() : nullptr, bHasIslands ? Bytes.Num() : 0))
        return false;
    const auto& Ref = Wearer->GetSkeletalMeshAsset()->GetRefSkeleton();
    TArray<FTransform> Rest;
    for (int32 J = 0; J < Ref.GetNum(); ++J)
    {
        int32 Parent = Ref.GetParentIndex(J);
        const auto& Local = Ref.GetRefBonePose()[J];
        Rest.Add(Parent >= 0 ? Local * Rest[Parent] : Local);
    }
    TArray<int32> Ids;
    TArray<FTransform3f> Inv;
    for (const auto& Label : Temp.bones)
    {
        int32 Index = Ref.FindBoneIndex(FName(UTF8_TO_TCHAR(Label.c_str())));
        if (!Rest.IsValidIndex(Index) || Ids.Contains(Index))
            return false;
        Ids.Add(Index);
        Inv.Add(FTransform3f(Rest[Index].Inverse()));
    }
    if (!Temp.fit(Cloth, af::Closure(Closure)))
        return false;
    Placket.bind(Cloth);
    if (Driver)
        RemoveTickPrerequisiteComponent(Driver);
    Driver = Wearer;
    BoundMesh = Wearer->GetSkeletalMeshAsset();
    PatternName = Name;
    Material = SurfaceMaterial;
    JointIds = MoveTemp(Ids);
    InverseReference = MoveTemp(Inv);
    Palette.SetNum(JointIds.Num());
    Pattern = std::move(Temp);
    MeanMoisture = FMath::IsFinite(Moisture) ? af::sat(Moisture) : 0.f;
    Film.assign(Pattern.vertices.size(), af::WaterState{MeanMoisture});
    AddTickPrerequisiteComponent(Wearer);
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
    Surface->SetMaterial(0, Material);
    Triangles.Reset(Draw.indices.size());
    for (unsigned Id : Draw.indices)
        Triangles.Add(int32(Id));
    Coordinates.Reset(Draw.nodes.size());
    Owners.Reset(Draw.nodes.size());
    for (const auto& V : Draw.nodes)
    {
        Coordinates.Emplace(V.u, V.v);
        Owners.Add(int32(V.owner));
    }
    Surface->ClearAllMeshSections();
    bHadTrim = false;
    bOverlayDirty = bRebuild = true;
    ReleaseVertex();
    MarkedStitch = -1;
    EnableMotion(true);
    return true;
}
void UAfterformGarmentComponent::Follow()
{
    for (int32 I = 0; I < JointIds.Num(); ++I)
        Palette[I] = InverseReference[I] * FTransform3f(Driver->GetBoneTransform(JointIds[I]));
    Pose(Palette);
}
void UAfterformGarmentComponent::Pose(TConstArrayView<FTransform3f> RestToWorld)
{
    if (RestToWorld.Num() != int32(Pattern.bones.size()))
        return;
    for (unsigned I = 0; I < Pattern.vertices.size(); ++I)
    {
        const auto& V = Pattern.vertices[I];
        auto& Out = Cloth.anchor[I];
        FVector3f P(0.f), N(0.f);
        for (int J = 0; J < 4; ++J)
            if (V.weight[J] > .00001f)
            {
                const FTransform3f& X = RestToWorld[V.joint[J]];
                P += X.TransformPosition(FVector3f(V.rest.x, V.rest.y, V.rest.z)) * V.weight[J];
                N += X.TransformVectorNoScale(FVector3f(V.normal.x, V.normal.y, V.normal.z)) * V.weight[J];
            }
        N.Normalize();
        Out.guide = {P.X, P.Y, P.Z};
        Out.normal = {N.X, N.Y, N.Z};
        Out.skin = Out.guide - Out.normal * V.gap;
    }
}
void UAfterformGarmentComponent::TickComponent(float Dt, ELevelTick Type, FActorComponentTickFunction* Fn)
{
    Super::TickComponent(Dt, Type, Fn);
    if (bManualClock || !IsComponentTickEnabled())
        return;
    if (!IsValid(Driver) || Driver->GetSkeletalMeshAsset() != BoundMesh)
    {
        EnableMotion(false);
        return;
    }
    af::Step S;
    S.quality = af::profile(af::tier(Quality));
    if (!S.quality.iterations)
    {
        SnapToWearer();
        return;
    }
    Follow();
    S.dt = float(S.quality.stride) / 120.f;
    Remainder += FMath::Clamp(Dt, 0.f, .083334f);
    if (Remainder + 1.e-7 < S.dt)
    {
        PresentBetweenSteps();
        return;
    }
    if (!SolvedPoints.empty())
    {
        Cloth.p.swap(SolvedPoints);
        SolvedPoints.clear();
        if (Cords.ready)
            for (int Side : {0, 1})
                Cords.tails[Side].p = SolvedTails[Side];
    }
    const bool Shell = Textile == EAfterformTextile::Shell;
    af::FabricBath Bath;
    Bath.kind = Shell ? af::Material::Shell : af::Material::Cotton;
    Bath.enabled = bUseWaterline;
    Bath.waterline = WaterlineCm;
    Bath.airSpeed = AirSpeedCmS;
    Bath.uniform = Moisture;
    S.follow = Shell ? 138.f : 106.f;
    S.bend = Shell ? .23f : .142f;
    S.drag = Shell ? 7.1f : 9.55f;
    af::PadField Pads;
    Pads.paint(Cloth, af::fromWorld(PressurePads), af::point(PadOutward), FMath::Clamp(PadDepthCm, 0.f, 20.f));
    S.contacts = af::fromWorld(Contacts);
    S.wind = WindAcceleration.ContainsNaN() ? af::Point{} : af::point(WindAcceleration);
    Cloth.seam.strength = FMath::Max(.1f, BreakDistanceCm);
    Cloth.seam.releaseCm = FMath::Clamp(ReleaseTravelCm, .5f, 40.f);
    while (Remainder + 1.e-7 >= S.dt)
    {
        S.grab = Grip;
        S.secondary = {};
        if (TearRow >= 0)
        {
            S.grab = {};
            S.secondary = {};
            TearRow = af::pullApart(Cloth, unsigned(TearRow), TearAxis, TearSpan, S);
        }
        float Total = 0;
        for (size_t I = 0; I < Film.size(); I++)
        {
            Bath.coat(Cloth.anchor[I], Film[I], Cloth.p[I].z, S.dt);
            Total += Film[I].moisture;
        }
        MeanMoisture = Film.empty() ? 0.f : Total / float(Film.size());
        Placket.relax(Cloth, S, OpeningAllowanceCm);
        Cords.load(Cloth, Placket, S);
        Cloth.advance(S);
        AdvanceCords(S);
        Remainder -= S.dt;
    }
    Present();
}
void UAfterformGarmentComponent::PresentBetweenSteps()
{
    // Carry the last drape by each guide's displacement. Never integrate that display offset:
    // the next step needs the full guide motion and the original Verlet history of both cords.
    if (SolvedPoints.empty())
    {
        SolvedPoints = Cloth.p;
        if (Cords.ready)
            for (int Side : {0, 1})
                SolvedTails[Side] = Cords.tails[Side].p;
    }
    for (size_t I = 0; I < Cloth.p.size(); ++I)
        Cloth.p[I] = Cloth.anchor[I].guide + (SolvedPoints[I] - Cloth.previousGuide[I]);
    if (Cords.ready)
    {
        const auto Frame = Placket.frame(Cloth, Cords.row);
        for (int Side : {0, 1})
        {
            const auto Eyelet = Cords.eyelet(Cloth, Frame, Side);
            const auto& Points = SolvedTails[Side];
            for (int J = 0; J < af::Cord::Count; ++J)
                Cords.tails[Side].p[J] = Eyelet + (Points[J] - Points[0]);
        }
    }
    Present();
}
void UAfterformGarmentComponent::Present()
{
    if (!IsValid(Surface) || Cloth.p.empty())
        return;
    const int32 Count = Owners.Num();
    SmoothNormals.Init(FVector::ZeroVector, int32(Cloth.p.size()));
    Positions.SetNumUninitialized(Count);
    Normals.Init(FVector::ZeroVector, Count);
    Tangents.SetNum(Count);
    Colors.SetNumUninitialized(Count);
    for (int32 J = 0; J < Count; ++J)
    {
        const int32 Id = Owners[J];
        const auto& N = Cloth.anchor[Id];
        Positions[J] = af::vector(Cloth.p[Id]);
        Colors[J] = FColor(uint8(255 * af::sat(N.wet)), uint8(255 * af::sat(N.immersed)),
                           uint8(255 * af::sat((Cloth.p[Id] - N.guide).norm() * .08f)), 255);
    }
    for (int32 K = 0; K < Triangles.Num(); K += 3)
    {
        const int32 A = Triangles[K], B = Triangles[K + 1], C = Triangles[K + 2];
        const FVector Face = FVector::CrossProduct(Positions[C] - Positions[A], Positions[B] - Positions[A]);
        SmoothNormals[Owners[A]] += Face;
        SmoothNormals[Owners[B]] += Face;
        SmoothNormals[Owners[C]] += Face;
    }
    for (int32 J = 0; J < Count; ++J)
    {
        auto& N = Normals[J];
        N = SmoothNormals[Owners[J]];
        if (!N.Normalize())
            N = af::vector(Cloth.anchor[Owners[J]].normal);
        FVector Tangent =
            FVector::CrossProduct(FMath::Abs(N.Z) < .99 ? FVector::UpVector : FVector::ForwardVector, N)
                .GetSafeNormal();
        Tangents[J] = FProcMeshTangent(Tangent, false);
    }
    if (bRebuild)
    {
        Surface->CreateMeshSection(0, Positions, Triangles, Normals, Coordinates, Colors, Tangents, false);
        bRebuild = false;
    }
    else
        Surface->UpdateMeshSection(0, Positions, Normals, Coordinates, Colors, Tangents);
    if (Overlay)
    {
        if (Surface->GetMaterial(1) != Overlay)
            Surface->SetMaterial(1, Overlay);
        if (bOverlayDirty || !Surface->GetProcMeshSection(1))
        {
            Surface->CreateMeshSection(1, Positions, Triangles, Normals, Coordinates, Colors, Tangents, false);
            bOverlayDirty = false;
        }
        else
            Surface->UpdateMeshSection(1, Positions, Normals, Coordinates, Colors, Tangents);
    }
    else if (!bOverlayDirty)
    {
        Surface->ClearMeshSection(1);
        Surface->SetMaterial(1, nullptr);
        bOverlayDirty = true;
    }
    PresentTrim();
}
void UAfterformGarmentComponent::EnableMotion(bool Enabled)
{
    if (!Enabled)
    {
        ReleaseVertex();
        SetComponentTickEnabled(false);
        if (Surface)
            Surface->SetVisibility(false);
        return;
    }
    if (!IsValid(Driver) || Driver->GetSkeletalMeshAsset() != BoundMesh || !IsValid(Surface))
        return;
    SnapToWearer();
    Surface->SetVisibility(true);
    SetComponentTickEnabled(!bManualClock);
}
void UAfterformGarmentComponent::SnapToWearer()
{
    SolvedPoints.clear();
    Remainder = 0;
    Follow();
    Cloth.snap();
    RebaseCords();
    Present();
}
void UAfterformGarmentComponent::ResetSeam(EAfterformClosure Type)
{
    Closure = Type;
    Cloth.seam.configure(af::Closure(Type), unsigned(Cloth.stitches.size()));
    std::fill(Placket.blend.begin(), Placket.blend.end(), 0.f);
    SolvedPoints.clear();
    Cloth.reset();
    ReleaseVertex();
    RebaseCords();
    MarkedStitch = -1;
}
void UAfterformGarmentComponent::SetZipOpen(float Fraction)
{
    Cloth.seam.setSlider(Fraction);
}
void UAfterformGarmentComponent::PullTie(float ExtensionCm)
{
    Cloth.seam.releaseCm = FMath::Clamp(ReleaseTravelCm, .5f, 40.f);
    Cloth.seam.pullCord(ExtensionCm);
    if (FMath::IsFinite(ExtensionCm))
        LoopTravel = FMath::Max(0.f, ExtensionCm);
}
int32 UAfterformGarmentComponent::ClosedStitches() const
{
    return int32(Cloth.seam.engaged());
}
FVector UAfterformGarmentComponent::RegionResponse(int32 Region) const
{
    return unsigned(Region) < Cloth.reaction.size() ? af::vector(Cloth.reaction[Region]) : FVector::ZeroVector;
}
int32 UAfterformGarmentComponent::PickFabric(FVector Eye, FVector Ray) const
{
    if (Eye.ContainsNaN() || Ray.ContainsNaN() || Ray.IsNearlyZero())
        return -1;
    return Cloth.pick(af::point(Eye), af::point(Ray.GetSafeNormal())).vertex;
}
bool UAfterformGarmentComponent::HoldVertex(int32 Vertex, FVector WorldTarget, float Strength)
{
    if (unsigned(Vertex) >= Cloth.p.size() || Cloth.anchor[Vertex].pin >= .999f || WorldTarget.ContainsNaN()
        || !FMath::IsFinite(Strength))
        return false;
    ReleaseCordEnd();
    TearRow = -1;
    Grip = {Vertex, af::point(WorldTarget), af::sat(Strength)};
    return true;
}
void UAfterformGarmentComponent::ReleaseVertex()
{
    Grip = {};
    TearRow = -1;
    ReleaseCordEnd();
}
bool UAfterformGarmentComponent::PullSeam(int32 StartRow, FVector WorldAxis, float SpanCm)
{
    af::Step Probe;
    const af::Point Axis = af::point(WorldAxis);
    int Selected = af::pullApart(Cloth, unsigned(StartRow), Axis, SpanCm, Probe);
    if (Selected < 0)
        return false;
    ReleaseCordEnd();
    Grip = {};
    TearRow = Selected;
    TearAxis = Axis;
    TearSpan = SpanCm;
    return true;
}
bool UAfterformGarmentComponent::SeamPoint(int32 Row, bool SideB, FVector& Position, bool& Closed) const
{
    Position = FVector::ZeroVector;
    Closed = false;
    if (unsigned(Row) >= Cloth.stitches.size())
        return false;
    const auto Pair = Cloth.stitches[Row];
    Position = af::vector(Cloth.p[SideB ? Pair.b : Pair.a]);
    Closed = Cloth.seam.closed(unsigned(Row));
    return true;
}
void UAfterformGarmentComponent::SetUniformMoisture(float Amount)
{
    if (!FMath::IsFinite(Amount))
        return;
    bUseWaterline = false;
    Moisture = MeanMoisture = af::sat(Amount);
    for (auto& W : Film)
        W.moisture = Moisture;
}
void UAfterformGarmentComponent::SetWaterline(float WorldHeightCm)
{
    if (!FMath::IsFinite(WorldHeightCm))
        return;
    WaterlineCm = WorldHeightCm;
    bUseWaterline = true;
}
void UAfterformGarmentComponent::SetQualityLevel(EAfterformQuality Level)
{
    const bool bWasAsleep = Quality == EAfterformQuality::Dormant;
    Quality = Level;
    const bool bAsleep = Level == EAfterformQuality::Dormant;
    if (bWasAsleep == bAsleep || bManualClock || !IsComponentTickEnabled())
        return;
    if (bAsleep)
        ReleaseVertex();
    EnableMotion(true);
}
