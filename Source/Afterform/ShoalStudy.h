#pragma once
#include "CoreMinimal.h"
#include "ShoalLens.h"
#include "ShoalSpray.h"
#include "ShoalSheet.h"
#include "ShoalRunup.h"
#include "ShoalMooring.h"
#include "UObject/WeakObjectPtr.h"

class ALabPawn;
class APlayerController;
class UProceduralMeshComponent;
class UMeshComponent;
class UMaterialInstanceDynamic;
class UTexture2D;
class USceneCaptureComponent2D;
class UTextureRenderTarget2D;
struct FMinimalViewInfo;
struct FShoalUpload;

// The demo lives entirely in the game. It reads a portable station into one GPU texture;
// a material can change or disappear without owning the physics clock.
struct FShoalStudy
{
    explicit FShoalStudy(ALabPawn& InLab) : Lab(InLab) {}
    ~FShoalStudy();
    bool Start(int32 ViewId);
    bool Command(const FString& Name, const FString& Target);
    void Input(APlayerController* PC);
    void Tick(float RealDt);
    void Camera(FMinimalViewInfo& V) const;
    FString Status() const;
    void Action(int32 Id);
    FString Readout() const;
    int32 DrawingLevel() const { return Optics < 0 ? Quality : Optics; }
    const TCHAR* DrawingLabel() const;
    ALabPawn& Lab;
    station::Shoal Site;
    int32 View = 0, Quality = 1, Impacts = 0, OpticalPass = 0;
    bool bPaused = false, bCalm = false, bHud = true, bExit = false;
    enum class EHold : uint8
    {
        None,
        Memory,
        Assets
    };
    EHold Hold = EHold::None;
    bool RoomHeld() const { return Hold != EHold::None; }

private:
    bool Configure();
    bool AttachDisplay();
    bool Step(unsigned Remaining = 1);
    void UpdateDisplay();
    void Upload();
    void BuildGrid();
    void PrepareSpray();
    void UpdateMirror(const station::Lens& Camera, const FVector& Origin);
    void ReleaseMirror();
    void DrawSpray(const station::Lens& Viewport);
    bool Light(bool Dawn);
    UMaterialInstanceDynamic* AddDisplay(UMeshComponent* Mesh, const TCHAR* Name, bool bReadsWater);
    void Finalize();
    void Select(int32 Id);
    void Impact(float X, float Y, float Strength);
    station::Lens Lens() const;
    TWeakObjectPtr<UProceduralMeshComponent> Ocean;
    TWeakObjectPtr<UProceduralMeshComponent> FloatMesh;
    TWeakObjectPtr<UProceduralMeshComponent> Beads;
    TWeakObjectPtr<UMaterialInstanceDynamic> SkyLight, SprayLight, MarkerPaint;
    TWeakObjectPtr<USceneCaptureComponent2D> ReflectedView;
    TWeakObjectPtr<UTextureRenderTarget2D> ReflectedColor;
    int32 ReflectedFrame = -1, MirrorViews = 0, Optics = -1;
    bool bUseMirror = true;
    station::Runup Marks;
    station::Mooring Mooring;
    bool bTrim = true, bCollar = true;
    station::Spindrift Plume;
    TArray<FVector> DropletPositions;
    TArray<FColor> DropletColors;
    FVector CrownOrigin = FVector::ZeroVector;
    station::Crown::Event Curtain;
    int32 Reentries = 0, WarmSpray = 0;
    bool bSpray = true, bDawn = false, bRunup = true;
    TArray<TWeakObjectPtr<UMeshComponent>> DisplayObjects;
    TArray<TWeakObjectPtr<UMaterialInstanceDynamic>> FieldReaders;
    TWeakObjectPtr<UMaterialInstanceDynamic> Material;
    TWeakObjectPtr<UTexture2D> Maps;
    TSharedPtr<FShoalUpload, ESPMode::ThreadSafe> Pending[3];
    TArray<station::Pixel> Pixels;
    TSharedPtr<class FShoalFilmView, ESPMode::ThreadSafe> FilmView;
    FString Series;
    TArray<double> Intervals;
    double LastTime = 0., Bank = 0., SimMs = 0.;
    int32 SimStep = 0, StartTick = 0, DropFrame = -1, UploadCount = 0, Deferred = 0;
    float Pan = 0, Tilt = 0, Magnification = 1, LastX = 0, LastY = 0;
    bool bLastDown = false, bRmb = false, bStroking = false, bDirty = true, bMarker = true, bShowFoam = true,
         bOpenBed = false, bStop = false;
};
