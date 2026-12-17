#include "AfterformArtTools.h"
#include "Engine/Texture.h"
#include "EditorFramework/AssetImportData.h"
#include "UObject/UnrealType.h"
#include "Misc/Paths.h"

bool UAfterformArtTools::UsePortableSource(UTexture* Texture)
{
#if WITH_EDITOR && WITH_EDITORONLY_DATA
    // Replace Interchange's optional translator graph (node IDs include a machine-local
    // directory) with the texture's normal, portable reimport source metadata. Preserve
    // the original MD5, timestamp and path representation; do not touch the pixel data.
    if (!IsValid(Texture) || !Texture->GetPathName().StartsWith(TEXT("/Game/"))) return false;
    auto* Prop = FindFProperty<FObjectPropertyBase>(UTexture::StaticClass(), TEXT("AssetImportData"));
    if (!Prop || Prop->PropertyClass != UAssetImportData::StaticClass()) return false;
    auto* Prev = Cast<UAssetImportData>(Prop->GetObjectPropertyValue_InContainer(Texture));
    if (!IsValid(Prev) || Prev->GetSourceData().SourceFiles.Num() != 1) return false;
    const FString File = Prev->GetFirstFilename();
    if (File.IsEmpty() || !FPaths::FileExists(File)) return false;
    Texture->Modify();
    auto* Next = NewObject<UAssetImportData>(Texture, NAME_None, RF_Transactional);
    Next->Update(File);
    Prop->SetObjectPropertyValue_InContainer(Texture, Next);
    Texture->MarkPackageDirty();
    return FPaths::IsSamePath(Next->GetFirstFilename(), File);
#else
    return false;
#endif
}
