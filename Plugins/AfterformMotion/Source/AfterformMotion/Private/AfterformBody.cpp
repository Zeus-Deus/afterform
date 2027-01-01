#include "AfterformBody.h"
#include "ReferenceSkeleton.h"
#include "AfterformWalks.inl"

namespace AfterformBody
{
static const af::StyleNet& Net(bool bDance)
{
    auto Load = [](const uint32* Data, int32 Count, int32 Outputs)
    {
        TArray<float> Values;
        Values.SetNumUninitialized(Count);
        FMemory::Memcpy(Values.GetData(), Data, Count * sizeof(float));
        af::StyleNet N;
        verify(N.load(Values.GetData(), Count, Outputs));
        return N;
    };
    static const af::StyleNet Walks = Load(GAfterformWalks, UE_ARRAY_COUNT(GAfterformWalks), af::StyleNet::Body);
    static const af::StyleNet Dances = Load(GAfterformDances, UE_ARRAY_COUNT(GAfterformDances), af::Dancer::Out);
    return bDance ? Dances : Walks;
}
static af::Point P(const FVector& V)
{
    return {float(V.X), float(V.Y), float(V.Z)};
}
static FVector V(const af::Point& Q)
{
    return FVector(Q.x, Q.y, Q.z);
}
static FQuat Q(const af::Rotor& R)
{
    return FQuat(R.x, R.y, R.z, R.w);
}
static af::Rotor R(const FQuat& T)
{
    return {float(T.X), float(T.Y), float(T.Z), float(T.W)};
}
static af::Manner Mix(const af::Manner& A, const af::Manner& B, float T)
{
    af::Manner M;
    M.pelvis = af::mix(A.pelvis, B.pelvis, T);
    M.hips = af::Gait::blend(A.hips, B.hips, T);
    M.chest = af::Gait::blend(A.chest, B.chest, T);
    M.head = af::Gait::blend(A.head, B.head, T);
    for (int32 I = 0; I < 2; ++I)
    {
        M.upperArm[I] = af::mix(A.upperArm[I].unit({0, 0, -1}), B.upperArm[I].unit({0, 0, -1}), T);
        M.forearm[I] = af::mix(A.forearm[I].unit({0, 0, -1}), B.forearm[I].unit({0, 0, -1}), T);
    }
    M.weight = FMath::Lerp(A.weight, B.weight, T);
    return M;
}
// "mixamorig:LeftUpLeg", "upperarm_l" and "UpperArm.L" all become plain lower case letters.
static FString Plain(const FName& Name)
{
    FString S = Name.ToString().ToLower();
    int32 Colon;
    if (S.FindLastChar(TEXT(':'), Colon))
        S.RightChopInline(Colon + 1);
    for (const TCHAR* Cut : {TEXT("_"), TEXT("."), TEXT("-"), TEXT(" ")})
        S.ReplaceInline(Cut, TEXT(""));
    return S;
}
struct FFinder
{
    const FReferenceSkeleton& Skeleton;
    TMap<FString, int32> Known;
    FString Missing;
    explicit FFinder(const FReferenceSkeleton& In) : Skeleton(In)
    {
        for (int32 I = 0; I < In.GetNum(); ++I)
            Known.FindOrAdd(Plain(In.GetBoneName(I)), I);
    }
    // A name the user typed must exist. Otherwise try the usual ones.
    int32 Find(const FName& Asked, std::initializer_list<const TCHAR*> Usual, const TCHAR* What)
    {
        int32 Index = INDEX_NONE;
        if (!Asked.IsNone())
            Index = Skeleton.FindBoneIndex(Asked);
        else
            for (const TCHAR* Name : Usual)
                if (const int32* Found = Known.Find(Name))
                {
                    Index = *Found;
                    break;
                }
        if (Index == INDEX_NONE && What)
            Missing += (Missing.IsEmpty() ? TEXT("") : TEXT(", ")) + FString(What)
                       + (Asked.IsNone() ? FString() : TEXT(" (") + Asked.ToString() + TEXT(")"));
        return Index;
    }
    int32 Sided(const FName& Asked, int32 Side, std::initializer_list<const TCHAR*> Short,
                std::initializer_list<const TCHAR*> Long, const TCHAR* What)
    {
        if (Asked.IsNone())
        {
            for (const TCHAR* Name : Short)
                if (const int32* Found = Known.Find(FString(Name) + (Side ? TEXT("r") : TEXT("l"))))
                    return *Found;
            for (const TCHAR* Name : Long)
                if (const int32* Found = Known.Find((Side ? TEXT("right") : TEXT("left")) + FString(Name)))
                    return *Found;
        }
        return Find(Asked, {}, What ? *(FString(Side ? TEXT("right ") : TEXT("left ")) + What) : nullptr);
    }
    bool Under(int32 Child, int32 Parent) const
    {
        while (Child != INDEX_NONE && Child != Parent)
            Child = Skeleton.GetParentIndex(Child);
        return Child == Parent;
    }
};
} // namespace AfterformBody
using namespace AfterformBody;

