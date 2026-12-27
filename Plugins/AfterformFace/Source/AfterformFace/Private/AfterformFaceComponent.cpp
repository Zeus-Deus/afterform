#include "AfterformFaceComponent.h"
#include "AFPerformance.h"
#include "AFRigs.h"
#include "AfterformLips.inl"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNode_LinkedInputPose.h"
#include "Animation/MorphTarget.h"
#include "AnimationRuntime.h"
#include "Async/Async.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformProcess.h"
#include "HAL/PlatformTime.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundWave.h"
#include "Sound/SoundWaveProcedural.h"
#include "Sound/SoundWaveProxyReader.h"

DEFINE_LOG_CATEGORY_STATIC(LogAfterformFace, Log, All);

namespace
{
const af::Ear& Ear()
{
    static const af::Ear Shared = []
    {
        af::Ear E;
        ensure(E.load(GAfterformLips, sizeof(GAfterformLips)));
        return E;
    }();
    return Shared;
}
// jawOpen, JawOpen, jaw_open, eyeBlinkLeft, eyeBlink_L and Head.eyeBlink_L all mean the same.
FString Plain(FString Name)
{
    int32 Dot;
    if (Name.FindLastChar(TEXT('.'), Dot))
        Name.RightChopInline(Dot + 1);
    FString Out;
    for (TCHAR C : Name)
        if (FChar::IsAlnum(C))
            Out += FChar::ToLower(C);
    if (Out.EndsWith(TEXT("left")))
        Out.LeftChopInline(3);
    else if (Out.EndsWith(TEXT("right")))
        Out.LeftChopInline(4);
    return Out;
}
// Hands our values to the graph that turns them into a MetaHuman's face. It sits where that graph asks for
// the animation it follows, so the game's own animation arrives as before, with the face added.
struct FFaceCurves : FAnimNode_Base
{
    FAnimNode_LinkedInputPose* From = nullptr;
    TArray<TPair<FName, float>> Values;
    float Weight = 0.f;
    virtual void Evaluate_AnyThread(FPoseContext& Output) override
    {
        if (From && From->bIsCachedInputPoseInitialized && From->CachedInputPose.IsValid()
            && Output.Pose.GetNumBones() == From->CachedInputPose.GetNumBones())
        {
            Output.Pose.CopyBonesFrom(From->CachedInputPose);
            Output.Curve.CopyFrom(From->CachedInputCurve);
            Output.CustomAttributes.CopyFrom(From->CachedAttributes);
        }
        else
            Output.ResetToRefPose();
        if (Weight > 0.f)
            for (const TPair<FName, float>& V : Values)
                Output.Curve.Set(V.Key, FMath::Lerp(Output.Curve.Get(V.Key), V.Value, Weight));
    }
};
// Never made; only a way to reach what the engine keeps for relatives.
struct FAnimPeek : UAnimInstance
{
    static FAnimInstanceProxy* Proxy(UAnimInstance* Of)
    {
        return GetProxyOnGameThreadStatic<FAnimInstanceProxy>(Of);
    }
};
bool IsMetaHuman(const USkeletalMesh* Asset)
{
    const FReferenceSkeleton& Bones = Asset->GetRefSkeleton();
    return Bones.FindBoneIndex(TEXT("FACIAL_L_Eye")) != INDEX_NONE
           && Bones.FindBoneIndex(TEXT("FACIAL_C_Jaw")) != INDEX_NONE;
}
struct FHeardLine
{
    std::vector<af::Heard> Heard;
    af::Line Line;
    bool bWords = false;
    bool bUnread = false; // there were words, but they could not be followed
    float Seconds = 0.f;
};
// All of a compressed sound as mono samples. Works in a packaged game too.
TArray<float> Decode(const TSharedRef<const FSoundWaveData>& Data, int32& Rate)
{
    TArray<float> Mono;
    PRAGMA_DISABLE_DEPRECATION_WARNINGS
    FSoundWaveProxyReader::FSettings Settings;
    const TUniquePtr<FSoundWaveProxyReader> Reader = FSoundWaveProxyReader::Create(Data, Settings);
    if (!Reader || Reader->GetNumChannels() < 1)
        return Mono;
    Rate = int32(Reader->GetSampleRate());
    const int32 Channels = Reader->GetNumChannels(), Total = Reader->GetNumFramesInWave();
    Mono.Reserve(Total);
    Audio::FAlignedFloatBuffer Block;
    Block.SetNumZeroed(1024 * Channels);
    // A long sound streams in from disk: nothing yet does not mean nothing more.
    const double GiveUp = FPlatformTime::Seconds() + 5.;
    while (Mono.Num() < Total)
    {
        const int32 Got = Reader->PopAudio(Block) / Channels;
        if (Got <= 0)
        {
            if (!Reader->CanProduceMoreAudio() || FPlatformTime::Seconds() > GiveUp)
                break;
            FPlatformProcess::Sleep(.005f);
            continue;
        }
        for (int32 I = 0; I < Got; ++I)
        {
            float Sum = 0.f;
            for (int32 C = 0; C < Channels; ++C)
                Sum += Block[I * Channels + C];
            Mono.Add(Sum / Channels);
        }
    }
    PRAGMA_ENABLE_DEPRECATION_WARNINGS
    return Mono;
}
} // namespace

