#include "LabPawn.h"

void ALabPawn::TrialRelight()
{
    // Capture only. Send pointer events through the same HUD as the player; never
    // alter exposure or colour in the recorded frames after rendering.
    if (ViewFrame == 0)
    {
        Act(54);
        Act(12);
    }
    auto DragLight = [&](int32 Dial, int32 First, int32 Last, float From, float To)
    {
        if (ViewFrame < First || ViewFrame > Last + 1)
            return;
        const float T = FMath::Clamp(float(ViewFrame - First) / float(Last - First), 0.f, 1.f);
        const float Alpha = FMath::Lerp(From, To, T * T * (3.f - 2.f * T));
        Pointer(FVector2D(PanelLeft() + 129.f + 144.f * Alpha, PanelTop() + 221.f + 44.f * Dial),
                ViewFrame == First, ViewFrame <= Last, false);
    };
    DragLight(0, 6, 65, .5f, .95f);
    DragLight(2, 67, 81, .5f, .21f);
    DragLight(5, 83, 98, .5f, .90f);
    DragLight(0, 100, 166, .95f, .5f);
    if (ViewFrame == 169 || ViewFrame == 170)
        Pointer(FVector2D(PanelLeft() + 92, PanelTop() + 546), ViewFrame == 169, ViewFrame == 169, false);
}
