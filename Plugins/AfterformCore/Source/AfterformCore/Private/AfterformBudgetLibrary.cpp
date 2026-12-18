#include "AfterformBudgetLibrary.h"
#include "AFConvert.h"
EAfterformQuality UAfterformBudgetLibrary::ChooseQuality(float DistanceCm, EAfterformQuality Maximum)
{
    return EAfterformQuality(af::distanceTier(af::tier(Maximum), DistanceCm));
}
int32 UAfterformBudgetLibrary::AssignBudget(const TArray<FAfterformSubject>& Subjects, int32 WorkUnits,
                                            TArray<EAfterformQuality>& Assigned)
{
    std::vector<af::Request> Items;
    Items.reserve(Subjects.Num());
    for (const auto& S : Subjects)
        Items.push_back({S.DistanceCm, S.Priority, af::tier(S.Ceiling), unsigned(FMath::Clamp(S.Features, 0, 31))});
    unsigned Used = af::distribute(Items.data(), Items.size(), unsigned(FMath::Max(0, WorkUnits)));
    Assigned.Reset(Subjects.Num());
    for (auto& R : Items)
        Assigned.Add(EAfterformQuality(R.assigned));
    return int32(Used);
}
int32 UAfterformBudgetLibrary::WorkCost(EAfterformQuality Level, int32 Features)
{
    return int32(af::estimate(af::tier(Level), unsigned(FMath::Clamp(Features, 0, 31))));
}

UAfterformBudgetComponent::UAfterformBudgetComponent()
{
    PrimaryComponentTick.bCanEverTick = false;
}
void UAfterformBudgetComponent::ResetBudget()
{
    Governor = {};
    Requests.clear();
}
int32 UAfterformBudgetComponent::PlanFrame(const TArray<FAfterformSubject>& Subjects, float TargetMs,
                                           float PreviousCpuMs, TArray<EAfterformQuality>& Assigned)
{
    Requests.clear();
    Requests.reserve(Subjects.Num());
    for (const auto& S : Subjects)
        Requests.push_back(
            {S.DistanceCm, S.Priority, af::tier(S.Ceiling), unsigned(FMath::Clamp(S.Features, 0, 31))});
    unsigned Used = Governor.plan(Requests.data(), Requests.size(), TargetMs, PreviousCpuMs);
    Assigned.Reset(Subjects.Num());
    for (const auto& R : Requests)
        Assigned.Add(EAfterformQuality(R.assigned));
    return int32(Used);
}
