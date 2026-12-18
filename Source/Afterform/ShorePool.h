#pragma once
#include "ShoreMesh.h"
#include "StudioMotion.h"
#include "AFWater.h"
struct FShoreLab;
// Optional movement demo; no new dependencies in the baseline gallery or the torso scene.
struct FShorePool
{
    struct FSample
    {
        FVector Root;
        FStudioFrame Body;
    };
    struct FDrop
    {
        FVector P, V;
        float Radius, Life;
    };
    FShoreLab& Owner;
    explicit FShorePool(FShoreLab& Lab) : Owner(Lab) {}
    TArray<FSample> Frames;
    UStaticMeshComponent* Sky = nullptr;
    UStaticMesh* Room = nullptr;
    UProceduralMeshComponent *Lake = nullptr, *Foam = nullptr;
    UMaterialInstanceDynamic *Pool = nullptr, *Cheap = nullptr, *Ceramic = nullptr, *Spray = nullptr;
    UMaterialInstanceDynamic* Deck = nullptr;
    struct FImpactRing
    {
        FVector At;
        float Age, Radius;
    };
    TArray<FImpactRing> Impacts;
    FLinearColor Marks[6]{};
    bool Planted[2]{};
    int32 Footfalls = 0, DeckDrops = 0, Supported = 0;
    FShoreMesh Surface, Particles, Rings;
    void UpdateDeck(bool Live);
    FRandomStream Random;
    af::Wake Wave;
    FVector Previous[32]{};
    TArray<FDrop> Drops;
    int32 FabricDrops = 0, SkinDrops = 0, HairDrops = 0;
    // Candidate drips are actual free vertices at the lowest edge, not arbitrary IDs.
    TArray<int32> HemNodes;
    TArray<float> X, Y;
    static constexpr float MotionRate = 120.f;
    float LastTime = -1, Peak = 0, Rate = MotionRate;
    int32 Emissions = 0, Waves = 0, Weight = 0;
    bool bInPool = false, bFirst = true, bFirstPose = true, bHadWake = false;
    bool LoadMotion();
    static bool ReadMotion(int32 Athlete, TArray<FSample>& Out);
    bool Setup();
    void Mount(bool Enabled);
    void Reset();
    void Sample(FStudioFrame& Out);
    void Evolve(float Dt);
    void Render();
    void Emit(const FVector& Origin, float Amount, float Speed, bool bSpray);
    void Camera(FMinimalViewInfo& V, float Aspect) const;
    static double Floor(double X);
};
