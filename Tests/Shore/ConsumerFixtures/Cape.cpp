#include "CoreMinimal.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "AfterformGarmentComponent.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "MaterialDomain.h"
#include "Materials/Material.h"
#include "Misc/ScopeExit.h"
#include "Modules/ModuleManager.h"
#include "ReferenceSkeleton.h"
#include "UObject/Package.h"

#define CAPE_CHECK(Expr)                                                                                           \
    do                                                                                                             \
    {                                                                                                              \
        if (!(Expr))                                                                                               \
        {                                                                                                          \
            UE_LOG(LogTemp, Error, TEXT("CAPE FAIL line %d: %s"), __LINE__, TEXT(#Expr));                          \
            return;                                                                                                \
        }                                                                                                          \
    } while (false)

class FCapeModule : public FDefaultGameModuleImpl
{
public:
    virtual void StartupModule() override
    {
        if (!IsRunningCommandlet() && !GIsEditor)
        {
            FCoreUObjectDelegates::PostLoadMapWithWorld.AddStatic(&CheckCape);
        }
    }

    static void CheckCape(UWorld* World)
    {
        if (!World || !World->IsGameWorld())
            return;
        AActor* Owner = World->SpawnActor<AActor>();
        CAPE_CHECK(Owner);
        auto* Wearer = NewObject<USkeletalMeshComponent>(Owner);
        Owner->SetRootComponent(Wearer);
        Wearer->RegisterComponent();
        Wearer->SetComponentTickEnabled(false);
        ON_SCOPE_EXIT
        {
            Wearer->SetSkinnedAsset(nullptr);
            Owner->Destroy();
        };

        // Only a reference rig and a component-space pose; don't initialize render LODs or animation.
        auto* Mesh = NewObject<USkeletalMesh>();
        const FTransform Spine(FVector(0, 0, 90)), Chest(FVector(0, 0, 34));
        {
            FReferenceSkeletonModifier Bones(Mesh->GetRefSkeleton(), nullptr);
            Bones.Add(FMeshBoneInfo(TEXT("spine"), TEXT("spine"), INDEX_NONE), Spine);
            Bones.Add(FMeshBoneInfo(TEXT("chest"), TEXT("chest"), 0), Chest);
        }
        Wearer->SetSkinnedAsset(Mesh);
        Wearer->SetComponentSpaceTransformsDoubleBuffering(false);
        auto& Pose = Wearer->GetEditableComponentSpaceTransforms();
        Pose = {Spine, Chest * Spine};
        CAPE_CHECK(Wearer->GetNumBones() == 2 && Wearer->GetBoneTransform(1).Equals(Chest * Spine));

        auto* Cape = NewObject<UAfterformGarmentComponent>(Owner);
        Cape->RegisterComponent();
        Cape->FastenerMaterial = UMaterial::GetDefaultMaterial(MD_Surface);
        for (const TCHAR* Name :
             {TEXT("Fit"), TEXT("ResetSeam"), TEXT("ClosedStitches"), TEXT("SeamPoint"), TEXT("SetZipOpen"),
              TEXT("PullTie"), TEXT("PullSeam"), TEXT("ReleaseVertex"), TEXT("SetUniformMoisture"),
              TEXT("SetWaterline"), TEXT("SetQualityLevel"), TEXT("HoldCordEnd"), TEXT("ReleaseCordEnd"),
              TEXT("GetCordPoints"), TEXT("ZipLocation"), TEXT("MoveZipTo"), TEXT("RegionResponse"),
              TEXT("HoldVertex"), TEXT("PickFabric")})
        {
            const UFunction* Fn = Cape->FindFunction(FName(Name));
            CAPE_CHECK(Fn && Fn->HasAnyFunctionFlags(FUNC_BlueprintCallable));
        }
        const auto Hero = UAfterformBudgetLibrary::ChooseQuality(0.f, EAfterformQuality::Hero);
        CAPE_CHECK(Hero == EAfterformQuality::Hero);
        Cape->SetQualityLevel(Hero);
        CAPE_CHECK(Cape->Fit(Wearer, TEXT("TideCape"), UMaterial::GetDefaultMaterial(MD_Surface)));
        CAPE_CHECK(Cape->PickFabric(FVector(NAN, 0, 0), FVector::ForwardVector) < 0);
        CAPE_CHECK(Cape->IsComponentTickEnabled() && Cape->Surface && Cape->Surface->IsRegistered());
        const auto& Pattern = Cape->Source();
        const auto& Cloth = Cape->Cloth;
        const int32 Count = Cape->ClosedStitches();
        CAPE_CHECK(Pattern.bones.size() == 2 && Pattern.bones[0] == "spine" && Pattern.bones[1] == "chest");
        CAPE_CHECK(Count > 5 && Count == int32(Pattern.seam.size()));
        CAPE_CHECK(Cloth.p.size() == Pattern.vertices.size() && Cloth.p.size() > 100);
        CAPE_CHECK(Cloth.stitches.size() == Pattern.seam.size() && Cloth.anchor.size() == Cloth.p.size());
        const auto* Section = Cape->Surface->GetProcMeshSection(0);
        CAPE_CHECK(Section && Section->ProcIndexBuffer.Num() == int32(Pattern.indices.size()));
        // AFU islands must split the draw mesh, not the physical mesh.
        const int32 DrawCount = Section->ProcVertexBuffer.Num();
        CAPE_CHECK(DrawCount > int32(Cloth.p.size()));
        auto Tick = [Cape](int32 Steps)
        {
            for (int32 I = 0; I < Steps; ++I)
                Cape->TickComponent(1.f / 120.f, LEVELTICK_All, &Cape->PrimaryComponentTick);
        };
        // Match every draw corner (including AFU splits) to its physical owner. Compare to the
        // known joint translation, not just the component's guides: those may be one frame stale too.
        auto DrawError = [&](FVector Offset, bool bPinsOnly)
        {
            const auto* Current = Cape->Surface->GetProcMeshSection(0);
            if (!Current || !Current->bSectionVisible || Current->ProcVertexBuffer.Num() != DrawCount
                || Current->ProcIndexBuffer.Num() != int32(Pattern.indices.size()))
                return 1.e9;
            double Worst = -1;
            for (int32 I = 0; I < Current->ProcIndexBuffer.Num(); ++I)
            {
                const auto Id = Pattern.indices[I];
                if (bPinsOnly && Cloth.anchor[Id].pin < .999f)
                    continue;
                const auto Rest = Pattern.vertices[Id].rest;
                const FVector Expected = FVector(Rest.x, Rest.y, Rest.z) + Offset;
                const auto& Draw = Current->ProcVertexBuffer[Current->ProcIndexBuffer[I]];
                Worst = FMath::Max(Worst, FVector::Dist(Draw.Position, Expected));
            }
            return Worst;
        };
        // Move only the chest: collar guides follow while spine-weighted hem guides stay put.
        const auto Collar = Cloth.stitches.front().a, Hem = Cloth.stitches.back().a;
        const float Top = Cloth.anchor[Collar].guide.x, Bottom = Cloth.anchor[Hem].guide.x;
        Pose[1].AddToTranslation(FVector(3, 0, 0));
        Tick(1);
        CAPE_CHECK(Cloth.work == 1 && FMath::IsNearlyEqual(Cloth.anchor[Collar].guide.x, Top + 3.f, .001f));
        CAPE_CHECK(FMath::IsNearlyEqual(Cloth.anchor[Hem].guide.x, Bottom, .001f));
        Pose[1] = Chest * Spine;
        Tick(1);

        Cape->ResetSeam(EAfterformClosure::Zipper);
        Cape->SetZipOpen(.5f);
        CAPE_CHECK(Cape->ClosedStitches() > 0 && Cape->ClosedStitches() < Count);
        FVector A, B;
        bool Closed = false;
        CAPE_CHECK(Cape->SeamPoint(0, false, A, Closed) && !Closed);
        CAPE_CHECK(Cape->SeamPoint(Count - 1, false, B, Closed) && Closed);
        Cape->SetZipOpen(1.f);
        CAPE_CHECK(Cape->ClosedStitches() == 0);
        Cape->SetZipOpen(0.f);
        CAPE_CHECK(Cape->ClosedStitches() == Count);
        Cape->ResetSeam(EAfterformClosure::Tie);
        Cape->PullTie(11.9f);
        CAPE_CHECK(Cape->ClosedStitches() == Count);
        Cape->PullTie(12.f);
        CAPE_CHECK(Cape->ClosedStitches() == 0);

        // Spatial inputs work with just Cloth and Core, not the sample pawn's clock or renderer.
        Cape->ResetSeam(EAfterformClosure::Zipper);
        Tick(2);
        FVector Tab;
        CAPE_CHECK(Cape->ZipLocation(Tab));
        CAPE_CHECK(Cape->SeamPoint(Count - 1, false, B, Closed) && Cape->MoveZipTo(B));
        CAPE_CHECK(Cape->ClosedStitches() <= 1);
        CAPE_CHECK(Cape->MoveZipTo(Tab) && Cape->ClosedStitches() >= Count - 1);
        Cape->ResetSeam(EAfterformClosure::Tie);
        Tick(25);
        TArray<FVector> CordA, CordB;
        CAPE_CHECK(!Cape->MoveZipTo(Tab) && !Cape->ZipLocation(Tab));
        CAPE_CHECK(Cape->GetCordPoints(false, CordA) && Cape->GetCordPoints(true, CordB));
        CAPE_CHECK(CordA.Num() == af::Cord::Count && CordB.Num() == CordA.Num());
        CAPE_CHECK(Cape->HoldCordEnd(false, CordA.Last()));
        Tick(1);
        CAPE_CHECK(Cape->ClosedStitches() == Count);
        CAPE_CHECK(Cape->HoldCordEnd(false, CordA.Last() + FVector(0, -22, 5)));
        Tick(25);
        CAPE_CHECK(Cape->ClosedStitches() == 0);
        Cape->ReleaseCordEnd();
        CAPE_CHECK(Cape->GetCordPoints(true, CordB) && Cape->HoldCordEnd(true, CordB.Last() + FVector(0, 19, 0)));
        Tick(4);
        CAPE_CHECK(Cape->Cords.held == 1 && Cape->ClosedStitches() == 0);
        Cape->ReleaseCordEnd();
        CAPE_CHECK(Cape->Cords.held == -1);
        for (int32 Slot = 2; Slot <= 4; ++Slot)
        {
            const auto* Trim = Cape->Surface->GetProcMeshSection(Slot);
            CAPE_CHECK(Trim && Trim->bSectionVisible && Trim->ProcIndexBuffer.Num() > 0);
        }
        // Independent fabric contact, through material regions painted on the exported cape.
        int32 Probe = INDEX_NONE;
        for (int32 I = 0; I < int32(Cloth.p.size()); ++I)
            if (Cloth.anchor[I].region >= 0 && Cloth.anchor[I].pin < .2f)
            {
                Probe = I;
                break;
            }
        CAPE_CHECK(Probe != INDEX_NONE);
        const auto& Node = Cloth.anchor[Probe];
        const FVector Centre(Node.guide.x, Node.guide.y, Node.guide.z);
        const FVector Outward(Node.normal.x, Node.normal.y, Node.normal.z);
        FAfterformCollider Pad;
        Pad.Start = Pad.End = Centre;
        Pad.RadiusCm = 6.f;
        Cape->PressurePads = {Pad};
        Cape->PadDepthCm = 6.f;
        Cape->PadOutward = Outward;
        Tick(8);
        const double Reaction = -FVector::DotProduct(Cape->RegionResponse(Node.region), Outward);
        CAPE_CHECK(Reaction > .1 && Cape->RegionResponse(-1).IsZero());
        Cape->PressurePads.Reset();
        CAPE_CHECK(Cape->HoldVertex(Probe, Centre + Outward * 8., 1.f));
        Tick(20);
        CAPE_CHECK((Cloth.p[Probe] - Node.guide).dot(Node.normal) > 3.f);
        Cape->ReleaseVertex();
        UE_LOG(LogTemp, Display,
               TEXT("CAPE CONTROL PASS: trim, both tips, spatial zip, cloth grip, pad response %.3f"), Reaction);
        Cape->ResetSeam(EAfterformClosure::Tear);
        Tick(24);
        CAPE_CHECK(Cape->ClosedStitches() == Count);
        CAPE_CHECK(Cape->SeamPoint(0, false, A, Closed) && Closed);
        CAPE_CHECK(Cape->SeamPoint(0, true, B, Closed) && Closed);
        const FVector Axis = (B - A).GetSafeNormal();
        CAPE_CHECK(Cape->PullSeam(0, Axis, 20.f));
        Tick(1);
        CAPE_CHECK(Cape->ClosedStitches() == Count);
        Tick(15);
        Cape->ReleaseVertex();
        const int32 Torn = Count - Cape->ClosedStitches();
        CAPE_CHECK(Torn > 0 && Torn < Count);
        CAPE_CHECK(Cape->SeamPoint(0, false, A, Closed) && !Closed);
        CAPE_CHECK(Cape->SeamPoint(0, true, B, Closed) && !Closed);
        const double Gap = FVector::Dist(A, B);
        CAPE_CHECK(Gap > Cape->BreakDistanceCm);
        Tick(48);
        CAPE_CHECK(Cape->ClosedStitches() == Count - Torn);

        Cape->SetWaterline(120.f);
        Tick(30);
        const float Wet = Cape->MeanMoisture;
        CAPE_CHECK(Wet > 0.f && Wet < 1.f && Cloth.anchor[Hem].wet > Cloth.anchor[Collar].wet);
        Cape->SetWaterline(0.f);
        Tick(30);
        CAPE_CHECK(Cape->MeanMoisture > 0.f && Cape->MeanMoisture < Wet);
        Cape->SetUniformMoisture(.5f);
        Tick(1);
        CAPE_CHECK(!Cape->bUseWaterline && Cloth.anchor[Collar].wet == .5f && Cloth.anchor[Hem].wet == .5f);
        Section = Cape->Surface->GetProcMeshSection(0);
        CAPE_CHECK(Section && Section->ProcVertexBuffer.Num() == DrawCount);
        const uint8 Red = Section->ProcVertexBuffer[0].Color.R;
        CAPE_CHECK(Red == 127 || Red == 128);

        const uint64 Work = Cloth.work;
        const auto Damage = Cloth.seam.damage;
        const auto Dormant = UAfterformBudgetLibrary::ChooseQuality(4000.f, Hero);
        CAPE_CHECK(Dormant == EAfterformQuality::Dormant);
        Cape->SetQualityLevel(Dormant);
        const bool bVisible = Cape->IsComponentTickEnabled() && Cape->Surface->IsVisible();
        const double EntryError = DrawError(FVector::ZeroVector, false);
        Pose[1].AddToTranslation(FVector(4, 0, 0));
        Tick(12);
        const double SleepError = DrawError(FVector(4, 0, 0), true);
        UE_LOG(LogTemp, Display, TEXT("CAPE dormant: visible+ticking=%d entry=%.3fcm moving pins=%.3fcm work=%llu"),
               bVisible, EntryError, SleepError, Cloth.work - Work);
        CAPE_CHECK(Work > 0 && Cloth.work == Work && Cloth.seam.damage == Damage);
        Cape->SetQualityLevel(Hero);
        CAPE_CHECK(Cape->IsComponentTickEnabled() && Cape->Surface->IsVisible());
        Tick(1);
        CAPE_CHECK(Cloth.work == Work + 1 && Cape->ClosedStitches() == Count - Torn);

        // Start each moving trial from the same fitted pose, with both tails and their trim enabled.
        auto Move = [&](double X)
        {
            Pose = {Spine, Chest * Spine};
            for (auto& Bone : Pose)
                Bone.AddToTranslation(FVector(X, 0, 0));
        };
        auto FitCape = [&]()
        { return Cape->Fit(Wearer, TEXT("TideCape"), UMaterial::GetDefaultMaterial(MD_Surface)); };
        Cape->Closure = EAfterformClosure::Tie;
        bool bAligned = true;
        for (auto Level : {Hero, EAfterformQuality::Lite})
        {
            const int32 Period = Level == Hero ? 2 : 8;
            Cape->SetQualityLevel(Level);
            Move(0);
            CAPE_CHECK(FitCape());
            double PinError = 0, TrimError = 0;
            for (int32 Frame = 1; Frame <= 16; ++Frame)
            {
                // 600 cm/s, with the same final guide at each solver boundary as the coarse run below.
                Move(Frame * 2.5);
                const auto* Rope = Cape->Surface->GetProcMeshSection(4);
                CAPE_CHECK(Rope && Rope->bSectionVisible && Rope->ProcVertexBuffer.Num());
                const FVector Start = Rope->ProcVertexBuffer[0].Position;
                const auto Speed = Cloth.velocity[Hem];
                Cape->TickComponent(1.f / 240.f, LEVELTICK_All, &Cape->PrimaryComponentTick);
                CAPE_CHECK(Cloth.work == uint64(Frame / Period) && Cape->Surface->IsVisible());
                const double Error = DrawError(FVector(Frame * 2.5, 0, 0), true);
                CAPE_CHECK(Error >= 0);
                PinError = FMath::Max(PinError, Error);
                if (Frame % Period)
                {
                    CAPE_CHECK((Cloth.velocity[Hem] - Speed).sq() == 0);
                    Rope = Cape->Surface->GetProcMeshSection(4);
                    CAPE_CHECK(Rope && Rope->bSectionVisible && Rope->ProcVertexBuffer.Num());
                    const FVector Delta = Rope->ProcVertexBuffer[0].Position - Start;
                    TrimError = FMath::Max(TrimError, FVector::Dist(Delta, FVector(2.5, 0, 0)));
                }
            }
            UE_LOG(LogTemp, Display, TEXT("CAPE 240Hz %s: pins=%.3fcm trim=%.3fcm steps=%llu"),
                   Level == Hero ? TEXT("Hero") : TEXT("Lite"), PinError, TrimError, Cloth.work);
            bAligned &= PinError < .01 && TrimError < .01;
            // Display-only updates must not add impulses or consume any of the solver's guide motion.
            const auto Positions = Cloth.p, Speeds = Cloth.velocity;
            const auto Tail = Cape->Cords.tails[0].end();
            Move(0);
            CAPE_CHECK(FitCape());
            for (int32 Frame = Period; Frame <= 16; Frame += Period)
            {
                Move(Frame * 2.5);
                Cape->TickComponent(Period / 240.f, LEVELTICK_All, &Cape->PrimaryComponentTick);
            }
            for (size_t I = 0; I < Cloth.p.size(); ++I)
                CAPE_CHECK((Positions[I] - Cloth.p[I]).norm() < .001f
                           && (Speeds[I] - Cloth.velocity[I]).norm() < .001f);
            CAPE_CHECK((Tail - Cape->Cords.tails[0].end()).norm() < .001f);
        }
        Cape->SetQualityLevel(Dormant);
        Cape->MarkedStitch = 3;
        CAPE_CHECK(FitCape());
        UE_LOG(LogTemp, Display, TEXT("CAPE dormant fit: visible=%d ticking=%d marked=%d"),
               Cape->Surface->IsVisible(), Cape->IsComponentTickEnabled(), Cape->MarkedStitch);
        CAPE_CHECK(bVisible && EntryError < .01 && SleepError < .01 && bAligned);
        CAPE_CHECK(Cape->IsComponentTickEnabled() && Cape->Surface->IsVisible() && Cape->MarkedStitch == -1);
        Move(50);
        Tick(1);
        CAPE_CHECK(Cloth.work == 0 && DrawError(FVector(50, 0, 0), false) < .01);
        Cape->EnableMotion(false);
        Cape->SetQualityLevel(Hero);
        Tick(1);
        CAPE_CHECK(!Cape->IsComponentTickEnabled() && !Cape->Surface->IsVisible() && Cloth.work == 0);
        Cape->SetQualityLevel(Dormant);
        Cape->EnableMotion(true);
        CAPE_CHECK(Cape->IsComponentTickEnabled() && Cape->Surface->IsVisible());
        Cape->SetQualityLevel(Hero);
        Tick(1);
        CAPE_CHECK(Cloth.work == 1);
        Cape->bManualClock = true;
        CAPE_CHECK(FitCape() && !Cape->IsComponentTickEnabled() && Cape->Surface->IsVisible());
        Cape->SetQualityLevel(Dormant);
        Cape->SetQualityLevel(Hero);
        CAPE_CHECK(!Cape->IsComponentTickEnabled() && Cloth.work == 0);
        UE_LOG(LogTemp, Display,
               TEXT("CAPE PASS %s points=%d draw=%d zip=%d tie=12cm torn=%d gap=%.2fcm wet=%.4f dormant=visible"),
               *World->GetPackage()->GetName(), int32(Cloth.p.size()), DrawCount, Count, Torn, Gap, Wet);
    }
};

#undef CAPE_CHECK
IMPLEMENT_PRIMARY_GAME_MODULE(FCapeModule, Tide, "Tide");