struct UAfterformFaceComponent::FState
{
    af::Performer Performer;
    TArray<FName> Names[af::Shapes];
    float Gains[af::Shapes];
    TSharedPtr<FHeardLine> Line;
    TUniquePtr<af::Listener> Live;
    float LiveQuiet = 9.f;
    float Time = 0.f;
    float Fade = 0.f;
    int32 Take = 0;
    int32 Eye[2] = {INDEX_NONE, INDEX_NONE};
    int32 Head = INDEX_NONE;
    FVector Front = FVector::ZeroVector; // where the face looks, in its mesh
    // Every mesh of this character that poses its own head: the face, and the body it sits on.
    struct FTurned
    {
        TWeakObjectPtr<USkeletalMeshComponent> Mesh;
        TWeakObjectPtr<UObject> Asset;
        FDelegateHandle Handle;
        int32 Neck = INDEX_NONE, Head = INDEX_NONE;
        FQuat Before = FQuat::Identity, After = FQuat::Identity;
        FQuat Rest = FQuat::Identity;
    };
    TArray<FTurned> Turned;
    bool bShown = false;
    bool bMetaHuman = false;
    FFaceCurves Curves;
    TWeakObjectPtr<UAnimInstance> Linked;
    explicit FState(uint32 Seed) : Performer(Seed) {}
};

UAfterformFaceComponent::UAfterformFaceComponent(FVTableHelper& Helper) : Super(Helper)
{
}
UAfterformFaceComponent::UAfterformFaceComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickGroup = TG_PrePhysics;
}
UAfterformFaceComponent::~UAfterformFaceComponent() = default;

