#pragma once
#include "AFContactFrame.h"
#include <array>
#include <vector>

namespace af
{
// Stitch pairs are authored in order from collar to hem. Releasing constraints
// never rips the body mesh or rewrites render indices during a draw.
enum class Closure
{
    Slider,
    Knot,
    Rip
};
struct Seam
{
    Closure mode = Closure::Slider;
    float aperture = 0, strength = 4.5f, releaseCm = 12.f;
    std::vector<float> damage;
    void configure(Closure m, unsigned count)
    {
        mode = m;
        damage.assign(count, 0.f);
        aperture = 0;
    }
    void reset()
    {
        std::fill(damage.begin(), damage.end(), 0.f);
        aperture = 0;
    }
    void setSlider(float amount)
    {
        if (mode == Closure::Slider && std::isfinite(amount))
            aperture = sat(amount);
    }
    void pullCord(float cm)
    {
        if (mode == Closure::Knot && std::isfinite(cm) && cm >= releaseCm)
            aperture = 1;
    }
    void strain(unsigned i, float separation, float dt)
    {
        if (mode != Closure::Rip || i >= damage.size() || damage[i] >= 1 || !(dt > 0 && dt <= .125f)
            || !std::isfinite(separation))
            return;
        // Threshold has units of displacement, not Newtons. A one-frame spike
        // mustn't cut a stitch. A neighbouring failure concentrates tension.
        float yield = std::max(.1f, strength);
        if ((i > 0 && damage[i - 1] >= 1) || (i + 1 < damage.size() && damage[i + 1] >= 1))
            yield *= .78f;
        float rate = separation > yield ? std::min(16.f, (separation / yield - 1.f) * 22.f) : -4.f;
        damage[i] = sat(damage[i] + dt * rate);
    }
    bool closed(unsigned i) const
    {
        return i < damage.size() && damage[i] < 1 && i >= unsigned(aperture * damage.size() + .5f);
    }
    unsigned engaged() const
    {
        unsigned n = 0;
        for (unsigned i = 0; i < damage.size(); ++i)
            n += closed(i);
        return n;
    }
};
// Centimetre-scale split draw cord. Position constraints also work for a
// moving attachment. An optional goal only controls the free end.
struct Cord
{
    static constexpr int Count = 12;
    static constexpr float Length = 21.f;
    std::array<Point, Count> p{}, last{};
    Point end() const { return p.back(); }
    void seed(Point start, float sign)
    {
        for (int i = 0; i < Count; ++i)
        {
            float t = float(i) / (Count - 1);
            last[i] = p[i] = start + Point{1.4f * t, sign * Length * t, -3 * t};
        }
    }
    void advance(float dt, Point start, const ContactFrame& frame, const Point* target,
                 Point gravity = {0, 0, -980})
    {
        if (!(dt > 0 && dt <= .05f) || !start.finite())
            return;
        bool held = target && target->finite();
        p[0] = start;
        float drag = std::exp(-4.3f * dt);
        for (int i = 1; i < Count; ++i)
        {
            Point vel = (p[i] - last[i]).limit(320.f * dt);
            last[i] = p[i];
            p[i] += vel * drag + gravity * (dt * dt);
        }
        if (held)
            p.back() = start + (*target - start).limit(Length);
        for (int k = 0; k < 8; ++k)
        {
            for (int j = 1; j < Count; ++j)
            {
                int i = (k % 2 == 0 ? j : Count - j);
                Point d = p[i] - p[i - 1];
                float dist = d.norm();
                if (dist < 1.e-6f)
                    continue;
                Point fix = d * ((dist - Length / (Count - 1)) / dist);
                float a = i == 1 ? 0.f : (held && i == Count - 1 ? 1.f : .5f);
                p[i - 1] += fix * a;
                p[i] -= fix * (1 - a);
            }
            for (int i = 1; i < Count; ++i)
                for (auto& shape : frame)
                    shape.expell(p[i], .22f);
        }
        // Bound accumulated chain stretch after the alternating passes. At 30 Hz
        // gravity otherwise elongates this 21 cm cord to almost 30 cm. The free
        // end may slip behind a distant hand target, never through its eyelet.
        for (int i = 1; i < Count; ++i)
        {
            Point delta = p[i] - p[i - 1];
            p[i] = p[i - 1] + delta.limit(1.0075f * Length / (Count - 1));
        }
    }
};
} // namespace af
