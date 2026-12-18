#pragma once
#include "CoreMinimal.h"
#include "ProceduralMeshComponent.h"

// Reusable dynamic trim, with stable topology between fastener changes. One
// draw per material, no particle actors, no per-frame collision recook.
struct FAfterformTrimMesh
{
    TArray<FVector> P, N;
    TArray<FVector2D> UV;
    TArray<int32> Indices;
    TArray<FProcMeshTangent> T;
    TArray<FColor> Colors;
    void Clear()
    {
        P.Reset();
        N.Reset();
        UV.Reset();
        Indices.Reset();
        T.Reset();
        Colors.Reset();
    }
    int32 Vertex(FVector Pos, FVector Normal, FVector2D Tex, FColor Color = FColor::White,
                 FVector Along = FVector::ZeroVector)
    {
        if (Along.IsNearlyZero())
            Along = FVector::CrossProduct(FMath::Abs(Normal.Z) > .98 ? FVector::ForwardVector : FVector::UpVector,
                                          Normal)
                        .GetSafeNormal();
        N.Add(Normal);
        UV.Add(Tex);
        Colors.Add(Color);
        T.Emplace(Along, false);
        return P.Add(Pos);
    }
    void Quad(int32 A, int32 B, int32 C, int32 D) { Indices.Append({A, B, C, A, C, D}); }
    void Tube(FVector A, FVector B, double Radius, int Sides = 8, FColor Color = FColor::White,
              double EndRadius = -1)
    {
        FVector Axis = (B - A).GetSafeNormal();
        if (Axis.IsNearlyZero())
            return;
        FVector U, V;
        Axis.FindBestAxisVectors(U, V);
        if (EndRadius < 0)
            EndRadius = Radius;
        int32 Base = P.Num();
        for (int I = 0; I < Sides; ++I)
        {
            double Angle = 2 * UE_DOUBLE_PI * I / Sides;
            FVector Radial = U * FMath::Cos(Angle) + V * FMath::Sin(Angle);
            Vertex(A + Radial * Radius, Radial, {double(I) / Sides, 0}, Color, Axis);
            Vertex(B + Radial * EndRadius, Radial, {double(I) / Sides, 1}, Color, Axis);
            int32 J = Base + I * 2, K = Base + (I + 1) % Sides * 2;
            Quad(J, K, K + 1, J + 1);
        }
    }
    // Use connected, parallel-transported rings instead of separate tubes with gaps at bends.
    void Strand(TConstArrayView<FVector> Path, double Radius, int Sides = 8)
    {
        if (Path.Num() < 2 || Sides < 3)
            return;
        FVector U, V;
        for (int I = 0; I < Path.Num(); ++I)
        {
            FVector Axis = (Path[FMath::Min(I + 1, Path.Num() - 1)] - Path[FMath::Max(I - 1, 0)]).GetSafeNormal();
            if (Axis.IsNearlyZero())
                Axis = FVector::DownVector;
            if (!I)
                Axis.FindBestAxisVectors(U, V);
            else
            {
                U = FVector::VectorPlaneProject(U, Axis).GetSafeNormal();
                if (U.IsNearlyZero())
                    Axis.FindBestAxisVectors(U, V);
                else
                    V = FVector::CrossProduct(U, Axis).GetSafeNormal();
            }
            int32 Start = P.Num();
            for (int J = 0; J < Sides; ++J)
            {
                const double Phi = 2. * UE_DOUBLE_PI * J / Sides;
                const FVector Radial = U * FMath::Cos(Phi) + V * FMath::Sin(Phi);
                Vertex(Path[I] + Radial * Radius, Radial, {double(J) / Sides, double(I) / (Path.Num() - 1)},
                       FColor::White, Axis);
                if (I)
                {
                    int A = Start + J, B = Start + (J + 1) % Sides;
                    Quad(A - Sides, B - Sides, B, A);
                }
            }
        }
    }
    void Bead(FVector Centre, FVector Radius, FColor Color = FColor::White, int Sides = 8, int Rings = 5)
    {
        int32 Base = P.Num();
        for (int J = 0; J <= Rings; ++J)
        {
            double Phi = UE_DOUBLE_PI * (double(J) / Rings - .5);
            for (int I = 0; I < Sides; ++I)
            {
                double A = 2. * UE_DOUBLE_PI * I / Sides;
                FVector Dir(FMath::Cos(Phi) * FMath::Cos(A), FMath::Cos(Phi) * FMath::Sin(A), FMath::Sin(Phi));
                Vertex(Centre + Dir * Radius, Dir, {double(I) / Sides, double(J) / Rings}, Color);
                if (J)
                {
                    int32 A0 = Base + J * Sides + I, B0 = Base + J * Sides + (I + 1) % Sides;
                    Quad(A0 - Sides, A0, B0, B0 - Sides);
                }
            }
        }
    }
    void Flush(UProceduralMeshComponent* Target, int32 Slot, bool bStaticTopology = false)
    {
        if (!Target)
            return;
        if (Indices.IsEmpty())
        {
            if (Target->GetProcMeshSection(Slot))
                Target->SetMeshSectionVisible(Slot, false);
            return;
        }
        auto* Existing = Target->GetProcMeshSection(Slot);
        if (bStaticTopology && Existing && Existing->ProcVertexBuffer.Num() == P.Num()
            && Existing->ProcIndexBuffer.Num() == Indices.Num())
        {
            if (!Existing->bSectionVisible)
                Target->SetMeshSectionVisible(Slot, true);
            Target->UpdateMeshSection(Slot, P, N, UV, Colors, T);
        }
        else
            Target->CreateMeshSection(Slot, P, Indices, N, UV, Colors, T, false);
    }
};