void UAfterformFaceComponent::BeginPlay()
{
    Super::BeginPlay();
    if (!Mesh)
        FindFace();
}
bool UAfterformFaceComponent::FindFace()
{
    if (!GetOwner())
        return false;
    // Bodies are often built from several meshes. The one that knows how to blink is the face.
    USkeletalMeshComponent* Best = nullptr;
    int32 Most = -1;
    TInlineComponentArray<USkeletalMeshComponent*> All(GetOwner());
    for (USkeletalMeshComponent* M : All)
    {
        int32 Count = 0;
        if (const USkeletalMesh* Asset = M->GetSkeletalMeshAsset())
            for (const UMorphTarget* T : Asset->GetMorphTargets())
                for (int32 I = 0; T && I < af::Shapes; ++I)
                    Count += Plain(T->GetName()) == Plain(ANSI_TO_TCHAR(af::shapeName(I)));
        if (M->GetSkeletalMeshAsset() && IsMetaHuman(M->GetSkeletalMeshAsset()))
            Count = af::Shapes;
        if (Count > Most)
        {
            Most = Count;
            Best = M;
        }
    }
    if (!Best || !Best->GetSkeletalMeshAsset())
    {
        Problem = TEXT("No skeletal mesh on this actor yet");
        return false;
    }
    return BindMesh(Best);
}
void UAfterformFaceComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    StopSpeaking();
    Release();
    Super::EndPlay(Reason);
}
void UAfterformFaceComponent::OnUnregister()
{
    // Never leave a graph pointing at something that is about to go.
    Unlink();
    Super::OnUnregister();
}
void UAfterformFaceComponent::Release()
{
    if (IsValid(Mesh))
    {
        if (State && State->bShown)
            for (const TArray<FName>& Names : State->Names)
                for (FName N : Names)
                    Mesh->SetMorphTarget(N, 0.f);
        Unlink();
        Mesh->RemoveTickPrerequisiteComponent(this);
    }
    if (State)
        for (const FState::FTurned& T : State->Turned)
            if (USkeletalMeshComponent* M = T.Mesh.Get())
                M->UnregisterOnBoneTransformsFinalizedDelegate(T.Handle);
    Mesh = nullptr;
}
void UAfterformFaceComponent::Unlink()
{
    if (!State || !State->Curves.From)
        return;
    // The graph may be gone already, and then so is its side of the link.
    if (UAnimInstance* Graph = State->Linked.Get())
    {
        FAnimPeek::Proxy(Graph); // waits for any work still using it
        if (Graph->GetLinkedInputPoseNode() == State->Curves.From
            && State->Curves.From->InputPose.GetLinkNode() == &State->Curves)
            State->Curves.From->DynamicUnlink();
    }
    State->Curves.From = nullptr;
    State->Linked.Reset();
}
void UAfterformFaceComponent::Link()
{
    UAnimInstance* Graph = Mesh->GetPostProcessInstance();
    if (Graph && Graph == State->Linked.Get() && State->Curves.From
        && Graph->GetLinkedInputPoseNode() == State->Curves.From
        && State->Curves.From->InputPose.GetLinkNode() == &State->Curves)
        return;
    Unlink();
    FAnimNode_LinkedInputPose* Input = Graph ? Graph->GetLinkedInputPoseNode() : nullptr;
    if (!Input || Input->InputPose.GetLinkNode())
    {
        if (Problem.IsEmpty())
        {
            Problem = TEXT("This MetaHuman's face mesh has no Post Process Anim Blueprint, so nothing can move it. "
                           "Set it on the mesh; a new MetaHuman comes with ABP_Face_PostProcess.");
            UE_LOG(LogAfterformFace, Warning, TEXT("%s: %s"), *GetNameSafe(GetOwner()), *Problem);
        }
        return;
    }
    FAnimInstanceProxy* Proxy = FAnimPeek::Proxy(Graph);
    FPoseLink To;
    To.SetLinkNode(&State->Curves);
    Input->DynamicLink(Proxy, &To, INDEX_NONE);
#if ENABLE_ANIMGRAPH_TRAVERSAL_DEBUG
    Input->InputPose.InitializationCounter.SynchronizeWith(Proxy->GetInitializationCounter());
    Input->InputPose.CachedBonesCounter.SynchronizeWith(Proxy->GetCachedBonesCounter());
#endif
    State->Curves.From = Input;
    State->Linked = Graph;
    Problem.Reset();
}
bool UAfterformFaceComponent::BindMesh(USkeletalMeshComponent* Target)
{
    Release();
    Problem.Reset();
    const int32 Take = State ? State->Take : 0;
    State = MakeUnique<FState>(FCrc::StrCrc32(*GetPathNameSafe(GetOwner())));
    State->Take = Take + 1;
    bSpeaking = false;
    if (!GetOwner() || !IsValid(Target) || !Target->GetSkeletalMeshAsset())
    {
        Problem = TEXT("No skeletal mesh to bind");
        return false;
    }
    const USkeletalMesh* Asset = Target->GetSkeletalMeshAsset();
    State->bMetaHuman = IsMetaHuman(Asset);
    TMultiMap<FString, FName> Has;
    for (const UMorphTarget* T : Asset->GetMorphTargets())
        if (T)
            Has.Add(Plain(T->GetName()), T->GetFName());
    TArray<FString> Missing;
    for (int32 I = 0; I < af::Shapes; ++I)
    {
        const FName Usual(ANSI_TO_TCHAR(af::shapeName(I)));
        TArray<FName>& Names = State->Names[I];
        const FName* Other = Rename.Find(Usual);
        const FString Key = Plain(Other ? Other->ToString() : Usual.ToString());
        Has.MultiFind(Key, Names);
        if (Names.IsEmpty()) // some rigs split the middle brow and the cheeks
        {
            Has.MultiFind(Key + TEXT("l"), Names);
            Has.MultiFind(Key + TEXT("r"), Names);
        }
        if (Names.IsEmpty() && !State->bMetaHuman && I != int32(af::Shape::TongueOut))
            Missing.Add(Usual.ToString());
        const float* G = Gain.Find(Usual);
        State->Gains[I] = G ? *G : 1.f;
    }
    const FReferenceSkeleton& Bones = Asset->GetRefSkeleton();
    auto Find = [&](FName Given, std::initializer_list<const TCHAR*> Usual)
    {
        int32 Found = Given.IsNone() ? INDEX_NONE : Bones.FindBoneIndex(Given);
        for (const TCHAR* N : Usual)
            if (Found == INDEX_NONE && Given.IsNone())
                Found = Bones.FindBoneIndex(N);
        return Found;
    };
    State->Head =
        Find(HeadBone, {TEXT("head"), TEXT("mixamorig:Head"), TEXT("J_Bip_C_Head"), TEXT("CC_Base_Head")});
    if (!State->bMetaHuman) // there the face graph turns the eyes
    {
        State->Eye[0] = Find(LeftEyeBone, {TEXT("eye_l"), TEXT("LeftEye"), TEXT("FACIAL_L_Eye"),
                                           TEXT("mixamorig:LeftEye"), TEXT("CC_Base_L_Eye")});
        State->Eye[1] = Find(RightEyeBone, {TEXT("eye_r"), TEXT("RightEye"), TEXT("FACIAL_R_Eye"),
                                            TEXT("mixamorig:RightEye"), TEXT("CC_Base_R_Eye")});
    }
    // Some characters look along their actor's arrow and some do not, MetaHumans among them. The eyes know.
    const int32 L = State->bMetaHuman ? Bones.FindBoneIndex(TEXT("FACIAL_L_Eye")) : State->Eye[0],
                R = State->bMetaHuman ? Bones.FindBoneIndex(TEXT("FACIAL_R_Eye")) : State->Eye[1];
    const FVector Up =
        Target->GetComponentTransform().InverseTransformVectorNoScale(GetOwner()->GetActorUpVector());
    if (L != INDEX_NONE && R != INDEX_NONE)
        State->Front = (FAnimationRuntime::GetComponentSpaceTransformRefPose(Bones, R).GetLocation()
                        - FAnimationRuntime::GetComponentSpaceTransformRefPose(Bones, L).GetLocation())
                           .Cross(Up)
                           .GetSafeNormal();
    if (State->Front.IsNearlyZero())
        State->Front = Target->GetComponentTransform()
                           .InverseTransformVectorNoScale(GetOwner()->GetActorForwardVector())
                           .RotateAngleAxis(FrontYaw, Up);
    if (!Missing.IsEmpty())
        Problem = FString::Printf(TEXT("%d of 51 face shapes are missing: %s"), Missing.Num(),
                                  *FString::Join(Missing, TEXT(", ")));
    if (bMoveHead && State->Head == INDEX_NONE)
        Problem += FString(Problem.IsEmpty() ? TEXT("") : TEXT(". "))
                   + TEXT("No head bone found, so the head stays still. Set HeadBone.");
    if (Missing.Num() >= 51)
    {
        Problem = TEXT("This mesh has none of the usual face shapes (jawOpen, eyeBlinkLeft ...). Give it some, or "
                       "use Rename.");
        UE_LOG(LogAfterformFace, Warning, TEXT("%s: %s"), *GetNameSafe(GetOwner()), *Problem);
        return false;
    }
    if (!Problem.IsEmpty())
        UE_LOG(LogAfterformFace, Log, TEXT("%s: %s"), *GetNameSafe(GetOwner()), *Problem);
    Mesh = Target;
    BoundAsset = Target->GetSkeletalMeshAsset();
    Mesh->AddTickPrerequisiteComponent(this);
    // A part that follows another mesh has no pose of its own, so the one it follows is turned instead.
    TArray<USkeletalMeshComponent*> Posing;
    auto Pose = [&](USkeletalMeshComponent* M)
    {
        if (USkeletalMeshComponent* Leader =
                M ? Cast<USkeletalMeshComponent>(M->LeaderPoseComponent.Get()) : nullptr)
            M = Leader;
        if (M && M->GetSkeletalMeshAsset())
            Posing.AddUnique(M);
    };
    Pose(Mesh);
    if (GetOwner())
    {
        TInlineComponentArray<USkeletalMeshComponent*> All(GetOwner());
        for (USkeletalMeshComponent* M : All)
            Pose(M);
    }
    const FName HeadName = State->Head == INDEX_NONE ? NAME_None : Bones.GetBoneName(State->Head);
    for (USkeletalMeshComponent* M : Posing)
    {
        const FReferenceSkeleton& Own = M->GetSkeletalMeshAsset()->GetRefSkeleton();
        FState::FTurned T;
        T.Mesh = M;
        T.Asset = M->GetSkeletalMeshAsset();
        T.Head = HeadName.IsNone() ? INDEX_NONE : Own.FindBoneIndex(HeadName);
        T.Neck = T.Head == INDEX_NONE ? INDEX_NONE : Own.GetParentIndex(T.Head);
        if (T.Head != INDEX_NONE)
            T.Rest = FAnimationRuntime::GetComponentSpaceTransformRefPose(Own, T.Head).GetRotation();
        if (T.Head == INDEX_NONE && M != Mesh)
            continue;
        T.Handle = M->RegisterOnBoneTransformsFinalizedDelegate(
            FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateUObject(
                this, &UAfterformFaceComponent::OnPose, TWeakObjectPtr<USkeletalMeshComponent>(M)));
        State->Turned.Add(T);
    }
    return true;
}

