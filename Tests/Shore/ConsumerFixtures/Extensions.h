#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "AfterformExtension.h"
#include "Extensions.generated.h"

UCLASS()
class UTideExtensionProbe : public UActorComponent, public IAfterformExtensionProvider
{
    GENERATED_BODY()

public:
    virtual FAfterformExtensionDescriptor DescribeAfterformExtension_Implementation() const override;
    virtual bool CanAdvanceAfterformExtension_Implementation(float Seconds) const override;
    virtual void AdvanceAfterformExtension_Implementation(float Seconds) override;
    virtual void ResetAfterformExtension_Implementation() override;

    int32 Steps = 0;
    int32 Resets = 0;
    bool bUseSharedProvider = false;
    bool bUseAlternateProvider = false;
    bool bRejectStep = false;
    TWeakObjectPtr<UAfterformExtensionSubsystem> Nested;
    bool bEnteredTwice = false;
};
