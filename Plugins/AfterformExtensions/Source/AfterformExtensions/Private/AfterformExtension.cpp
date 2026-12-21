#include "AfterformExtension.h"

#include "UObject/Class.h"

namespace
{
constexpr int32 MaxTokenLength = 64;

bool IsToken(const FString& Value)
{
    if (Value.IsEmpty() || Value.Len() > MaxTokenLength)
        return false;
    for (const TCHAR Character : Value)
    {
        const bool AlphaNumeric = (Character >= TEXT('A') && Character <= TEXT('Z'))
                                  || (Character >= TEXT('a') && Character <= TEXT('z'))
                                  || (Character >= TEXT('0') && Character <= TEXT('9'));
        if (!AlphaNumeric && Character != TEXT('_') && Character != TEXT('.') && Character != TEXT(':')
            && Character != TEXT('-'))
            return false;
    }
    return true;
}

bool SetUniqueTokens(const TArray<FString>& Values, const TCHAR* Label, FString* Error)
{
    TSet<FString> Seen;
    for (const FString& Value : Values)
    {
        if (!IsToken(Value))
        {
            if (Error)
                *Error = FString::Printf(TEXT("invalid %s token"), Label);
            return false;
        }
        if (Seen.Contains(Value))
        {
            if (Error)
                *Error = FString::Printf(TEXT("duplicate %s token"), Label);
            return false;
        }
        Seen.Add(Value);
    }
    return true;
}

} // namespace

bool FAfterformExtensionDescriptor::IsValid(FString* Error) const
{
    if (!IsToken(Id))
    {
        if (Error)
            *Error = TEXT("invalid extension id");
        return false;
    }
    if (Version < 1)
    {
        if (Error)
            *Error = TEXT("extension version must be positive");
        return false;
    }
    if (Capabilities.IsEmpty() || Capabilities.Num() > 6
        || !SetUniqueTokens(Capabilities, TEXT("capability"), Error))
        return false;
    for (const FString& Capability : Capabilities)
    {
        if (!Capability.Equals(TEXT("contact"), ESearchCase::CaseSensitive)
            && !Capability.Equals(TEXT("tissue"), ESearchCase::CaseSensitive)
            && !Capability.Equals(TEXT("guides"), ESearchCase::CaseSensitive)
            && !Capability.Equals(TEXT("fasteners"), ESearchCase::CaseSensitive)
            && !Capability.Equals(TEXT("materials"), ESearchCase::CaseSensitive)
            && !Capability.Equals(TEXT("water"), ESearchCase::CaseSensitive))
        {
            if (Error)
                *Error = TEXT("unknown extension capability");
            return false;
        }
    }
    if (Providers.IsEmpty() || Providers.Num() > 64 || !SetUniqueTokens(Providers, TEXT("provider"), Error))
        return false;
    return true;
}

bool UAfterformExtensionSubsystem::RegisterProvider(UObject* Provider)
{
    if (bDispatching)
        return false;
    TGuardValue<bool> Guard(bDispatching, true);
    RemoveInvalidProviders();
    if (!IsValid(Provider)
        || !Provider->GetClass()->ImplementsInterface(UAfterformExtensionProvider::StaticClass()))
        return false;

    const FAfterformExtensionDescriptor Descriptor =
        IAfterformExtensionProvider::Execute_DescribeAfterformExtension(Provider);
    FString Error;
    if (!IsValid(Provider) || !Descriptor.IsValid(&Error))
        return false;

    for (const FRegisteredProvider& Existing : Providers)
    {
        if (Existing.Object.Get() == Provider || Existing.Descriptor.Id == Descriptor.Id
            || Existing.Descriptor.Providers.ContainsByPredicate([&Descriptor](const FString& Name)
                                                                 { return Descriptor.Providers.Contains(Name); }))
            return false;
    }
    Providers.Add({Provider, Descriptor});
    return true;
}

bool UAfterformExtensionSubsystem::UnregisterProvider(UObject* Provider)
{
    if (bDispatching)
        return false;
    TGuardValue<bool> Guard(bDispatching, true);
    if (!Provider)
        return false;
    const int32 Index = Providers.IndexOfByPredicate([Provider](const FRegisteredProvider& Candidate)
                                                     { return Candidate.Object.Get() == Provider; });
    if (Index == INDEX_NONE)
        return false;
    if (Provider->GetClass()->ImplementsInterface(UAfterformExtensionProvider::StaticClass()))
        IAfterformExtensionProvider::Execute_ResetAfterformExtension(Provider);
    Providers.RemoveAtSwap(Index);
    return true;
}

TArray<FAfterformExtensionDescriptor> UAfterformExtensionSubsystem::GetRegisteredExtensions() const
{
    TArray<FAfterformExtensionDescriptor> Result;
    for (const FRegisteredProvider& Provider : Providers)
        if (Provider.Object.IsValid())
            Result.Add(Provider.Descriptor);
    Result.Sort([](const FAfterformExtensionDescriptor& A, const FAfterformExtensionDescriptor& B)
                { return A.Id < B.Id; });
    return Result;
}

bool UAfterformExtensionSubsystem::HasExtension(FString ExtensionId) const
{
    for (const FAfterformExtensionDescriptor& Descriptor : GetRegisteredExtensions())
        if (Descriptor.Id == ExtensionId)
            return true;
    return false;
}

bool UAfterformExtensionSubsystem::AdvanceExtensions(float Seconds)
{
    if (bDispatching)
        return false;
    TGuardValue<bool> Guard(bDispatching, true);
    if (!FMath::IsFinite(Seconds) || Seconds <= 0.f || Seconds > .125f)
        return false;
    RemoveInvalidProviders();
    for (const FRegisteredProvider& Provider : Providers)
    {
        if (!Provider.Object.IsValid()
            || !IAfterformExtensionProvider::Execute_CanAdvanceAfterformExtension(Provider.Object.Get(), Seconds))
            return false;
    }
    // Commit callbacks must not destroy participants. Refuse an unavailable preflight cohort before
    // committing; skip invalidated targets defensively if a provider violates its lifetime contract.
    if (Providers.ContainsByPredicate([](const FRegisteredProvider& Item) { return !Item.Object.IsValid(); }))
        return false;
    for (const FRegisteredProvider& Provider : Providers)
        if (UObject* Target = Provider.Object.Get())
            IAfterformExtensionProvider::Execute_AdvanceAfterformExtension(Target, Seconds);
    return true;
}

void UAfterformExtensionSubsystem::ResetExtensions()
{
    if (bDispatching)
        return;
    TGuardValue<bool> Guard(bDispatching, true);
    for (const FRegisteredProvider& Provider : Providers)
    {
        if (Provider.Object.IsValid()
            && Provider.Object->GetClass()->ImplementsInterface(UAfterformExtensionProvider::StaticClass()))
            IAfterformExtensionProvider::Execute_ResetAfterformExtension(Provider.Object.Get());
    }
}

void UAfterformExtensionSubsystem::RemoveInvalidProviders()
{
    Providers.RemoveAll([](const FRegisteredProvider& Provider) { return !Provider.Object.IsValid(); });
}

void UAfterformExtensionSubsystem::Deinitialize()
{
    ResetExtensions();
    Providers.Reset();
    Super::Deinitialize();
}