void UAfterformFaceComponent::Speak(USoundWave* Sound, const FString& Words)
{
    StopSpeaking();
    if (!State || !Sound)
        return;
    if (Cast<USoundWaveProcedural>(Sound))
    {
        UE_LOG(LogAfterformFace, Warning,
               TEXT("A sound made while playing cannot be listened to in advance. Use SpeakSamples or Hear."));
        return;
    }
    Begin({}, 0, Words, Sound);
}
void UAfterformFaceComponent::SpeakSamples(const TArray<float>& Samples, int32 SampleRate, const FString& Words)
{
    StopSpeaking();
    if (State && Samples.Num() > 0 && SampleRate > 0)
        Begin(TArray<float>(Samples), SampleRate, Words, nullptr);
}
void UAfterformFaceComponent::Begin(TArray<float>&& Mono, int32 SampleRate, const FString& Words, USoundWave* Sound)
{
    const int32 Take = State->Take;
    TSharedPtr<const FSoundWaveData> Data;
    if (Sound)
        if (const FSoundWaveProxyPtr Proxy = Sound->CreateSoundWaveProxy())
            Data = Proxy->GetSoundWaveDataRef();
    TWeakObjectPtr<UAfterformFaceComponent> Self(this);
    TStrongObjectPtr<USoundWave> Keep(Sound);
    bSpeaking = true;
    // Seven seconds of speech take around a tenth of a second, so do it beside the game.
    Async(
        EAsyncExecution::ThreadPool,
        [Self, Take, Keep = MoveTemp(Keep), Data, Mono = MoveTemp(Mono), SampleRate, Words,
         Tongue = Language]() mutable
        {
            int32 Rate = SampleRate;
            if (Data)
                Mono = Decode(Data.ToSharedRef(), Rate);
            TSharedPtr<FHeardLine> Line = MakeShared<FHeardLine>();
            if (Mono.Num() > 0 && Rate > 0)
            {
                std::vector<float> X = af::resample(Mono.GetData(), Mono.Num(), Rate);
                X.resize(X.size() + af::Listener::Rate / 10);
                af::Listener Listening(Ear());
                Listening.feed(X.data(), int(X.size()));
                Line->Seconds = float(Mono.Num()) / Rate;
                Line->bWords = !Words.IsEmpty()
                               && Line->Line.align(TCHAR_TO_UTF8(*Words), Listening.heard, TCHAR_TO_UTF8(*Tongue));
                Line->bUnread = !Words.IsEmpty() && !Line->bWords;
                Line->Heard = MoveTemp(Listening.heard);
            }
            AsyncTask(
                ENamedThreads::GameThread,
                [Self, Take, Keep = MoveTemp(Keep), Line, Mono = MoveTemp(Mono), Rate]() mutable
                {
                    UAfterformFaceComponent* Me = Self.Get();
                    if (!Me || !Me->State || Me->State->Take != Take || !Me->GetWorld())
                        return;
                    if (Line->Heard.empty())
                    {
                        UE_LOG(LogAfterformFace, Warning,
                               TEXT("%s: could not read the sound. Is audio switched off?"),
                               *GetNameSafe(Me->GetOwner()));
                        Me->bSpeaking = false;
                        return;
                    }
                    if (Line->bUnread)
                        UE_LOG(LogAfterformFace, Warning,
                               TEXT("%s: could not follow the words in language '%s', so the lips follow the sound "
                                    "alone."),
                               *GetNameSafe(Me->GetOwner()), *Me->Language);
                    USoundWave* Playing = Keep.Get();
                    if (!Playing)
                    {
                        USoundWaveProcedural* Made = NewObject<USoundWaveProcedural>(Me);
                        Made->SetSampleRate(Rate);
                        Made->NumChannels = 1;
                        Made->Duration = Line->Seconds;
                        Made->SoundGroup = SOUNDGROUP_Voice;
                        TArray<int16> Pcm;
                        Pcm.SetNumUninitialized(Mono.Num());
                        for (int32 I = 0; I < Mono.Num(); ++I)
                            Pcm[I] = int16(FMath::Clamp(Mono[I], -1.f, 1.f) * 32767.f);
                        Made->QueueAudio(reinterpret_cast<const uint8*>(Pcm.GetData()), Pcm.Num() * sizeof(int16));
                        Playing = Made;
                    }
                    if (!Me->Voice)
                    {
                        Me->Voice = NewObject<UAudioComponent>(Me->GetOwner());
                        Me->Voice->bAutoActivate = false;
                        const bool bHead = Me->Mesh && Me->State->Head != INDEX_NONE;
                        Me->Voice->SetupAttachment(Me->Mesh ? Me->Mesh.Get() : Me->GetOwner()->GetRootComponent(),
                                                   bHead ? Me->Mesh->GetBoneName(Me->State->Head) : NAME_None);
                        Me->Voice->RegisterComponent();
                    }
                    Me->Voice->SetSound(Playing);
                    Me->Voice->Play();
                    Me->State->Line = Line;
                    Me->State->Time = 0.f;
                });
        });
}
void UAfterformFaceComponent::Hear(const TArray<float>& Samples, int32 SampleRate)
{
    if (!State || Samples.IsEmpty() || SampleRate <= 0)
        return;
    if (!State->Live)
        State->Live = MakeUnique<af::Listener>(Ear());
    const std::vector<float> X = af::resample(Samples.GetData(), Samples.Num(), SampleRate);
    State->Live->feed(X.data(), int(X.size()));
    if (State->Live->heard.size() > 512) // only the latest counts
        State->Live->heard.erase(State->Live->heard.begin(), State->Live->heard.end() - 64);
    State->LiveQuiet = 0.f;
}
void UAfterformFaceComponent::StopSpeaking()
{
    if (State)
    {
        ++State->Take;
        State->Line.Reset();
    }
    if (IsValid(Voice))
        Voice->Stop();
    bSpeaking = false;
}
bool UAfterformFaceComponent::IsLineRunning() const
{
    return State && State->Line.IsValid();
}
void UAfterformFaceComponent::Glance(FVector WorldLocation, float Seconds)
{
    if (!State || !Mesh)
        return;
    const FVector2f A = AimAt(WorldLocation);
    State->Performer.glance({A.X, A.Y}, FMath::Max(Seconds, 0.f));
}
void UAfterformFaceComponent::Flinch(float Strength)
{
    if (State)
        State->Performer.flinch(Strength);
}
float UAfterformFaceComponent::GetShape(FName Shape) const
{
    for (int32 I = 0; State && I < af::Shapes; ++I)
        if (Shape == FName(ANSI_TO_TCHAR(af::shapeName(I))))
            return State->Performer.out.shape[I] * State->Fade * FMath::Clamp(Weight, 0.f, 1.f);
    return 0.f;
}
FVector UAfterformFaceComponent::EyePoint() const
{
    if (State->Head != INDEX_NONE)
        return Mesh->GetBoneTransform(State->Head).GetLocation();
    return Mesh->Bounds.Origin;
}
// Degrees left and up of where the body faces.
FVector2f UAfterformFaceComponent::AimAt(const FVector& World) const
{
    const FVector D = World - EyePoint();
    const FVector Front = Mesh->GetComponentTransform().TransformVectorNoScale(State->Front),
                  Up = GetOwner()->GetActorUpVector(), Right = Up.Cross(Front);
    const double F = D.Dot(Front), R = D.Dot(Right), U = D.Dot(Up);
    return FVector2f(float(FMath::RadiansToDegrees(FMath::Atan2(-R, F))),
                     float(FMath::RadiansToDegrees(FMath::Atan2(U, FMath::Sqrt(F * F + R * R)))));
}

