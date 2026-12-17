#pragma once

// A measurement only: never feeds forces, picking or integration. The lifetime is
// one contact. Count 120 Hz simulation samples, not video frames or wall time.
struct FReturnWindow
{
    static constexpr int Hz = 120, Confirm = 12;
    int Free = 0, Below = 0;
    bool SawHold = false, Interrupted = false;

    void Sample(bool Held, float DistanceCm)
    {
        if (Held)
        {
            Interrupted |= Free != 0;
            SawHold = true;
            return;
        }
        if (!SawHold)
            return;
        ++Free;
        // Energy can carry the patch back out after it first crosses neutral.
        // Count only the final continuous sub-millimetre interval.
        Below = DistanceCm >= 0.f && DistanceCm < .1f ? Below + 1 : 0;
    }

    // Call only at natural completion. Aborted gestures are discarded instead.
    int Milliseconds() const
    {
        if (!SawHold || Interrupted || Below < Confirm)
            return -1;
        return int(((Free - Below) * 1000LL + Hz / 2) / Hz);
    }
};
