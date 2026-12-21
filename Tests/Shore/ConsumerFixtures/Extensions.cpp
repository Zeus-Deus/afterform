#include "Extensions.h"

#include <limits>

#include "Engine/World.h"
#include "Modules/ModuleManager.h"
#include "UObject/Package.h"

class FTideModule : public FDefaultGameModuleImpl
{
public:
    virtual void StartupModule() override
    {
        if (!IsRunningCommandlet())
            FCoreUObjectDelegates::PostLoadMapWithWorld.AddStatic(&Check);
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
            UE_LOG(LogTemp, Error, TEXT("EXTENSIONS FAIL line %d: %s"), __LINE__, TEXT(#Expr));                    \
            return;                                                                                                \
        }                                                                                                          \
    } while (false)
        auto* Registry = World->GetSubsystem<UAfterformExtensionSubsystem>();
        VERIFY_LAYER(Registry);
        auto* Probe = NewObject<UTideExtensionProbe>();
        VERIFY_LAYER(Probe);
        const auto Descriptor = Probe->DescribeAfterformExtension_Implementation();
        VERIFY_LAYER(Descriptor.IsValid());
        auto Mixed = Descriptor;
        Mixed.Capabilities = {TEXT("water"),     TEXT("contact"), TEXT("tissue"),
                              TEXT("materials"), TEXT("guides"),  TEXT("fasteners")};
        VERIFY_LAYER(Mixed.IsValid());
        Mixed.Capabilities[0] = TEXT("commands");
        VERIFY_LAYER(!Mixed.IsValid());
        VERIFY_LAYER(Registry->RegisterProvider(Probe));
        Probe->bUseAlternateProvider = true;
        VERIFY_LAYER(Registry->HasExtension(TEXT("animal_fur"))
                     && !Registry->HasExtension(TEXT("rejecting_probe")));
        Probe->bUseAlternateProvider = false;
        VERIFY_LAYER(!Registry->RegisterProvider(Probe));
        auto* Other = NewObject<UTideExtensionProbe>();
        Other->bUseSharedProvider = true;
        VERIFY_LAYER(!Registry->RegisterProvider(Other));
        auto* Rejector = NewObject<UTideExtensionProbe>();
        Rejector->bUseAlternateProvider = true;
        VERIFY_LAYER(Registry->RegisterProvider(Rejector));
        VERIFY_LAYER(Registry->HasExtension(TEXT("animal_fur")));
        VERIFY_LAYER(Registry->HasExtension(TEXT("rejecting_probe")));
        const auto Registered = Registry->GetRegisteredExtensions();
        VERIFY_LAYER(Registered.Num() == 2);
        VERIFY_LAYER(!Registry->AdvanceExtensions(0.f));
        VERIFY_LAYER(!Registry->AdvanceExtensions(-1.f));
        VERIFY_LAYER(!Registry->AdvanceExtensions(std::numeric_limits<float>::quiet_NaN()));
        VERIFY_LAYER(!Registry->AdvanceExtensions(std::numeric_limits<float>::infinity()));
        VERIFY_LAYER(!Registry->AdvanceExtensions(.2f));
        Rejector->bRejectStep = true;
        VERIFY_LAYER(!Registry->AdvanceExtensions(1.f / 120.f) && Probe->Steps == 0 && Rejector->Steps == 0);
        Rejector->bRejectStep = false;
        Probe->Nested = Registry;
        VERIFY_LAYER(Registry->AdvanceExtensions(1.f / 120.f) && Probe->Steps == 1 && Rejector->Steps == 1);
        VERIFY_LAYER(!Probe->bEnteredTwice);
        VERIFY_LAYER(Registry->AdvanceExtensions(1.f / 120.f) && Probe->Steps == 2 && Rejector->Steps == 2);
        Registry->ResetExtensions();
        VERIFY_LAYER(Probe->Steps == 0 && Rejector->Steps == 0 && Probe->Resets == 1 && Rejector->Resets == 1);
        VERIFY_LAYER(Registry->UnregisterProvider(Probe));
        VERIFY_LAYER(Registry->UnregisterProvider(Rejector));
        VERIFY_LAYER(!Registry->HasExtension(TEXT("animal_fur")));
        UE_LOG(LogTemp, Display, TEXT("EXTENSIONS PASS %s provider=%s steps=%d"), *World->GetPackage()->GetName(),
               *Descriptor.Providers[0], Probe->Steps);
#undef VERIFY_LAYER
    }
};

FAfterformExtensionDescriptor UTideExtensionProbe::DescribeAfterformExtension_Implementation() const
{
    FAfterformExtensionDescriptor Descriptor;
    Descriptor.Id = bUseSharedProvider      ? TEXT("seat_pressure")
                    : bUseAlternateProvider ? TEXT("rejecting_probe")
                                            : TEXT("animal_fur");
    Descriptor.Version = 1;
    Descriptor.Capabilities = bUseSharedProvider || bUseAlternateProvider
                                  ? TArray<FString>{TEXT("tissue")}
                                  : TArray<FString>{TEXT("guides"), TEXT("contact")};
    Descriptor.Providers = bUseSharedProvider      ? TArray<FString>{TEXT("tail_contact")}
                           : bUseAlternateProvider ? TArray<FString>{TEXT("rejecting_provider")}
                                                   : TArray<FString>{TEXT("quadruped_fur"), TEXT("tail_contact")};
    return Descriptor;
}

bool UTideExtensionProbe::CanAdvanceAfterformExtension_Implementation(float Seconds) const
{
    return !bRejectStep && FMath::IsFinite(Seconds) && Seconds > 0.f && Seconds <= .125f;
}

void UTideExtensionProbe::AdvanceAfterformExtension_Implementation(float Seconds)
{
    check(FMath::IsFinite(Seconds) && Seconds > 0.f && Seconds <= .125f);
    ++Steps;
    if (UAfterformExtensionSubsystem* Registry = Nested.Get())
    {
        Nested.Reset(); // one guarded retry request, never unbounded recursion
        bEnteredTwice = Registry->AdvanceExtensions(Seconds);
    }
}

void UTideExtensionProbe::ResetAfterformExtension_Implementation()
{
    Steps = 0;
    ++Resets;
}

IMPLEMENT_PRIMARY_GAME_MODULE(FTideModule, Tide, "Tide");
