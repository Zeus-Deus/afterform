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
    if (IsValid(Mesh))
        for (const FState& S : State)
            for (auto Axis : S.Axes)
                if (!Axis.IsNone())
                    Mesh->SetMorphTarget(Axis, 0.f);
    State.Reset();
    ClearRegionLoads();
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
        if (S.Prefix != B.MorphPrefix)
        {
            if (Mesh)
                for (auto Axis : S.Axes)
                    if (!Axis.IsNone())
                        Mesh->SetMorphTarget(Axis, 0.f);
            S = FState{};
            S.Prefix = B.MorphPrefix;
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
        }
        if (X.Position.ContainsNaN() || X.RestToWorld.ContainsNaN())
            continue;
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
            const auto D = bNeural ? S.Learned.step(Dt, Input, P) : S.Model.step(Dt, Input, P);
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
            if (!State[I].Axes[K].IsNone())
                Mesh->SetMorphTarget(State[I].Axes[K], FMath::Clamp(float(D[K]), -1.f, 1.f));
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
        FQuat Rest = FQuat::Identity;
        for (int32 J = Index; J != INDEX_NONE; J = Ref.GetParentIndex(J))
            Rest = Ref.GetRefBonePose()[J].GetRotation() * Rest;
        Samples.Add(FAfterformSample{Bone.TransformPosition(B.Offset), Bone.GetRotation() * Rest.Inverse()});
    }
    Advance(Dt, Samples);
    Apply();
}
