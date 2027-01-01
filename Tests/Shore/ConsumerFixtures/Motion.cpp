#include "CoreMinimal.h"
#include "Engine/World.h"
#include "Modules/ModuleManager.h"
#include "ReferenceSkeleton.h"
#include "UObject/Package.h"
#include "UObject/UObjectGlobals.h"
#include "AfterformBody.h"
#include "AfterformMotionComponent.h"

class FTideModule : public FDefaultGameModuleImpl
{
public:
    virtual void StartupModule() override
    {
        if (!IsRunningCommandlet())
            FCoreUObjectDelegates::PostLoadMapWithWorld.AddStatic(&Check);
    }
    // A plain body that looks along +X, built in code so the project needs no assets.
    static void Build(FReferenceSkeleton& Out, bool bFeet)
    {
        FReferenceSkeletonModifier Edit(Out, nullptr);
        TMap<FName, FVector> At;
        auto Add = [&](const TCHAR* Name, const TCHAR* Parent, FVector P)
        {
            const int32 Up = Parent ? Edit.FindBoneIndex(Parent) : INDEX_NONE;
            Edit.Add(FMeshBoneInfo(Name, Name, Up), FTransform(P - (Parent ? At[Parent] : FVector::ZeroVector)));
            At.Add(Name, P);
        };
        Add(TEXT("root"), nullptr, {0, 0, 0});
        Add(TEXT("pelvis"), TEXT("root"), {0, 0, 95});
        Add(TEXT("spine_01"), TEXT("pelvis"), {0, 0, 105});
        Add(TEXT("spine_02"), TEXT("spine_01"), {0, 0, 125});
        Add(TEXT("head"), TEXT("spine_02"), {2, 0, 155});
        for (int32 I = 0; I < 2; ++I)
        {
            const double S = I ? 1. : -1.;
            auto N = [&](const TCHAR* Name) { return FString(Name) + (I ? TEXT("_r") : TEXT("_l")); };
            Add(*N(TEXT("thigh")), TEXT("pelvis"), {0, 9 * S, 92});
            Add(*N(TEXT("calf")), *N(TEXT("thigh")), {2, 9 * S, 50});
            if (bFeet)
            {
                Add(*N(TEXT("foot")), *N(TEXT("calf")), {0, 9 * S, 9});
                Add(*N(TEXT("ball")), *N(TEXT("foot")), {13, 9 * S, 2});
            }
            Add(*N(TEXT("upperarm")), TEXT("spine_02"), {0, 18 * S, 145});
            Add(*N(TEXT("lowerarm")), *N(TEXT("upperarm")), {0, 21 * S, 117});
            Add(*N(TEXT("hand")), *N(TEXT("lowerarm")), {5, 22 * S, 92});
        }
    }
    static void Check(UWorld* World)
    {
        if (!World || !World->IsGameWorld())
            return;
#define VERIFY_LAYER(Expr)                                                                                         \
    do                                                                                                             \
    {                                                                                                              \
        if (!(Expr))                                                                                               \
        {                                                                                                          \
            UE_LOG(LogTemp, Error, TEXT("MOTION FAIL line %d: %s"), __LINE__, TEXT(#Expr));                        \
            return;                                                                                                \
        }                                                                                                          \
    } while (false)
        auto* Component = NewObject<UAfterformMotionComponent>();
        VERIFY_LAYER(Component && Component->FindFunction(TEXT("SetWalk")) && Component->FindFunction(TEXT("Dance")));
        VERIFY_LAYER(!Component->BindMesh(nullptr) && !Component->GetProblem().IsEmpty());

        FReferenceSkeleton Skeleton, Broken;
        Build(Skeleton, true);
        Build(Broken, false);
        FAfterformBody Body;
        FString Problem;
        VERIFY_LAYER(!Body.Bind(Broken, {}, 1., 0.f, 0.f, Problem) && Problem.Contains(TEXT("foot")));
        VERIFY_LAYER(Body.Bind(Skeleton, {}, 1., 0.f, 0.f, Problem) && Problem.IsEmpty());

        TArray<FTransform> Rest;
        for (int32 I = 0; I < Skeleton.GetNum(); ++I)
        {
            const int32 Up = Skeleton.GetParentIndex(I);
            Rest.Add(Up == INDEX_NONE ? Skeleton.GetRefBonePose()[I] : Skeleton.GetRefBonePose()[I] * Rest[Up]);
        }
        // Walk far from the world origin, over a step, and measure the shoes on the posed skeleton.
        const FVector Start(250000., -90000., 400.);
        auto Ground = [&](const FVector& P) { return P.X > Start.X + 500. ? 412. : 400.; };
        const int32 Feet[2] = {Skeleton.FindBoneIndex(TEXT("foot_l")), Skeleton.FindBoneIndex(TEXT("foot_r"))};
        FAfterformBlend Blend;
        Blend.bAnimated = false;
        FVector Was[2];
        bool bDown[2] = {false, false};
        int32 Steps = 0;
        double Slip = 0., Low = 100.;
        Body.Place(Start, 0., Ground);
        Body.Wear(EAfterformWalk::Casual, .5f);
        for (int32 Frame = 0; Frame < 600; ++Frame)
        {
            FVector Floor = Start + FVector(Frame * 100. / 60., 0., 0.);
            Floor.Z = Ground(Floor);
            Body.Advance(1. / 60., Floor, 0., Ground);
            TArray<FTransform> Pose = Rest;
            const FTransform Mesh(Floor);
            Body.Pose(Pose, Mesh, Blend);
            for (const FTransform& T : Pose)
                VERIFY_LAYER(!T.ContainsNaN());
            for (int32 I = 0; I < 2; ++I)
            {
                const FVector Ball = Mesh.TransformPosition(Pose[Feet[I] + 1].GetTranslation());
                Low = FMath::Min(Low, Ball.Z - Ground(Ball));
                const bool bNow = Body.IsPlanted(I);
                // Between landing flat and lifting off, the ball of the foot may not travel.
                if (bNow && bDown[I] && Ball.Z - Ground(Ball) < 2.3)
                    Slip = FMath::Max(Slip, FVector::Dist2D(Ball, Was[I]));
                Steps += bNow && !bDown[I];
                bDown[I] = bNow;
                Was[I] = Ball;
            }
        }
        UE_LOG(LogTemp, Display, TEXT("MOTION TRACE steps %d slip %.3f cm lowest %.2f cm"), Steps, Slip, Low);
        VERIFY_LAYER(Steps > 12 && Slip < .5 && Low > -.5);
        // Hands pass outside wide hips.
        const int32 Hands[2] = {Skeleton.FindBoneIndex(TEXT("hand_l")), Skeleton.FindBoneIndex(TEXT("hand_r"))};
        double Gap[2] = {1000., 1000.};
        for (int32 Wide = 0; Wide < 2; ++Wide)
        {
            FAfterformBody Hip;
            VERIFY_LAYER(Hip.Bind(Skeleton, {}, 1., 0.f, 0.f, Problem, Wide ? 15.f : 0.f));
            Hip.Place(Start, 0., Ground);
            for (int32 Frame = 0; Frame < 240; ++Frame)
            {
                const FVector Floor = Start + FVector(Frame * 100. / 60., 0., 0.);
                Hip.Advance(1. / 60., Floor, 0., Ground);
                TArray<FTransform> Pose = Rest;
                Hip.Pose(Pose, FTransform(Floor), Blend);
                for (int32 I = 0; I < 2; ++I)
                {
                    const FVector Thigh = Pose[Skeleton.FindBoneIndex(I ? TEXT("thigh_r") : TEXT("thigh_l"))].GetTranslation();
                    const FVector Calf = Pose[Skeleton.FindBoneIndex(I ? TEXT("calf_r") : TEXT("calf_l"))].GetTranslation();
                    if (Frame > 30)
                        Gap[Wide] = FMath::Min(Gap[Wide], FMath::PointDistToSegment(Pose[Hands[I]].GetTranslation(), Thigh, Calf));
                }
            }
        }
        UE_LOG(LogTemp, Display, TEXT("MOTION HIPS wrist to thigh bone %.1f cm, wide hips %.1f cm"), Gap[0], Gap[1]);
        VERIFY_LAYER(Gap[1] > 13. && Gap[1] > Gap[0] + 1.);
        Body.Play(EAfterformDance::Salsa, 0.f, false);
        VERIFY_LAYER(Body.IsDancing() && Body.NaturalSpeed(EAfterformWalk::Old) > 10.f);
        UE_LOG(LogTemp, Display, TEXT("MOTION PASS %s steps=%d slip=%.3fcm"), *World->GetPackage()->GetName(), Steps, Slip);
#undef VERIFY_LAYER
    }
};
IMPLEMENT_PRIMARY_GAME_MODULE(FTideModule, Tide, "Tide");
