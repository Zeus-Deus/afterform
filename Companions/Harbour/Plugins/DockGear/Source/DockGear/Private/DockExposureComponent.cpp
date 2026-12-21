#include "DockExposureComponent.h"

UDockExposureComponent::UDockExposureComponent()
{
    PrimaryComponentTick.bCanEverTick = false;
}

bool UDockExposureComponent::StageExposure(int64 StepId, float WetFraction, float AirSpeedCmS)
{
    return State.queue(StepId, WetFraction, AirSpeedCmS);
}

void UDockExposureComponent::DiscardExposure()
{
    State.cancel();
}

FDockGearReading UDockExposureComponent::ReadGear() const
{
    FDockGearReading Out;
    Out.LastStep = State.lastId();
    Out.Cotton = State.cotton();
    Out.Shell = State.shell();
    Out.CottonLoad = State.cottonLoad();
    Out.ShellLoad = State.shellLoad();
    return Out;
}

FAfterformExtensionDescriptor UDockExposureComponent::DescribeAfterformExtension_Implementation() const
{
    FAfterformExtensionDescriptor D;
    D.Id = TEXT("dock_gear");
    D.Version = 1;
    D.Capabilities = {TEXT("materials")};
    D.Providers = {TEXT("dock.weathering")};
    return D;
}

bool UDockExposureComponent::CanAdvanceAfterformExtension_Implementation(float Seconds) const
{
    return State.canAdvance(Seconds);
}

void UDockExposureComponent::AdvanceAfterformExtension_Implementation(float Seconds)
{
    State.commit(Seconds);
}

void UDockExposureComponent::ResetAfterformExtension_Implementation()
{
    State = {};
}
