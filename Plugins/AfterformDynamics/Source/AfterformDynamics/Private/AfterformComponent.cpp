#include "AfterformComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/Actor.h"

UAfterformComponent::UAfterformComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickGroup = TG_PostPhysics;
}
void UAfterformComponent::BeginPlay()
{
    Super::BeginPlay();
    if (!Mesh && GetOwner())
        BindMesh(GetOwner()->FindComponentByClass<USkeletalMeshComponent>());
}
void UAfterformComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    ResetMotion();
    Super::EndPlay(Reason);
}
void UAfterformComponent::BindMesh(USkeletalMeshComponent* Target)
{
    ResetMotion();
    if (Mesh)
        RemoveTickPrerequisiteComponent(Mesh);
    Mesh = Target;
    if (Mesh && bReadBones)
        AddTickPrerequisiteComponent(Mesh);
}
void UAfterformComponent::ResetMotion()
{
    for (const FState& S : State)
        ClearMorphs(S);
    State.Reset();
    ClearRegionLoads();
}
bool UAfterformComponent::AddSeat(float Size, float Heavy, FName Pelvis, FName LeftThigh, FName RightThigh)
{
    if (!IsValid(Mesh) || !Mesh->GetSkeletalMeshAsset())
        return false;
    const auto& Ref = Mesh->GetSkeletalMeshAsset()->GetRefSkeleton();
    auto Rest = [&Ref](int32 J)
    {
        FTransform T = FTransform::Identity;
        for (; J != INDEX_NONE; J = Ref.GetParentIndex(J))
            T = T * Ref.GetRefBonePose()[J];
        return T;
    };
    const int32 Root = Ref.FindBoneIndex(Pelvis);
    const int32 Thigh[2] = {Ref.FindBoneIndex(LeftThigh), Ref.FindBoneIndex(RightThigh)};
    if (Root == INDEX_NONE || Thigh[0] == INDEX_NONE || Thigh[1] == INDEX_NONE)
        return false;
    const TArray<FAfterformBinding> Before = Bindings;
    for (int32 I = 0; I < 2; ++I)
    {
        // Points in the middle of the seat and the upper thigh, seen from the hip joint.
        const FVector Hip = Rest(Thigh[I]).GetTranslation();
        const double Wide = FMath::Abs(Hip.X), Scale = Wide / 10., Side = FMath::Sign(Hip.X);
        const FString Tag = I ? TEXT("R") : TEXT("L");
        FAfterformBinding B;
        B.Region = EAfterformRegion::Hip;
        B.Bone = Pelvis;
        B.Offset = Rest(Root).InverseTransformPosition(FVector(Side * Wide * .9, Hip.Y - 8. * Scale, Hip.Z - 2. * Scale));
        B.MorphPrefix = FName(*(TEXT("Seat") + Tag));
        B.Size = Size;
        B.Firmness = .3f;
        B.Support = .08f;
        B.Damping = .25f;
        B.Heavy = Heavy;
        B.LimbBone = I ? RightThigh : LeftThigh;
        B.CreaseMorph = FName(*(TEXT("Seat") + Tag + TEXT("Crease")));
        B.StretchMorph = FName(*(TEXT("Seat") + Tag + TEXT("Stretch")));
        Bindings.Add(B);
        B.Region = EAfterformRegion::Leg;
        B.Bone = B.LimbBone;
        B.Offset = Rest(Thigh[I]).InverseTransformPosition(FVector(Side * Wide * 1.1, Hip.Y, Hip.Z - 18. * Scale));
        B.MorphPrefix = FName(*(TEXT("Leg") + Tag));
        B.Heavy = Heavy * .3f;
        B.LimbBone = B.CreaseMorph = B.StretchMorph = NAME_None;
        Bindings.Add(B);
    }
    if (ValidateBindings())
        return true;
    Bindings = Before;
    return false;
}
void UAfterformComponent::AddFollower(USkeletalMeshComponent* Garment)
{
    if (IsValid(Garment) && Garment != Mesh)
        Followers.AddUnique(Garment);
}
void UAfterformComponent::SetMorph(FName Name, float Value)
{
    if (Name.IsNone())
        return;
    if (IsValid(Mesh))
        Mesh->SetMorphTarget(Name, Value);
    for (const auto& Garment : Followers)
        if (IsValid(Garment))
            Garment->SetMorphTarget(Name, Value);
}
void UAfterformComponent::ClearMorphs(const FState& S)
{
    for (auto Axis : S.Axes)
        SetMorph(Axis, 0.f);
    SetMorph(S.Crease, 0.f);
    SetMorph(S.Stretch, 0.f);
}
void UAfterformComponent::ClearRegionLoads()
{
    Loads.Reset();
}
bool UAfterformComponent::ValidateBindings() const
{
    if (!IsValid(Mesh) || !Mesh->GetSkeletalMeshAsset() || Bindings.IsEmpty())
        return false;
    TSet<FName> Used;
    for (const auto& B : Bindings)
    {
        if (Mesh->GetBoneIndex(B.Bone) == INDEX_NONE || B.MorphPrefix.IsNone() || !FMath::IsFinite(B.MorphSpanCm)
            || B.MorphSpanCm < .01f || Used.Contains(B.MorphPrefix))
            return false;
        Used.Add(B.MorphPrefix);
        if (!B.LimbBone.IsNone() && Mesh->GetBoneIndex(B.LimbBone) == INDEX_NONE)
            return false;
        for (auto Name : {B.CreaseMorph, B.StretchMorph})
            if (!Name.IsNone() && (B.LimbBone.IsNone() || !Mesh->GetSkeletalMeshAsset()->FindMorphTarget(Name)))
                return false;
        for (auto Axis : {TEXT("X"), TEXT("Y"), TEXT("Z")})
            if (!Mesh->GetSkeletalMeshAsset()->FindMorphTarget(FName(*(B.MorphPrefix.ToString() + Axis))))
                return false;
    }
    return true;
}
bool UAfterformComponent::AddRegionImpulse(int32 I, FVector V)
{
    if (!bSimulate || !Bindings.IsValidIndex(I) || V.ContainsNaN())
        return false;
    Loads.SetNum(Bindings.Num());
    Loads[I].impulse({V.X, V.Y, V.Z});
    return true;
}
bool UAfterformComponent::SetRegionPressure(int32 I, FVector V)
{
    if (!bSimulate || !Bindings.IsValidIndex(I) || V.ContainsNaN())
        return false;
    Loads.SetNum(Bindings.Num());
    Loads[I].pressure({V.X, V.Y, V.Z});
    return true;
}
FVector UAfterformComponent::GetOffset(int32 I) const
{
    if (!State.IsValidIndex(I) || !Bindings.IsValidIndex(I) || !bSimulate)
        return FVector::ZeroVector;
    return (State[I].Delta * FMath::Clamp(Weight, 0.f, 1.5f))
        .GetClampedToMaxSize(FMath::Max(.01f, Bindings[I].MorphSpanCm));
}
void UAfterformComponent::Advance(double Dt, TConstArrayView<FAfterformSample> In)
{
    if (In.Num() != Bindings.Num() || !bSimulate || Dt > .125 || !FMath::IsFinite(Dt))
    {
        ResetMotion();
        return;
    }
    if (Dt < 1.e-6)
        return;
    if (State.Num() != Bindings.Num())
    {
        if (!State.IsEmpty())
            ResetMotion();
        State.SetNum(Bindings.Num());
    }
    for (int32 I = 0; I < Bindings.Num(); ++I)
    {
        const auto& B = Bindings[I];
        const auto& X = In[I];
        auto& S = State[I];
        if (S.Prefix != B.MorphPrefix || S.Crease != B.CreaseMorph || S.Stretch != B.StretchMorph)
        {
            ClearMorphs(S);
            S = FState{};
            S.Prefix = B.MorphPrefix;
            S.Crease = B.CreaseMorph;
            S.Stretch = B.StretchMorph;
            const FString Base = B.MorphPrefix.ToString();
            S.Axes[0] = FName(*(Base + TEXT("X")));
            S.Axes[1] = FName(*(Base + TEXT("Y")));
            S.Axes[2] = FName(*(Base + TEXT("Z")));
        }
        if (X.Position.ContainsNaN() || X.RestToWorld.ContainsNaN()
            || (S.Frames > 0 && (X.Position - S.Previous).Size() > FMath::Max(45., Dt * 2100.)))
        {
            S.Frames = 0;
            S.Accel = S.Delta = FVector::ZeroVector;
            S.Model.reset();
            S.Learned.reset();
            S.Sway.reset();
            S.Fold.reset();
        }
        if (X.Position.ContainsNaN() || X.RestToWorld.ContainsNaN())
            continue;
        if (!X.Limb.IsNearlyZero())
            S.Fold.step(Dt, {X.Limb.X, X.Limb.Y, X.Limb.Z},
                        {B.Size, B.Firmness, B.Damping, B.Support, static_cast<afterform::Region>(B.Region)});
        FVector Velocity = (X.Position - S.Previous) / Dt;
        if (S.Frames >= 2)
        {
            // Difference of velocities evaluated at interval midpoints. Remove high-frequency tracking noise.
            FVector A = ((Velocity - S.Velocity) * (2. / (S.LastDt + Dt))).GetClampedToMaxSize(4700.);
            S.Accel = FMath::Lerp(S.Accel, A, 1. - FMath::Exp(-54. * Dt));
            // Rest geometry already includes upright gravity. In free fall and rotation, remove its rest
            // contribution.
            FVector Load = FVector::ZeroVector;
            if (Loads.IsValidIndex(I))
            {
                auto V = Loads[I].consume(Dt);
                Load = FVector(V.x, V.y, V.z);
            }
            const FVector G(0, 0, -980.665);
            const FVector F = X.RestToWorld.UnrotateVector(G - S.Accel + Load) - G
                              + X.ExternalAcceleration.GetClampedToMaxSize(3600.);
            afterform::Params P{B.Size, B.Firmness, B.Damping, B.Support, static_cast<afterform::Region>(B.Region)};
            if (S.bLastNeural != bNeural)
            {
                S.bLastNeural = bNeural;
                S.Model.reset();
                S.Learned.reset();
            }
            const afterform::Vec Input{F.X, F.Y, F.Z};
            auto D = bNeural ? S.Learned.step(Dt, Input, P) : S.Model.step(Dt, Input, P);
            if (B.Heavy > 0.f)
            {
                const FVector M = X.RestToWorld.UnrotateVector(Load - S.Accel)
                                  + X.ExternalAcceleration.GetClampedToMaxSize(3600.);
                D = afterform::hang(D + S.Sway.step(Dt, {M.X, M.Y, M.Z}, P) * FMath::Min(B.Heavy, 1.5f), B.Heavy);
            }
            S.Delta = FVector(D.x, D.y, D.z);
        }
        S.Velocity = Velocity;
        S.Previous = X.Position;
        S.LastDt = Dt;
        S.Frames = FMath::Min(3, S.Frames + 1);
    }
}
void UAfterformComponent::Apply()
{
    if (!IsValid(Mesh) || !Mesh->GetSkeletalMeshAsset())
        return;
    if (!bSimulate || State.Num() != Bindings.Num())
    {
        ResetMotion();
        return;
    }
    for (int32 I = 0; I < State.Num(); ++I)
    {
        const FVector D = GetOffset(I) / FMath::Max(.01f, Bindings[I].MorphSpanCm);
        for (int32 K = 0; K < 3; ++K)
            SetMorph(State[I].Axes[K], FMath::Clamp(float(D[K]), -1.f, 1.f));
        const float Amount = FMath::Clamp(Weight, 0.f, 1.f);
        SetMorph(State[I].Crease, Amount * FMath::Clamp(float(State[I].Fold.crease), -1.2f, 1.2f));
        SetMorph(State[I].Stretch, Amount * FMath::Clamp(float(State[I].Fold.stretch), -.2f, 1.2f));
    }
}
void UAfterformComponent::TickComponent(float Dt, ELevelTick TickType, FActorComponentTickFunction* TickFn)
{
    Super::TickComponent(Dt, TickType, TickFn);
    if (!bReadBones || !Mesh || !Mesh->GetSkeletalMeshAsset())
        return;
    if (!bSimulate)
    {
        ResetMotion();
        return;
    }
    TArray<FAfterformSample, TInlineAllocator<16>> Samples;
    Samples.Reserve(Bindings.Num());
    const auto& Ref = Mesh->GetSkeletalMeshAsset()->GetRefSkeleton();
    for (const auto& B : Bindings)
    {
        int32 Index = Mesh->GetBoneIndex(B.Bone);
        if (Index == INDEX_NONE)
        {
            ResetMotion();
            return;
        }
        const auto Bone = Mesh->GetSocketTransform(B.Bone);
        auto Bind = [&Ref](int32 J)
        {
            FTransform T = FTransform::Identity;
            for (; J != INDEX_NONE; J = Ref.GetParentIndex(J))
                T = T * Ref.GetRefBonePose()[J];
            return T;
        };
        const FTransform Rest = Bind(Index);
        FAfterformSample Sample{Bone.TransformPosition(B.Offset),
                                Bone.GetRotation() * Rest.GetRotation().Inverse()};
        const int32 LimbIndex = B.LimbBone.IsNone() ? INDEX_NONE : Mesh->GetBoneIndex(B.LimbBone);
        if (LimbIndex != INDEX_NONE)
        {
            // The same patch of skin seen from the limb, so a moving leg pulls on it.
            const auto Limb = Mesh->GetSocketTransform(B.LimbBone);
            const FTransform LimbRest = Bind(LimbIndex);
            const FVector There = LimbRest.InverseTransformPosition(Rest.TransformPosition(B.Offset));
            Sample.Position = FMath::Lerp(Sample.Position, Limb.TransformPosition(There),
                                          double(FMath::Clamp(B.LimbShare, 0.f, 1.f)));
            Sample.Limb = Sample.RestToWorld.UnrotateVector(
                (Limb.GetRotation() * LimbRest.GetRotation().Inverse()).RotateVector(FVector(0, 0, -1)));
        }
        Samples.Add(Sample);
    }
    Advance(Dt, Samples);
    Apply();
}
