#include "AfterformAxisCheck.h"
#include "Engine/SkeletalMesh.h"
#include "Animation/MorphTarget.h"

FVector UAfterformAxisCheck::GetPeak(USkeletalMesh* Mesh, FName Prefix, int32 Axis)
{
#if WITH_EDITOR
    if (!IsValid(Mesh) || Axis < 0 || Axis > 2) return FVector::ZeroVector;
    const TCHAR* Suffix[] = {TEXT("X"), TEXT("Y"), TEXT("Z")};
    const FName Key(*(Prefix.ToString()+Suffix[Axis]));
    if (const UMorphTarget* Shape=Mesh->FindMorphTarget(Key))
    {
        FVector Peak=FVector::ZeroVector;
        for (const FMorphTargetDelta& Point : Shape->GetMorphTargetDeltas(0))
        {
            const FVector Delta(Point.PositionDelta);
            if (FMath::Abs(Delta[Axis]) > FMath::Abs(Peak[Axis])) Peak=Delta;
        }
        return Peak;
    }
#endif
    return FVector::ZeroVector;
}
