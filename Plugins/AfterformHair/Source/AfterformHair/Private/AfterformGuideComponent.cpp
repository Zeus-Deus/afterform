#include "AfterformGuideComponent.h"
#include "AFConvert.h"
bool UAfterformGuideComponent::SetGuides(const TArray<FVector>& WorldCurves, int32 PointsPerGuide)
{
    if (WorldCurves.Num() > 65536)
        return false;
    std::vector<af::Point> Points;
    Points.reserve(WorldCurves.Num());
    for (auto& V : WorldCurves)
        Points.push_back(af::point(V));
    if (!Bundle.bind(Points, unsigned(PointsPerGuide)))
        return false;
    Remainder = 0;
    return true;
}
bool UAfterformGuideComponent::AdvanceGuides(const TArray<FVector>& RestCurves, float Seconds)
{
    if (RestCurves.IsEmpty() || RestCurves.Num() != int32(Bundle.guide.size()) || !FMath::IsFinite(Seconds)
        || Seconds < 0 || Quality == EAfterformQuality::Dormant || !FMath::IsFinite(Wetness)
        || !FMath::IsFinite(Immersion) || !FMath::IsFinite(Stiffness) || WindAcceleration.ContainsNaN())
        return false;
    for (auto& V : RestCurves)
        if (V.ContainsNaN())
            return false;
    for (unsigned I = 0; I < Bundle.p.size(); I += Bundle.stride)
    {
        const af::Point Next = af::point(RestCurves[I]);
        if ((Next - Bundle.p[I]).sq() > 45.f * 45.f)
            Bundle.teleport[I] = 1;
    }
    for (int32 I = 0; I < RestCurves.Num(); ++I)
        Bundle.guide[I] = af::point(RestCurves[I]);
    // Roots follow the current animated pose even between fixed solver steps.
    // Without this presentation-side update a 240 Hz display can show the
    // attachment one stride behind a moving head.
    for (unsigned I = 0; I < Bundle.p.size(); ++I)
        if (I % Bundle.stride == 0)
        {
            Bundle.p[I] = Bundle.guide[I];
            Bundle.before[I] = Bundle.p[I];
            Bundle.velocity[I] = {};
        }
    af::GuideStep Step;
    Step.quality = af::profile(af::tier(Quality));
    Step.dt = Step.quality.stride / 120.f;
    Step.wet = Wetness;
    Step.immersed = Immersion;
    Step.wind = af::point(WindAcceleration);
    Step.stiffness = FMath::Clamp(Stiffness, 0.f, 340.f);
    Step.contacts = af::fromWorld(Contacts);
    Step.group = GuidesPerClump;
    Remainder += FMath::Min(Seconds, .083334f);
    while (Remainder + 1.e-7 >= Step.dt)
    {
        Bundle.advance(Step);
        Remainder -= Step.dt;
    }
    return true;
}
FVector UAfterformGuideComponent::SampleGuide(int32 Guide, float Fraction) const
{
    return af::vector(Bundle.curve(unsigned(Guide), Fraction));
}
void UAfterformGuideComponent::ResetGuides()
{
    Bundle.snap();
    Remainder = 0;
}
