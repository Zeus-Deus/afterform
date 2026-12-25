#pragma once
#include <vector>
#include "AFGait.h"
namespace af
{
// A small network trained on recorded walks. It only describes how someone carries themselves;
// the gait solver keeps the feet planted, so a style can never make anybody slide.
struct StyleNet
{
    static constexpr int Out = 33, Wave = 7;
    struct Habit
    {
        float speed = 1, step = .6f, period = 1.3f, width = .2f, lift = .16f; // in leg lengths, seconds
    };
    int styles = 0, code = 0, vary = 0, hidden = 0;
    std::vector<Habit> habit;

    // Layout: styles, code, vary, hidden, then habits, codes, spreads, three layers, mean, scale.
    bool load(const float* d, size_t n)
    {
        styles = 0;
        if (!d || n < 4)
            return false;
        for (int i = 0; i < 4; ++i)
            if (!(d[i] >= 1 && d[i] <= 1024))
                return false;
        const int s = int(d[0]), e = int(d[1]), v = int(d[2]), h = int(d[3]), in = Wave + e + v;
        const size_t want = 4 + size_t(s) * (5 + e + v) + size_t(h) * (in + 1) + size_t(h) * (h + 1)
                            + size_t(Out) * (h + 1) + 2 * Out;
        if (n != want)
            return false;
        for (size_t i = 0; i < n; ++i)
            if (!std::isfinite(d[i]))
                return false;
        w.assign(d, d + n);
        code = e;
        vary = v;
        hidden = h;
        habit.resize(s);
        for (int i = 0; i < s; ++i)
        {
            const float* q = &w[4 + i * 5];
            habit[i] = {q[0], q[1], q[2], q[3], q[4]};
        }
        styles = s;
        return true;
    }
    const float* codes(int s) const { return &w[4 + size_t(styles) * 5 + size_t(s) * code]; }
    const float* spread(int s) const { return &w[4 + size_t(styles) * (5 + code) + size_t(s) * vary]; }

private:
    friend struct Persona;
    std::vector<float> w;
};
// One character's current mood. Blend two styles for "a bit tired" or "slightly drunk".
struct Persona
{
    const StyleNet* net = nullptr;
    int from = 0, to = 0;
    float blend = 0;
    float strength = 1, restless = 1; // restless: how much each step differs from the last
    uint32_t seed = 1;

    void wear(int style)
    {
        from = to = style;
        blend = 0;
    }
    StyleNet::Habit habit() const
    {
        const auto &a = net->habit[from], &b = net->habit[to];
        auto m = [&](float x, float y) { return x + (y - x) * blend; };
        return {m(a.speed, b.speed), m(a.step, b.step), m(a.period, b.period), m(a.width, b.width),
                m(a.lift, b.lift)};
    }
    // Call before Gait::advance. Fades out by itself when the character stands still.
    void drive(Gait& g, float dt)
    {
        if (!net || !net->styles || !(dt > 0))
            return;
        const int s = net->styles, e = net->code, v = net->vary, h = net->hidden, in = StyleNet::Wave + e + v;
        const float leg = g.legLength(), hips = std::max(std::abs(g.rig.hip[1].y - g.rig.hip[0].y), 1.f);
        const auto own = habit();
        const float speed = std::sqrt(g.velocity.x * g.velocity.x + g.velocity.y * g.velocity.y) / leg;
        g.style.stepLength = std::clamp(own.step / (.34f + .33f * own.speed), .4f, 1.6f);
        g.style.patience = std::clamp(own.period, .75f, 2.2f);
        g.style.width = std::clamp(own.width * leg / hips, .4f, 1.8f);
        g.style.lift = std::clamp(own.lift / .16f, .3f, 1.5f);

        x.assign(in, 0);
        const float a = 6.2831853f * g.phase;
        for (int k = 0; k < 3; ++k)
        {
            x[2 * k] = std::sin(a * (k + 1));
            x[2 * k + 1] = std::cos(a * (k + 1));
        }
        // Ask for speeds near the recorded ones; the network has never seen anything else.
        x[6] = std::clamp(speed, own.speed * .7f, own.speed * 1.3f) - 1;
        for (int k = 0; k < e; ++k)
            x[7 + k] = net->codes(from)[k] + (net->codes(to)[k] - net->codes(from)[k]) * blend;
        drift.resize(v, 0);
        for (int k = 0; k < v; ++k)
        {
            const float sd = net->spread(from)[k] + (net->spread(to)[k] - net->spread(from)[k]) * blend;
            const float r = dt / .6f;
            drift[k] += -drift[k] * r + std::sqrt(2 * r) * noise() * sd * restless;
            drift[k] = std::clamp(drift[k], -2.5f * sd, 2.5f * sd);
            x[7 + e + k] = drift[k];
        }
        const float* p = &net->w[4 + size_t(s) * (5 + e + v)];
        auto layer = [&](const std::vector<float>& i, std::vector<float>& o, int rows)
        {
            const int cols = int(i.size());
            o.assign(rows, 0);
            for (int r = 0; r < rows; ++r)
                for (int c = 0; c < cols; ++c)
                    o[r] += p[r * cols + c] * i[c];
            p += size_t(rows) * cols;
            for (int r = 0; r < rows; ++r)
                o[r] += p[r];
            p += rows;
        };
        layer(x, h0, h);
        for (float& q : h0)
            q = std::tanh(q);
        layer(h0, h1, h);
        for (int k = 0; k < h; ++k)
            h1[k] = std::tanh(h1[k]) + h0[k];
        layer(h1, y, StyleNet::Out);
        for (int k = 0; k < StyleNet::Out; ++k)
            y[k] = y[k] * p[StyleNet::Out + k] + p[k];
        auto at = [&](int k) { return Point{y[k], y[k + 1], y[k + 2]}; };
        auto& m = g.manner;
        m.pelvis = {std::clamp(y[0], -.25f, .25f), std::clamp(y[1], -.2f, .2f), std::clamp(y[2], -.25f, .06f)};
        m.hips = basis(at(3), at(6));
        m.chest = basis(at(9), at(12));
        m.head = basis(at(15), at(18));
        for (int i = 0; i < 2; ++i)
        {
            m.upperArm[i] = at(21 + 6 * i);
            m.forearm[i] = at(24 + 6 * i);
        }
        const float want = strength * sat(speed / std::max(own.speed * .5f, .05f));
        m.weight += (want - m.weight) * (1 - std::exp(-dt * 4));
    }
    // Rotation that takes +X to forward and +Z as close to up as it can.
    static Rotor basis(Point forward, Point up)
    {
        const Point f = forward.unit({1, 0, 0});
        const Rotor first = Rotor::between({1, 0, 0}, f);
        const Point u = (up - f * up.dot(f)).unit(first * Point{0, 0, 1}), z = first * Point{0, 0, 1};
        return Rotor::about(f, std::atan2(f.dot(z.cross(u)), z.dot(u))) * first;
    }

private:
    std::vector<float> x, h0, h1, y, drift;
    float noise()
    {
        float sum = 0;
        for (int i = 0; i < 3; ++i)
        {
            seed = seed * 1664525u + 1013904223u;
            sum += float(seed >> 8) / 8388608.f - 1;
        }
        return sum; // close enough to a unit normal
    }
};
} // namespace af
