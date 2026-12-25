#pragma once
#include "AFStyle.h"
namespace af
{
// Dances learned from video or motion capture. A dance is a code in the network, not a clip: it has a
// beat, it can be blended with another one, and no two bars come out the same. Add your own with
// Tools/Motion/dances.py.
struct Dancer
{
    static constexpr int Out = 43; // 33 for the body, then x, y, height, yaw and contact per foot
    const StyleNet* net = nullptr;
    int from = 0, to = 0;
    float blend = 0;   // between two dances
    float freedom = 1; // how far each bar may stray from the average one
    float energy = 1;  // size of the movement
    float tempo = 0;   // beats per minute of the music; zero keeps the speed it was learned at
    float beats = 2;   // beats in one cycle of the steps
    float phase = 0;
    bool mirror = false; // dance it on the other side
    uint32_t seed = 1;

    void play(int dance)
    {
        from = to = dance;
        blend = 0;
    }
    float period() const
    {
        if (tempo > 0)
            return 60 * beats / tempo;
        return net->habit[from].period + (net->habit[to].period - net->habit[from].period) * blend;
    }
    // Call before Gait::advance. Set strength to 0 to stop; the feet find their way home.
    void drive(Gait& g, float dt, float strength = 1)
    {
        if (!net || !net->styles || net->out != Out || !(dt > 0))
            return;
        phase += dt / std::max(period(), .2f);
        phase -= std::floor(phase);
        const int e = net->code, v = net->vary;
        x.assign(StyleNet::Wave + e + v, 0);
        for (int k = 0; k < 3; ++k)
        {
            x[2 * k] = std::sin(6.2831853f * phase * (k + 1));
            x[2 * k + 1] = std::cos(6.2831853f * phase * (k + 1));
        }
        for (int k = 0; k < e; ++k)
            x[7 + k] = mix1(net->codes(from)[k], net->codes(to)[k]);
        spread.resize(v);
        for (int k = 0; k < v; ++k)
            spread[k] = mix1(net->spread(from)[k], net->spread(to)[k]);
        drift.seed = seed;
        drift.move(spread.data(), v, dt, freedom, .9f);
        seed = drift.seed;
        std::copy(drift.at.begin(), drift.at.end(), x.begin() + 7 + e);
        net->run(x, y);
        if (mirror)
            reflect(y);
        for (int k = 0; k < 3; ++k)
            y[k] *= energy;
        auto& m = g.manner;
        af::wear(m, y);
        m.weight += (strength - m.weight) * (1 - std::exp(-dt * 5));
        auto& s = g.steps;
        s.active = strength > 0;
        for (int i = 0; i < 2; ++i)
        {
            const float* f = &y[33 + 5 * i];
            s.at[i] = {f[0] * energy, f[1] * energy, std::clamp(f[2], 0.f, .3f)};
            s.yaw[i] = std::clamp(f[3], -.9f, .9f);
            // Two thresholds, so a foot does not flutter on the edge of contact.
            s.down[i] = f[4] > (s.down[i] ? .35f : .55f);
        }
    }

private:
    std::vector<float> x, y, spread;
    Drift drift;
    float mix1(float a, float b) const { return a + (b - a) * blend; }
    static void reflect(std::vector<float>& y)
    {
        for (int k = 1; k < 33; k += 3)
            y[k] = -y[k];
        for (int k = 0; k < 6; ++k)
            std::swap(y[21 + k], y[27 + k]);
        for (int k = 0; k < 5; ++k)
            std::swap(y[33 + k], y[38 + k]);
        for (int k : {34, 36, 39, 41})
            y[k] = -y[k];
    }
};
} // namespace af