bool FAfterformBody::Bind(const FReferenceSkeleton& Skeleton, const FAfterformBones& Names, double Scale, float Heel,
                          float Toe, FString& Problem, float Hip)
{
    Unbind();
    Problem.Reset();
    const int32 Count = Skeleton.GetNum();
    if (!Count || !(Scale > 1.e-3))
    {
        Problem = TEXT("The mesh has no skeleton or no size");
        return false;
    }
    FFinder F(Skeleton);
    Hips = F.Find(Names.Pelvis, {TEXT("pelvis"), TEXT("hips"), TEXT("hip")}, TEXT("pelvis"));
    const int32 Spine = F.Find(Names.Spine, {TEXT("spine01"), TEXT("spine"), TEXT("spine1")}, TEXT("spine"));
    Head = F.Find(Names.Head, {TEXT("head")}, TEXT("head"));
    int32 Thigh[2], Calf[2], Foot[2], Ball[2];
    for (int32 I = 0; I < 2; ++I)
    {
        const FAfterformSide& S = I ? Names.Right : Names.Left;
        Thigh[I] = F.Sided(S.Thigh, I, {TEXT("thigh"), TEXT("upperleg"), TEXT("leg")}, {TEXT("upleg"), TEXT("upperleg"), TEXT("thigh")}, TEXT("thigh"));
        Calf[I] = F.Sided(S.Calf, I, {TEXT("calf"), TEXT("shin"), TEXT("lowerleg")}, {TEXT("leg"), TEXT("lowerleg"), TEXT("calf")}, TEXT("calf"));
        Foot[I] = F.Sided(S.Foot, I, {TEXT("foot"), TEXT("ankle")}, {TEXT("foot"), TEXT("ankle")}, TEXT("foot"));
        Ball[I] = F.Sided(S.Ball, I, {TEXT("ball"), TEXT("toe"), TEXT("toebase")}, {TEXT("toebase"), TEXT("ball"), TEXT("toes")},
                          S.Ball.IsNone() ? nullptr : TEXT("ball"));
        Shoulder[I] = F.Sided(S.UpperArm, I, {TEXT("upperarm"), TEXT("arm")}, {TEXT("arm"), TEXT("upperarm")}, TEXT("upper arm"));
        Elbow[I] = F.Sided(S.LowerArm, I, {TEXT("lowerarm"), TEXT("forearm")}, {TEXT("forearm"), TEXT("lowerarm")}, TEXT("lower arm"));
        Wrist[I] = F.Sided(S.Hand, I, {TEXT("hand"), TEXT("wrist")}, {TEXT("hand"), TEXT("wrist")}, TEXT("hand"));
    }
    if (!F.Missing.IsEmpty())
    {
        Problem = TEXT("Bones not found: ") + F.Missing + TEXT(". Set their names under Bones");
        return false;
    }
    // The chest is where both arms join the spine, whatever that bone is called.
    Chest = Names.Chest.IsNone() ? INDEX_NONE : Skeleton.FindBoneIndex(Names.Chest);
    if (Names.Chest.IsNone())
        for (Chest = Shoulder[0]; Chest != INDEX_NONE && !(F.Under(Shoulder[1], Chest) && F.Under(Head, Chest));)
            Chest = Skeleton.GetParentIndex(Chest);
    bool bChain = Chest != INDEX_NONE && Chest != Spine && F.Under(Chest, Spine) && F.Under(Spine, Hips) && F.Under(Head, Chest) && Head != Chest;
    for (int32 I = 0; I < 2; ++I)
        bChain = bChain && F.Under(Thigh[I], Hips) && F.Under(Calf[I], Thigh[I]) && F.Under(Foot[I], Calf[I])
                 && F.Under(Shoulder[I], Chest) && F.Under(Elbow[I], Shoulder[I]) && F.Under(Wrist[I], Elbow[I])
                 && (Ball[I] == INDEX_NONE || F.Under(Ball[I], Foot[I]));
    if (!bChain)
    {
        Problem = TEXT("The bones do not form a body: pelvis to spine to chest to head, with arms and legs");
        return false;
    }

    TArray<FBone> Bones;
    Bones.SetNum(Count);
    TArray<FTransform> Rest;
    Rest.SetNum(Count);
    for (int32 I = 0; I < Count; ++I)
    {
        const int32 Up = Skeleton.GetParentIndex(I);
        const FTransform& Local = Skeleton.GetRefBonePose()[I];
        Rest[I] = Up == INDEX_NONE ? Local : Local * Rest[Up];
        Bones[I].Parent = Up;
        Bones[I].Rest = Local;
        Bones[I].Turn = Rest[I].GetRotation().GetNormalized();
        Bones[I].At = Rest[I].GetTranslation();
    }
    // Which way does the mesh look? Mannequins face +Y in their own space, many others +X.
    FVector Right = Bones[Thigh[1]].At - Bones[Thigh[0]].At;
    Right.Z = 0.;
    if (Right.Size() * Scale < 2.)
    {
        Problem = TEXT("The left and right thigh are in the same place");
        return false;
    }
    Front = FMath::Atan2(-Right.X, Right.Y);
    const double Square = FMath::RoundToDouble(Front / UE_DOUBLE_HALF_PI) * UE_DOUBLE_HALF_PI;
    if (FMath::Abs(Front - Square) < .15)
        Front = Square;
    Align = FQuat(FVector::UpVector, -Front);
    Size = Scale;
    auto At = [&](int32 Bone) { return P(Align.RotateVector(Bones[Bone].At) * Scale); };

    af::Biped B;
    B.pelvis = At(Hips);
    B.spine = At(Spine);
    B.chest = At(Chest);
    B.head = At(Head);
    B.toes = Ball[0] != INDEX_NONE && Ball[1] != INDEX_NONE;
    for (int32 I = 0; I < 2; ++I)
    {
        B.hip[I] = At(Thigh[I]);
        B.knee[I] = At(Calf[I]);
        B.ankle[I] = At(Foot[I]);
        B.shoulder[I] = At(Shoulder[I]);
        B.elbow[I] = At(Elbow[I]);
        B.hand[I] = At(Wrist[I]);
        const float Leg = (B.knee[I] - B.hip[I]).norm() + (B.ankle[I] - B.knee[I]).norm();
        // The mesh stands on its own origin, unless the ankle says otherwise.
        const float Low = B.ankle[I].z > .02f * Leg && B.ankle[I].z < .3f * Leg ? 0.f : B.ankle[I].z - .11f * Leg;
        af::Point Way{1, 0, 0};
        float Tip = Toe > 0.f ? Toe : .235f * Leg;
        if (Ball[I] != INDEX_NONE)
        {
            const af::Point D = At(Ball[I]) - B.ankle[I];
            const float Long = FMath::Sqrt(D.x * D.x + D.y * D.y);
            if (D.x < .25f * Long)
            {
                Problem = TEXT("The toes point backwards. Are the left and right bones swapped?");
                return false;
            }
            Way = af::Point{D.x, D.y, 0}.unit(Way);
            Tip = Toe > 0.f ? Toe : Long + .09f * Leg;
            B.ball[I] = At(Ball[I]);
        }
        B.heel[I] = B.ankle[I] - Way * (Heel > 0.f ? Heel : .07f * Leg);
        B.toe[I] = B.ankle[I] + Way * Tip;
        B.heel[I].z = B.toe[I].z = Low;
    }

    // Fingers are optional. They also tell which way the palm faces.
    int32 Digit[2][5][3];
    for (int32 I = 0; I < 2; ++I)
    {
        static const TCHAR* Part[5] = {TEXT("thumb"), TEXT("index"), TEXT("middle"), TEXT("ring"), TEXT("pinky")};
        bFingers[I] = true;
        af::HandRig Rig;
        Rig.wrist = B.hand[I];
        for (int32 D = 0; D < 5; ++D)
        {
            for (int32 K = 0; K < 3; ++K)
            {
                const FString Number = FString::FromInt(K + 1);
                const int32* Found = F.Known.Find(FString(Part[D]) + TEXT("0") + Number + (I ? TEXT("r") : TEXT("l")));
                if (!Found)
                    Found = F.Known.Find((I ? TEXT("righthand") : TEXT("lefthand")) + FString(Part[D]) + Number);
                Digit[I][D][K] = Found && F.Under(*Found, Wrist[I]) ? *Found : INDEX_NONE;
                if (Digit[I][D][K] == INDEX_NONE)
                    bFingers[I] = false;
                else
                    Rig.joint[D][K] = At(Digit[I][D][K]);
            }
            Rig.joint[D][3] = Rig.joint[D][2] + (Rig.joint[D][2] - Rig.joint[D][1]) * .85f;
        }
        if (bFingers[I])
        {
            const float Leg = (B.knee[I] - B.hip[I]).norm() + (B.ankle[I] - B.knee[I]).norm();
            Rig.thickness = .0095f * Leg;
            bFingers[I] = Hands[I].bind(Rig, I ? 1.f : -1.f);
            if (bFingers[I])
                B.palm[I] = Hands[I].palm;
        }
    }
    if (Hip > 0.f)
        B.girth = FMath::Min(Hip, .3f * ((B.knee[0] - B.hip[0]).norm() + (B.ankle[0] - B.knee[0]).norm()));
    if (!Gait.bind(B, {}, 0.f))
    {
        Problem = TEXT("The legs or arms are too short, or the feet have no length");
        return false;
    }

    auto& G = Gait.pose;
    auto Own = [&](int32 Bone, EPart Part, const af::Limb& Limb)
    {
        Bones[Bone].Part = Part;
        Bones[Bone].From = Bones[Bone].To = &Limb;
    };
    // Every bone on the way from one solved joint to the next shares the bend.
    auto Span = [&](int32 From, int32 To, const af::Limb& A, const af::Limb& C)
    {
        TArray<int32> Path;
        for (int32 I = To; I != From; I = Bones[I].Parent)
            Path.Insert(I, 0);
        for (int32 I = 0; I < Path.Num(); ++I)
        {
            Bones[Path[I]].Part = EPart::Trunk;
            Bones[Path[I]].From = &A;
            Bones[Path[I]].To = &C;
            Bones[Path[I]].Between = float(I + 1) / Path.Num();
        }
    };
    Own(Hips, EPart::Pelvis, G.pelvis);
    Own(Spine, EPart::Trunk, G.spine);
    Span(Spine, Chest, G.spine, G.chest);
    Span(Chest, Head, G.chest, G.head);
    for (int32 I = 0; I < 2; ++I)
    {
        Own(Thigh[I], EPart::Leg, G.thigh[I]);
        Own(Calf[I], EPart::Leg, G.shin[I]);
        Own(Foot[I], EPart::Leg, G.foot[I]);
        if (B.toes)
            Own(Ball[I], EPart::Leg, G.toe[I]);
        Own(Shoulder[I], EPart::Arm, G.upperArm[I]);
        Own(Elbow[I], EPart::Arm, G.forearm[I]);
        Own(Wrist[I], EPart::Arm, G.hand[I]);
        if (bFingers[I])
            for (int32 D = 0; D < 5; ++D)
                for (int32 K = 0; K < 3; ++K)
                    Own(Digit[I][D][K], EPart::Finger, Hands[I].pose[D][K]);
    }
    for (int32 I = 0; I < Count; ++I)
        Bones[I].bBody = I == Hips || (Bones[I].Parent != INDEX_NONE && Bones[Bones[I].Parent].bBody);
    for (int32 I = 0; I < 2; ++I)
    {
        Feet[I] = Foot[I];
        const af::Point Tip = B.toes ? af::Point{B.ball[I].x, B.ball[I].y, B.toe[I].z} : B.toe[I];
        for (int32 K = 0; K < 2; ++K)
            Sole[I][K] = Rest[Foot[I]].InverseTransformPosition(Align.UnrotateVector(V(K ? Tip : B.heel[I])) / Scale);
    }
    Order = MoveTemp(Bones);
    Persona.net = &Net(false);
    Dancer.net = &Net(true);
    Persona.seed = Dancer.seed = Seed * 2654435761u + 1u;
    Worn = Danced = Animated = {};
    bHasClip = false;
    Busy = 0.f;
    Place(FVector::ZeroVector, 0., [](const FVector& At) { return At.Z; });
    return true;
}
void FAfterformBody::Place(const FVector& Floor, double Yaw, TFunctionRef<double(const FVector&)> Ground)
{
    if (!IsBound())
        return;
    Origin = Last = Floor;
    LastYaw = Yaw;
    Gait.bind(Gait.rig, {}, float(Yaw));
    // Nobody breathes in step with the person next to them.
    Gait.clock = float(Seed % 977u) * .37f;
    for (int32 I = 0; I < 2; ++I)
    {
        af::Point& Flat = Gait.foot[I].flat;
        Flat.z = float(Ground(FVector(Floor.X + Flat.x, Floor.Y + Flat.y, Floor.Z)) - Floor.Z) + Gait.rig.ankle[I].z;
    }
    for (int32 I = 0; I < 2; ++I)
        if (bFingers[I])
            Hands[I].advance(Gait.pose.hand[I], 0.f, 1.f / 60);
}
void FAfterformBody::Wear(EAfterformWalk Next, float Seconds)
{
    const float Rate = 1.f / FMath::Max(Seconds, .01f);
    bStyled = Next != EAfterformWalk::Natural;
    StrengthRate = BlendRate = Rate;
    if (!bStyled)
        return;
    const int32 Index = FMath::Clamp(int32(Next) - 1, 0, Net(false).styles - 1);
    if (Strength < .01f)
        Persona.wear(Index);
    else if (Index != Persona.to)
    {
        // A change of mind halfway starts from whichever style is the stronger one now.
        Persona.from = Persona.blend < .5f ? Persona.from : Persona.to;
        Persona.to = Index;
        Persona.blend = 0.f;
    }
}
void FAfterformBody::Play(EAfterformDance Dance, float BeatsPerMinute, bool bMirror)
{
    if (!bDancing)
        Dancer.play(FMath::Clamp(int32(Dance), 0, Net(true).styles - 1));
    else if (int32(Dance) != Dancer.to)
    {
        Dancer.from = Dancer.blend < .5f ? Dancer.from : Dancer.to;
        Dancer.to = FMath::Clamp(int32(Dance), 0, Net(true).styles - 1);
        Dancer.blend = 0.f;
    }
    Dancer.tempo = FMath::Clamp(BeatsPerMinute, 0.f, 220.f);
    Dancer.mirror = bMirror;
    bDancing = true;
}
float FAfterformBody::NaturalSpeed(EAfterformWalk Which) const
{
    if (!IsBound())
        return 0.f;
    const af::StyleNet& N = Net(false);
    const float Speed = Which == EAfterformWalk::Natural ? 1.2f : N.habit[FMath::Clamp(int32(Which) - 1, 0, N.styles - 1)].speed;
    return Speed * Gait.legLength();
}
FVector FAfterformBody::Ankle(int32 Side) const
{
    return Origin + V(Gait.pose.foot[Side].at);
}
void FAfterformBody::Advance(double Dt, const FVector& Floor, double Yaw, TFunctionRef<double(const FVector&)> Ground)
{
    if (!IsBound() || !(Dt > 0.) || Floor.ContainsNaN() || !FMath::IsFinite(Yaw))
        return;
    // After a long hitch, or a respawn, stand there. Nobody saw the steps in between.
    if (Dt > .3 || FVector::DistSquared(Floor, Last) > FMath::Square(LegLength() * 1.5))
    {
        Place(Floor, Yaw, Ground);
        return;
    }
    // Single precision is only good near the origin, so the origin follows the character.
    if (FVector::DistSquared(Floor, Origin) > FMath::Square(3000.))
    {
        Gait.shift(P(Origin - Floor));
        Origin = Floor;
    }
    const int32 Steps = FMath::Clamp(FMath::CeilToInt32(Dt * 60. - .05), 1, 18);
    const float H = float(Dt / Steps);
    const double Turn = FMath::FindDeltaAngleRadians(LastYaw, Yaw);
    for (int32 S = 1; S <= Steps; ++S)
    {
        const double A = double(S) / Steps;
        const FVector Here = FMath::Lerp(Last, Floor, A);
        Gait.style = Style;
        Strength = FMath::Clamp(Strength + (bStyled ? H : -H) * StrengthRate, 0.f, 1.f);
        Persona.blend = FMath::Min(1.f, Persona.blend + H * BlendRate);
        Dancer.blend = FMath::Min(1.f, Dancer.blend + H * 2.f);
        af::Manner Now;
        if (bDancing || Danced.weight > .01f || Gait.steps.active)
        {
            Gait.manner = Danced;
            Dancer.drive(Gait, H, bDancing ? 1.f : 0.f);
            Now = Danced = Gait.manner;
        }
        else if (Strength > 0.f)
        {
            Gait.manner = Worn;
            Persona.strength = Strength;
            Persona.drive(Gait, H);
            Now = Worn = Gait.manner;
            Gait.style.stepLength = FMath::Lerp(Style.stepLength, Gait.style.stepLength * Style.stepLength, Strength);
            Gait.style.patience = FMath::Lerp(Style.patience, Gait.style.patience, Strength);
            Gait.style.width = FMath::Lerp(Style.width, Gait.style.width * Style.width / .72f, Strength);
            Gait.style.lift = FMath::Lerp(Style.lift, Gait.style.lift * Style.lift, Strength);
        }
        const bool bMoving = bDancing || Gait.amount > .12f;
        Busy += ((bMoving ? 1.f : 0.f) - Busy) * (1.f - FMath::Exp(-H * (bMoving ? 7.f : 4.5f)));
        // Standing still, the hips follow the animation's weight shift and the legs reach from there.
        Gait.manner = bHasClip ? Mix(Now, Animated, 1.f - Busy) : Now;
        Gait.advance(P(Here - Origin), float(LastYaw + Turn * A), H,
                     [&](float X, float Y) { return float(Ground(FVector(Origin.X + X, Origin.Y + Y, Here.Z)) - Origin.Z); });
        for (int32 I = 0; I < 2; ++I)
            if (bFingers[I])
                Hands[I].advance(Gait.pose.hand[I], 0.f, H);
    }
    Last = Floor;
    LastYaw += Turn;
}
void FAfterformBody::Copy(const TArray<FTransform>& Bones)
{
    // What the animation does with the body, in the solver's terms.
    auto Away = [&](int32 I) { return Align * (Bones[I].GetRotation() * Order[I].Turn.Inverse()) * Align.Inverse(); };
    const FQuat Torso = Away(Chest);
    Animated.pelvis = P(Align.RotateVector(Bones[Hips].GetTranslation() - Order[Hips].At) * (Size / LegLength()));
    Animated.hips = R(Away(Hips));
    Animated.chest = R(Torso);
    Animated.head = R(Away(Head));
    for (int32 I = 0; I < 2; ++I)
    {
        auto Line = [&](int32 From, int32 To)
        { return P(Torso.UnrotateVector(Align.RotateVector(Bones[To].GetTranslation() - Bones[From].GetTranslation())).GetSafeNormal()); };
        Animated.upperArm[I] = Line(Shoulder[I], Elbow[I]);
        Animated.forearm[I] = Line(Elbow[I], Wrist[I]);
    }
    Animated.weight = 1.f;
}
void FAfterformBody::Pose(TArray<FTransform>& Bones, const FTransform& MeshToWorld, const FAfterformBlend& Blend,
                          TConstArrayView<FBoneIndexType> Live)
{
    if (!IsBound() || Bones.Num() != Order.Num())
        return;
    // Bones a lower level of detail leaves out are not refreshed, so they still hold our last answer.
    if (Live.Num() > 0 && Live.Num() < Order.Num())
    {
        TBitArray<> Fresh(false, Order.Num());
        for (const FBoneIndexType I : Live)
            Fresh[I] = true;
        for (int32 I = 0; I < Order.Num(); ++I)
            if (!Fresh[I] && Order[I].Parent != INDEX_NONE)
                Bones[I] = Order[I].Rest * Bones[Order[I].Parent];
    }
    bHasClip = Blend.bAnimated;
    if (bHasClip)
        Copy(Bones);
    const float All = FMath::Clamp(Blend.Weight, 0.f, 1.f);
    if (All <= 0.f)
        return;
    const float Going = Blend.bAnimated ? FMath::SmoothStep(0.f, 1.f, Busy) : 1.f;
    const float Trunk = All * Going * FMath::Clamp(Blend.UpperBody, 0.f, 1.f);
    const float Arms = All * Going * FMath::Clamp(Blend.Arms, 0.f, 1.f);
    const FQuat Into = MeshToWorld.GetRotation().Inverse();
    auto Lowest = [&]
    {
        double Z = UE_BIG_NUMBER;
        for (int32 I = 0; I < 2; ++I)
            for (int32 K = 0; K < 2; ++K)
                Z = FMath::Min(Z, Bones[Feet[I]].TransformPosition(Sole[I][K]).Z);
        return Z;
    };
    const double Under = All < 1.f ? Lowest() : 0.;
    Clip = Bones;
    Walk.SetNumUninitialized(Bones.Num());
    for (int32 I = 0; I < Order.Num(); ++I)
    {
        const FBone& B = Order[I];
        if (B.Parent == INDEX_NONE)
        {
            Walk[I] = Clip[I].GetRotation();
            continue;
        }
        const FTransform Local = Clip[I].GetRelativeTransform(Clip[B.Parent]);
        const FTransform& Up = Bones[B.Parent];
        Walk[I] = (Walk[B.Parent] * Local.GetRotation()).GetNormalized();
        Bones[I] = Local * Up;
        if (B.Part == EPart::Other)
            continue;
        const FQuat Lean = B.Between > 0.f && B.Between < 1.f ? Q(af::Gait::blend(B.From->turn, B.To->turn, B.Between)) : Q(B.To->turn);
        Walk[I] = (Into * Lean * Align * B.Turn).GetNormalized();
        if (B.Part == EPart::Pelvis || B.Part == EPart::Leg)
        {
            Bones[I].SetRotation(FQuat::Slerp(Bones[I].GetRotation(), Walk[I], All).GetNormalized());
            Bones[I].SetTranslation(FMath::Lerp(Bones[I].GetTranslation(),
                                                B.Part == EPart::Pelvis ? MeshToWorld.InverseTransformPosition(Origin + V(B.To->at))
                                                                        : Up.TransformPosition(B.Rest.GetTranslation()),
                                                double(All)));
            continue;
        }
        const float Share = B.Part == EPart::Trunk ? Trunk : Arms;
        const FQuat Bend = (Walk[B.Parent].Inverse() * Walk[I]).GetNormalized();
        Bones[I].SetRotation((Up.GetRotation() * FQuat::Slerp(Local.GetRotation(), Bend, Share)).GetNormalized());
        if (B.Part != EPart::Trunk)
            Bones[I].SetTranslation(Up.TransformPosition(FMath::Lerp(Local.GetTranslation(), B.Rest.GetTranslation(), double(Share))));
    }
    if (All < 1.f)
    {
        // Halfway between a walk and a run the legs bend less than in either, so the shoes end up too
        // low. Put the body back at the height between the two.
        double Own = UE_BIG_NUMBER;
        for (int32 I = 0; I < 2; ++I)
        {
            const FTransform Shoe(Into * Q(Gait.pose.foot[I].turn) * Align * Order[Feet[I]].Turn,
                                  MeshToWorld.InverseTransformPosition(Origin + V(Gait.pose.foot[I].at)));
            for (int32 K = 0; K < 2; ++K)
                Own = FMath::Min(Own, Shoe.TransformPosition(Sole[I][K]).Z);
        }
        const FVector Up(0., 0., FMath::Lerp(Under, Own, double(All)) - Lowest());
        for (int32 I = 0; I < Order.Num(); ++I)
            if (Order[I].bBody)
                Bones[I].AddToTranslation(Up);
    }
}
