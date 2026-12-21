#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "AfterformExtension.generated.h"

/** A bounded, data-only declaration owned by a project extension. */
USTRUCT(BlueprintType)
struct AFTERFORMEXTENSIONS_API FAfterformExtensionDescriptor
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Afterform|Extensions")
    FString Id;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Afterform|Extensions")
    int32 Version = 1;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Afterform|Extensions")
    TArray<FString> Capabilities;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Afterform|Extensions")
    TArray<FString> Providers;

    /** Contract version 1: IDs are ASCII tokens; capabilities are contact/tissue/guides/fasteners/materials. */
    bool IsValid(FString* Error = nullptr) const;
};

/**
 * Project-owned runtime provider. Afterform never discovers or ticks providers automatically.
 * The owning game calls the registry once from its explicit fixed-step clock.
 */
UINTERFACE(BlueprintType, Blueprintable)
class AFTERFORMEXTENSIONS_API UAfterformExtensionProvider : public UInterface
{
    GENERATED_BODY()
};

class AFTERFORMEXTENSIONS_API IAfterformExtensionProvider
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category = "Afterform|Extensions")
    FAfterformExtensionDescriptor DescribeAfterformExtension() const;

    /** A pure preflight. If false, no provider may be advanced for this step. */
    UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category = "Afterform|Extensions")
    bool CanAdvanceAfterformExtension(float Seconds) const;

    /** Commit a step that passed CanAdvanceAfterformExtension; this method cannot reject. */
    UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category = "Afterform|Extensions")
    void AdvanceAfterformExtension(float Seconds);

    UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category = "Afterform|Extensions")
    void ResetAfterformExtension();
};

/**
 * Optional world-local registry for project extensions.
 *
 * This subsystem deliberately has no engine tick. A project may use its own fixed-step
 * clock and call AdvanceExtensions exactly once per simulation step, avoiding double-step
 * behavior when an automatic component and a manual clock coexist.
 */
UCLASS()
class AFTERFORMEXTENSIONS_API UAfterformExtensionSubsystem final : public UWorldSubsystem
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintCallable, Category = "Afterform|Extensions")
    bool RegisterProvider(UObject* Provider);

    UFUNCTION(BlueprintCallable, Category = "Afterform|Extensions")
    bool UnregisterProvider(UObject* Provider);

    UFUNCTION(BlueprintPure, Category = "Afterform|Extensions")
    TArray<FAfterformExtensionDescriptor> GetRegisteredExtensions() const;

    UFUNCTION(BlueprintPure, Category = "Afterform|Extensions")
    bool HasExtension(FString ExtensionId) const;

    /** Explicit fixed-step entry point; no implicit ticking occurs in this plugin. */
    UFUNCTION(BlueprintCallable, Category = "Afterform|Extensions")
    bool AdvanceExtensions(float Seconds);

    UFUNCTION(BlueprintCallable, Category = "Afterform|Extensions")
    void ResetExtensions();

    virtual void Deinitialize() override;

private:
    struct FRegisteredProvider
    {
        TWeakObjectPtr<UObject> Object;
        FAfterformExtensionDescriptor Descriptor;
    };

    // Reject nested ticks and structural mutation during provider callbacks, including Blueprint events.
    bool bDispatching = false;
    void RemoveInvalidProviders();
    TArray<FRegisteredProvider> Providers;
};