void UAfterformFaceComponent::TickComponent(float Delta, ELevelTick TickType, FActorComponentTickFunction* TickFn)
{
    Super::TickComponent(Delta, TickType, TickFn);
    if (TickType == LEVELTICK_ViewportsOnly || IsNetMode(NM_DedicatedServer) || !(Delta > 0.f))
        return;
    if (!State || !IsValid(Mesh))
    {
        // Characters are often put together after they appear, so keep looking for a while.
        Wait += Delta;
        if (Looked < 60 && Wait > Looked * .5f && !FindFace() && ++Looked == 6)
            UE_LOG(LogAfterformFace, Warning, TEXT("%s: %s"), *GetNameSafe(GetOwner()), *Problem);
        return;
    }
    if (BoundAsset.Get() != Mesh->GetSkeletalMeshAsset() && !BindMesh(Mesh))
        return;
    FState& S = *State;
    const APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
    const FVector Here = EyePoint();
    const double Away = Camera ? FVector::Dist(Camera->GetCameraLocation(), Here) : 0.;

    // The line's clock keeps running however far away the listener is.
    af::Heard Now;
    const af::Line* Words = nullptr;
    constexpr float PerSecond = float(af::Listener::Rate) / af::Listener::Hop;
    if (S.Line)
    {
        S.Time += Delta;
        if (S.Time > S.Line->Seconds + .15f)
        {
            S.Line.Reset();
            bSpeaking = false;
        }
        else
        {
            // Mouths move a little before the sound.
            const int32 At = FMath::Clamp(int32((S.Time + .03f + af::Listener::Delay) * PerSecond), 0,
                                          int32(S.Line->Heard.size()) - 1);
            Now = S.Line->Heard[size_t(At)];
            Words = S.Line->bWords ? &S.Line->Line : nullptr;
        }
    }
    else if (S.Live && (S.LiveQuiet += Delta) < .25f && !S.Live->heard.empty())
        Now = S.Live->heard.back();

    const bool bOn = Weight > 0.f && Away < FarDistance && Mesh->IsVisible();
    S.Fade = FMath::FInterpConstantTo(S.Fade, bOn ? 1.f : 0.f, Delta, 4.f);
    if (S.Fade <= 0.f)
    {
        if (S.bShown)
            for (const TArray<FName>& Names : S.Names)
                for (FName N : Names)
                    Mesh->SetMorphTarget(N, 0.f);
        S.Curves.Weight = 0.f;
        S.bShown = false;
        return;
    }
    S.bShown = true;

    af::Performer& P = S.Performer;
    P.mood = {Mood.Joy, Mood.Anger, Mood.Sadness, Mood.Fear, Mood.Surprise, Mood.Disgust};
    P.energy = Energy;
    P.unevenness = Unevenness;
    P.attention = Attention;
    FVector With = FVector::ZeroVector;
    bool bWith = false;
    if (IsValid(Listener))
    {
        FRotator Unused;
        Listener->GetActorEyesViewPoint(With, Unused);
        bWith = true;
    }
    else if (Camera)
    {
        With = Camera->GetCameraLocation();
        bWith = true;
    }
    FVector2f A(0.f, 0.f);
    if (bWith && FVector::Dist(With, Here) < NoticeDistance)
    {
        A = AimAt(With);
        if (FMath::Abs(A.X) > 75.f) // behind the shoulder: nobody turns that far for a chat
            A = FVector2f(0.f, 0.f);
    }
    P.listener = {A.X, A.Y};
    P.advance(Now, Delta, Words, S.Time + .02f);

    const float W = S.Fade * FMath::Clamp(Weight, 0.f, 1.f);
    const bool bNear = Away < NearDistance;
    af::Expression Shown = P.out;
    if (S.bMetaHuman)
        Link();
    for (int32 I = 0; I < af::Shapes; ++I)
    {
        using enum af::Shape;
        const af::Shape Which = af::Shape(I);
        const bool bCore = Which == JawOpen || Which == MouthPucker || Which == MouthFunnel || Which == MouthClose
                           || Which == EyeBlinkL || Which == EyeBlinkR || Which == MouthStretchL
                           || Which == MouthStretchR || Which == MouthSmileL || Which == MouthSmileR
                           || Which == BrowInnerUp;
        const bool bLook =
            Which >= EyeLookDownL && Which <= EyeLookUpR; // the only thing that turns a MetaHuman's eyes
        Shown.shape[I] =
            bNear || bCore || (S.bMetaHuman && bLook) ? FMath::Clamp(P.out.shape[I] * S.Gains[I], 0.f, 1.f) : 0.f;
        const float V = Shown.shape[I] * W;
        for (FName N : S.Names[I])
            Mesh->SetMorphTarget(N, V);
    }
    if (S.bMetaHuman)
    {
        const std::vector<af::Control>& Controls = af::metaHuman();
        if (S.Curves.Values.IsEmpty())
            for (const af::Control& C : Controls)
                S.Curves.Values.Emplace(FName(*(TEXT("CTRL_expressions_") + FString(ANSI_TO_TCHAR(C.name)))), 0.f);
        for (int32 I = 0; I < S.Curves.Values.Num(); ++I)
            S.Curves.Values[I].Value = Controls[size_t(I)].of(Shown);
        S.Curves.Weight = W;
    }
}
void UAfterformFaceComponent::OnPose(TWeakObjectPtr<USkeletalMeshComponent> Weak)
{
    // After the animation, before anything reads the pose. The skeleton is written anew every frame.
    USkeletalMeshComponent* Posed = Weak.Get();
    if (!State || !Posed || !IsValid(Mesh) || State->Fade <= 0.f)
        return;
    FState& S = *State;
    FState::FTurned* Me = S.Turned.FindByPredicate([&](const FState::FTurned& T) { return T.Mesh == Weak; });
    if (!Me || Me->Asset.Get() != Posed->GetSkeletalMeshAsset())
        return;
    const float W = S.Fade * FMath::Clamp(Weight, 0.f, 1.f);
    auto& Pose = const_cast<TArray<FTransform>&>(Posed->GetComponentSpaceTransforms());
    const FReferenceSkeleton& Bones = Posed->GetSkeletalMeshAsset()->GetRefSkeleton();
    const FTransform T = Posed->GetComponentTransform();
    const FVector Front = T.InverseTransformVectorNoScale(
                      Mesh->GetComponentTransform().TransformVectorNoScale(S.Front)),
                  Up = T.InverseTransformVectorNoScale(GetOwner()->GetActorUpVector()), Right = Up.Cross(Front);
    auto Turn = [&](float Yaw, float Pitch, float Roll)
    {
        return FQuat(Up, FMath::DegreesToRadians(-Yaw)) * FQuat(Right, FMath::DegreesToRadians(-Pitch))
               * FQuat(Front, FMath::DegreesToRadians(-Roll));
    };
    // Turn a bone and everything that hangs from it.
    auto Rotate = [&](int32 Bone, const FQuat& Q)
    {
        if (!Pose.IsValidIndex(Bone))
            return;
        const FVector Pivot = Pose[Bone].GetTranslation();
        TBitArray<> Moved(false, Pose.Num());
        for (int32 I = Bone; I < Pose.Num(); ++I)
        {
            const int32 Parent = Bones.GetParentIndex(I);
            if (I != Bone && (Parent == INDEX_NONE || !Moved[Parent]))
                continue;
            Moved[I] = true;
            Pose[I].SetTranslation(Pivot + Q.RotateVector(Pose[I].GetTranslation() - Pivot));
            Pose[I].SetRotation((Q * Pose[I].GetRotation()).GetNormalized());
        }
    };
    const af::Expression& E = S.Performer.out;
    if (bMoveHead && Pose.IsValidIndex(Me->Head))
    {
        auto Facing = [&] { return T.GetRotation() * Pose[Me->Head].GetRotation(); };
        Me->Before = Me->After = Facing();
        // A head that copies its pose from the body has our turn in it already.
        FQuat Own = Me->Before;
        bool bCopied = false;
        for (const FState::FTurned& Other : S.Turned)
            if (&Other != Me && Other.Mesh.IsValid() && Other.Before.AngularDistance(Other.After) > 1.e-3
                && Me->Before.AngularDistance(Other.After) < Me->Before.AngularDistance(Other.Before)
                && Me->Before.AngularDistance(Other.After) < .02)
            {
                bCopied = true;
                Own = Other.Before;
            }
        if (Posed == Mesh)
        {
            // How far the animation itself has turned the head away from straight ahead.
            const FVector Now = (T.GetRotation().Inverse() * Own * Me->Rest.Inverse()).RotateVector(Front);
            S.Performer.carried = {float(FMath::RadiansToDegrees(FMath::Atan2(-(Now | Right), Now | Front))),
                                   float(FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(Now | Up, -1., 1.))))};
        }
        if (!bCopied)
        {
            Rotate(Me->Neck, Turn(E.headYaw * .35f * W, E.headPitch * .35f * W, E.headRoll * .35f * W));
            Rotate(Me->Head, Turn(E.headYaw * .65f * W, E.headPitch * .65f * W, E.headRoll * .65f * W));
            Me->After = Facing();
        }
    }
    if (Posed == Mesh)
        for (int32 Bone : S.Eye)
            Rotate(Bone, Turn(E.eyeYaw * W, E.eyePitch * W, 0.f));
}
