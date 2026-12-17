#include "StudioMotion.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNodeBase.h"
#include "Engine/SkeletalMesh.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/MemoryReader.h"

struct FStudioProxy : public FAnimInstanceProxy
{
    explicit FStudioProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}
    TArray<FTransform> Local;
    virtual void PreUpdate(UAnimInstance* Instance, float Seconds) override
    {
        FAnimInstanceProxy::PreUpdate(Instance, Seconds);
        Local = static_cast<UStudioAnim*>(Instance)->Transforms;
    }
    virtual bool Evaluate(FPoseContext& Output) override
    {
        Output.ResetToRefPose();
        for (FCompactPoseBoneIndex Bone : Output.Pose.ForEachBoneIndex())
        {
            const int32 Index = Output.Pose.GetBoneContainer().MakeMeshPoseIndex(Bone).GetInt();
            if (Local.IsValidIndex(Index))
                Output.Pose[Bone] = Local[Index];
        }
        return true;
    }
};
FAnimInstanceProxy* UStudioAnim::CreateAnimInstanceProxy()
{
    return new FStudioProxy(this);
}
void UStudioAnim::DestroyAnimInstanceProxy(FAnimInstanceProxy* P)
{
    delete static_cast<FStudioProxy*>(P);
}

void FStudioFrame::Mix(const FStudioFrame& Other, double Alpha)
{
    Translation = FMath::Lerp(Translation, Other.Translation, Alpha);
    Flight = FMath::Lerp(Flight, Other.Flight, Alpha);
    for (int32 I = 0; I < Rotation.Num(); ++I)
        Rotation[I] = FQuat::Slerp(Rotation[I], Other.Rotation[I], Alpha);
}
FStudioFrame FStudioClip::Sample(double Phase, bool bLoop) const
{
    const int32 N = Frames.Num();
    const double T = bLoop ? FMath::Frac(Phase) * N : FMath::Clamp(Phase, 0., 1.) * (N - 1);
    const int32 Base = FMath::Clamp(int32(T), 0, N - 1);
    FStudioFrame Out = Frames[Base];
    Out.Mix(Frames[(Base + 1) % N], T - Base);
    return Out;
}
bool FStudioMotion::Load(const FString& Name, USkeletalMesh* Mesh)
{
    TArray<uint8> Bytes;
    if (!Mesh
        || !FFileHelper::LoadFileToArray(Bytes,
                                         *(FPaths::ProjectContentDir() / TEXT("Motion") / (Name + TEXT(".afm"))))
        || Bytes.Num() < 8)
        return false;
    FMemoryReader Ar(Bytes, true);
    uint32 Magic = 0, Count = 0;
    Ar << Magic << Count;
    if (Magic != 0x314d4641 || Count != 20)
        return false;
    const auto& Ref = Mesh->GetRefSkeleton();
    Joints.Reset();
    if (Ref.GetNum() != int32(Count))
        return false;
    TArray<FTransform> Base;
    for (int32 I = 0; I < Ref.GetNum(); ++I)
    {
        int32 Parent = Ref.GetParentIndex(I);
        const auto& Local = Ref.GetRefBonePose()[I];
        Base.Add(Parent >= 0 ? Local * Base[Parent] : Local);
    }
    auto Position = [&]()
    {
        float X = 0, Y = 0, Z = 0;
        Ar << X << Y << Z;
        return FVector(X, Y, Z);
    };
    for (int32 I = 0; I < int32(Count); ++I)
    {
        char Label[25] = {};
        Ar.Serialize(Label, 24);
        FBodyJoint J;
        J.Name = FName(UTF8_TO_TCHAR(Label));
        Ar << J.Parent;
        J.Rest = Position();
        J.MeshIndex = Ref.FindBoneIndex(J.Name);
        if (!Base.IsValidIndex(J.MeshIndex) || J.Parent >= I || (I != 0 && J.Parent < 0) || J.Rest.ContainsNaN())
            return false;
        J.RestOrientation = Base[J.MeshIndex].GetRotation();
        if (!Base[J.MeshIndex].GetLocation().Equals(J.Rest, .05))
        {
            UE_LOG(LogTemp, Error, TEXT("AF_BIND mismatch %s - expected %s got %s"), *J.Name.ToString(),
                   *J.Rest.ToString(), *Base[J.MeshIndex].GetLocation().ToString());
            return false;
        }
        Joints.Add(J);
    }
    for (auto& Clip : Clips)
    {
        int32 N = 0;
        Ar << N << Clip.Seconds << Clip.StrideCm;
        if (N < 2 || N > 4096 || Clip.Seconds <= 0 || !FMath::IsFinite(Clip.Seconds))
            return false;
        if (Ar.TotalSize() - Ar.Tell() < N * (12 + 16 * Count))
            return false;
        Clip.Frames.SetNum(N);
        for (auto& F : Clip.Frames)
        {
            F.Translation = Position();
            F.Rotation.SetNum(Count);
            for (FQuat& Q : F.Rotation)
            {
                float X = 0, Y = 0, Z = 0, W = 0;
                Ar << X << Y << Z << W;
                Q = FQuat(X, Y, Z, W);
                if (Q.ContainsNaN() || FMath::Abs(1. - Q.SizeSquared()) > .003)
                    return false;
                Q.Normalize();
            }
        }
    }
    return Ar.AtEnd() && !Ar.IsError() && LoadGround(Name);
}
bool FStudioMotion::LoadGround(const FString& Name)
{
    TArray<uint8> Data;
    if (!FFileHelper::LoadFileToArray(Data, *(FPaths::ProjectContentDir() / TEXT("Motion") / (Name + TEXT(".afg"))))
        || Data.Num() < 4)
        return false;
    FMemoryReader Ar(Data, true);
    uint32 Magic = 0;
    Ar << Magic;
    if (Magic != 0x31474641)
        return false;
    for (auto& Pair : Ground)
        for (auto& Foot : Pair)
        {
            int32 K = 0;
            Ar << Foot.Joint << K;
            if (K < 3 || K > 4096 || Ar.TotalSize() - Ar.Tell() < K * 12 || !Joints.IsValidIndex(Foot.Joint))
                return false;
            if (Joints[Foot.Joint].Name != TEXT("foot_l") && Joints[Foot.Joint].Name != TEXT("foot_r"))
                return false;
            Foot.Points.SetNum(K);
            Ar.Serialize(Foot.Points.GetData(), K * 12);
            for (const auto& P : Foot.Points)
                if (P.ContainsNaN() || P.SizeSquared() > 4900.)
                    return false;
        }
    for (auto& Clip : Clips)
    {
        int32 Count = 0;
        Ar << Count << Clip.StrideCm;
        if (Count != Clip.Frames.Num() || !FMath::IsFinite(Clip.StrideCm) || Clip.StrideCm < 0
            || Clip.StrideCm > 600)
            return false;
        for (auto& Fr : Clip.Frames)
        {
            float Correction = 0;
            Ar << Fr.Flight << Correction;
            if (!FMath::IsFinite(Fr.Flight + Correction) || Fr.Flight < 0 || Fr.Flight > 120
                || FMath::Abs(Correction) > 10)
                return false;
            Fr.Translation.Y += Correction;
        }
    }
    return Ar.AtEnd() && !Ar.IsError();
}
float FStudioMotion::PlacementError(const FStudioFrame& Pose, bool Barefoot) const
{
    // Sample the lower support function of each actual sole. Correct the *blended*
    // pose, not just the authored keyframes; preserve the flight component separately.
    double Bottom = 1.e7;
    for (const auto& Foot : Ground[Barefoot ? 1 : 0])
    {
        double Z = Pose.Translation.Z;
        for (int I = Foot.Joint; I > 0;)
        {
            int J = Joints[I].Parent;
            Z += Pose.Rotation[J].RotateVector(Joints[I].Rest - Joints[J].Rest).Z;
            I = J;
        }
        const FVector3f Up(Pose.Rotation[Foot.Joint].UnrotateVector(FVector::UpVector));
        float Floor = 1.e6f;
        for (const FVector3f& Point : Foot.Points)
            Floor = FMath::Min(Floor, Up.Dot(Point));
        Bottom = FMath::Min(Bottom, Z + Floor);
    }
    return float(Bottom) - Pose.Flight;
}
void FStudioMotion::Evaluate(const FStudioFrame& Pose, TArray<FTransform>& Local, TArray<FVector>& Position) const
{
    Local.SetNum(Joints.Num());
    Position.SetNum(Joints.Num());
    for (int32 I = 0; I < Joints.Num(); ++I)
    {
        const auto& J = Joints[I];
        const int32 P = J.Parent;
        const auto& Q = Pose.Rotation[I];
        const FQuat WorldQ = Q * J.RestOrientation;
        if (P < 0)
        {
            Local[J.MeshIndex] = FTransform(WorldQ, J.Rest);
            Position[I] = J.Rest;
            continue;
        }
        const FVector Delta = J.Rest - Joints[P].Rest + (I == 1 ? Pose.Translation : FVector::ZeroVector);
        Position[I] = Position[P] + Pose.Rotation[P].RotateVector(Delta);
        const FQuat Parent = Pose.Rotation[P] * Joints[P].RestOrientation;
        Local[J.MeshIndex] = FTransform((Parent.Inverse() * WorldQ).GetNormalized(),
                                        Joints[P].RestOrientation.UnrotateVector(Delta));
    }
}
