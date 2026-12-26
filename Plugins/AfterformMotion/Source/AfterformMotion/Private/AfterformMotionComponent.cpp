#include "AfterformMotionComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"

DEFINE_LOG_CATEGORY_STATIC(LogAfterformMotion, Log, All);

UAfterformMotionComponent::UAfterformMotionComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickGroup = TG_PrePhysics;
}
void UAfterformMotionComponent::BeginPlay()
{
    Super::BeginPlay();
    if (Mesh || !GetOwner())
        return;
    const ACharacter* Character = Cast<ACharacter>(GetOwner());
    BindMesh(Character ? Character->GetMesh() : GetOwner()->FindComponentByClass<USkeletalMeshComponent>());
}
void UAfterformMotionComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    Release();
    Super::EndPlay(Reason);
}
void UAfterformMotionComponent::Release()
{
    if (IsValid(Mesh))
    {
        Mesh->UnregisterOnBoneTransformsFinalizedDelegate(Finalized);
        Mesh->RemoveTickPrerequisiteComponent(this);
    }
    Finalized.Reset();
    Mesh = nullptr;
    Base = nullptr;
    Body.Unbind();
    bFresh = true;
}
bool UAfterformMotionComponent::BindMesh(USkeletalMeshComponent* Target)
{
    Release();
    Problem.Reset();
    if (!IsValid(Target) || !Target->GetSkeletalMeshAsset())
    {
        Problem = TEXT("No skeletal mesh to bind");
        return false;
    }
    Mesh = Target;
    BoundAsset = Target->GetSkeletalMeshAsset();
    BoundScale = Target->GetComponentScale().GetAbsMax();
    Body.Seed = FCrc::StrCrc32(*GetNameSafe(GetOwner()));
    if (!Body.Bind(Target->GetSkeletalMeshAsset()->GetRefSkeleton(), Bones, BoundScale, HeelCm, ToeCm, Problem))
    {
        UE_LOG(LogAfterformMotion, Warning, TEXT("%s: %s"), *GetNameSafe(GetOwner()), *Problem);
        return false;
    }
    Body.Wear(Walk, .01f);
    // First the game moves the actor, then the feet are solved, then the mesh is posed.
    if (AActor* Owner = GetOwner())
    {
        AddTickPrerequisiteActor(Owner);
        if (const ACharacter* Character = Cast<ACharacter>(Owner))
            if (Character->GetCharacterMovement())
                AddTickPrerequisiteComponent(Character->GetCharacterMovement());
    }
    Mesh->AddTickPrerequisiteComponent(this);
    Finalized = Mesh->RegisterOnBoneTransformsFinalizedDelegate(
        FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateUObject(this, &UAfterformMotionComponent::OnPose));
    return true;
}
void UAfterformMotionComponent::SetWalk(EAfterformWalk NewWalk, float BlendSeconds)
{
    Walk = NewWalk;
    Body.Wear(NewWalk, BlendSeconds);
}
void UAfterformMotionComponent::Dance(EAfterformDance Which, float BeatsPerMinute, bool bMirror)
{
    Body.Play(Which, BeatsPerMinute, bMirror);
}
double UAfterformMotionComponent::Ground(const FVector& From) const
{
    const UWorld* World = GetWorld();
    if (!bFindGround || !World)
        return From.Z;
    FCollisionQueryParams Params(SCENE_QUERY_STAT(AfterformGround), false, GetOwner());
    FHitResult Hit;
    const FVector Up(0., 0., StepHeight);
    if (World->LineTraceSingleByChannel(Hit, From + Up, From - Up, GroundChannel, Params) && !Hit.bStartPenetrating
        && Hit.ImpactNormal.Z > .5)
        return Hit.ImpactPoint.Z;
    return From.Z;
}
void UAfterformMotionComponent::TickComponent(float Delta, ELevelTick TickType, FActorComponentTickFunction* TickFn)
{
    Super::TickComponent(Delta, TickType, TickFn);
    if (!IsValid(Mesh) || TickType == LEVELTICK_ViewportsOnly || IsNetMode(NM_DedicatedServer) || !(Delta > 0.f))
        return;
    if (BoundAsset.Get() != Mesh->GetSkeletalMeshAsset()
        || !FMath::IsNearlyEqual(BoundScale, Mesh->GetComponentScale().GetAbsMax(), 1.e-3))
        BindMesh(Mesh); // another body or another size
    if (!Body.IsBound())
        return;

    const FTransform T = Mesh->GetComponentTransform();
    const FVector Forward = T.TransformVectorNoScale(FVector(FMath::Cos(Body.Forward()), FMath::Sin(Body.Forward()), 0.));
    const double Yaw = FMath::Atan2(Forward.Y, Forward.X);
    FVector Floor = T.GetLocation();

    // Standing on something that moves is not walking.
    const ACharacter* Character = Cast<ACharacter>(GetOwner());
    UPrimitiveComponent* On = Character ? Cast<UPrimitiveComponent>(Character->GetMovementBaseObject()) : nullptr;
    FVector Ride = FVector::ZeroVector;
    if (On && On->Mobility == EComponentMobility::Movable)
    {
        const FTransform Now = On->GetComponentTransform();
        if (Base.Get() == On && !bFresh)
            Ride = Now.TransformPosition(BaseWas.InverseTransformPosition(Was)) - Was;
        BaseWas = Now;
        Base = On;
    }
    else
        Base = nullptr;
    if (!Ride.IsNearlyZero())
        Body.Carry(Ride);

    const float Pace = bFresh ? 0.f : float((Floor - Was - Ride).Size2D() / Delta);
    Speed += (Pace - Speed) * (1.f - FMath::Exp(-Delta * 12.f));
    Was = Floor;
    const UCharacterMovementComponent* Move = Character ? Character->GetCharacterMovement() : nullptr;
    const bool bOnFoot = !Move || Move->MovementMode == MOVE_None || (Move->IsMovingOnGround() && !Move->IsCrouching());
    // Hand over a little below and above the limit, so a jogger does not flicker between the two.
    const bool bWalkable = Speed < MaxWalkSpeed * (Fade > .5f ? 1.05f : .95f);
    const bool bUse = Weight > 0.f && bOnFoot && bWalkable && !Mesh->IsSimulatingPhysics();
    const bool bArrive = bUse && Fade <= 0.f;
    Fade = bFresh && bUse ? 1.f : FMath::FInterpConstantTo(Fade, bUse ? 1.f : 0.f, Delta, 5.f);
    bFresh = false;
    if (Fade <= 0.f)
        return;
    if (bOnFoot)
        Floor.Z = Ground(Floor);
    auto Under = [this](const FVector& From) { return Ground(From); };
    if (bArrive)
        Body.Place(Floor, Yaw, Under);

    Body.Style.armSwing = ArmSwing;
    Body.Style.swagger = HipSway;
    Body.Style.bounce = Bounce;
    Body.Style.stepLength = StepLength;
    Body.Style.width = StepWidth;
    Body.Advance(Delta, Floor, Yaw, Under);
}
void UAfterformMotionComponent::OnPose()
{
    // Runs after any animation, blueprint or post process, and before attachments, bounds and
    // rendering read the pose. The skeleton was written this frame, so nothing accumulates.
    if (!IsValid(Mesh) || !Body.IsBound() || BoundAsset.Get() != Mesh->GetSkeletalMeshAsset() || Fade <= 0.f)
        return;
    auto& Pose = const_cast<TArray<FTransform>&>(Mesh->GetComponentSpaceTransforms());
    FAfterformBlend Blend;
    Blend.Weight = GetActiveWeight();
    Blend.UpperBody = UpperBody;
    Blend.Arms = Arms;
    Blend.bAnimated = Mesh->GetAnimInstance() != nullptr;
    Body.Pose(Pose, Mesh->GetComponentTransform(), Blend, Mesh->RequiredBones);
    if (Mesh->Bodies.Num() > 0 && !Mesh->IsSimulatingPhysics())
        Mesh->UpdateKinematicBonesToAnim(Pose, ETeleportType::None, true);
}
