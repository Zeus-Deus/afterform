#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "AfterformArtTools.generated.h"

class UTexture;

// Editor-only helper compiled in the temporary staging project. Never add to game builds.
UCLASS()
class UAfterformArtTools : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="Afterform|Distribution")
    static bool UsePortableSource(UTexture* Texture);
};
