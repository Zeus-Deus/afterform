#pragma once
#include "AfterformModel.h"

namespace afterform
{
// Nearest-surface contact envelope, in the same cm/s convention as the learned model.
// Force is a relative animation control, not a force reading. No injury model.
struct LocalContact
{
    enum Type
    {
        Orbit = 0,
        Tap = 1,
        Press = 2,
        Grab = 3,
        Slap = 4,
        Punch = 5
    };
    Vec displacement, velocity, drive;
    void reset() { *this = LocalContact{}; }
    static double duration(int mode)
    {
        return mode == Tap ? .068 : mode == Slap ? .082 : mode == Punch ? .094 : 0.;
    }
    static Vec unit(Vec v)
    {
        const double n = v.length();
        return n > 1.e-6 ? v * (1. / n) : Vec{};
    }
    void step(double dt, int mode, double t, bool held, Vec normal, Vec screenRight, Vec gesture, double force,
              double mobility, double firmness, double damping, double support, double gripCm = 0.)
    {
        if (!std::isfinite(dt + t + force + mobility + firmness + damping + support + normal.length()
                           + screenRight.length() + gesture.length() + gripCm)
            || dt > .125 || mode < 0 || mode > 5)
        {
            reset();
            return;
        }
        if (dt <= 0.)
            return;
        auto fit = [](double v) { return std::clamp(v, 0., 1.); };
        normal = unit(normal);
        gesture = gesture.clampLength(14.);
        const Vec tangent = gesture - normal * gesture.dot(normal);
        const double gain =
            1.27 * fit(force) * fit(mobility) * (1. - .42 * fit(firmness)) * (1. - .26 * fit(support));
        Vec target;
        drive = {};
        if (const double span = duration(mode); span > 0.)
        {
            const double a = std::clamp(t / span, 0., 1.);
            const double envelope = std::sin(3.141592653589793 * a) * gain;
            Vec direction = normal * (-1.);
            if (mode == Slap)
            {
                // A quick swipe steers the shear component in the tangent plane.
                const Vec across = unit(screenRight - normal * screenRight.dot(normal));
                const Vec shear = tangent.length() > .65 ? unit(tangent) : across;
                direction = unit(normal * (-.53) + shear * .89 + Vec{0, 0, -.17});
            }
            else if (mode == Tap)
                direction = unit(direction + Vec{0, 0, -.24} + tangent.clampLength(3.) * .075);
            target = direction * ((mode == Tap ? 1.57 : mode == Slap ? 3.72 : 4.08) * envelope);
            drive = direction * ((mode == Tap ? 1650. : mode == Slap ? 3590. : 4100.) * envelope);
        }
        else if (held && mode == Press)
        {
            target = (normal * (-3.05) + tangent * .1) * gain;
            drive = (normal * (-1380.) + tangent * 23.) * gain;
        }
        else if (held && mode == Grab)
        {
            // Zero retains the original plane drag. Add depth along the moving surface normal.
            const double depth = std::clamp(gripCm, -6.9, 6.9);
            const Vec pull = (gesture * .66 + normal * (.64 + .24 * gesture.length() + depth)).clampLength(6.6);
            target = pull * gain;
            drive = pull * (351. * gain);
        }
        drive = drive.clampLength(3600.);
        const double cap = mobility < .4 ? 1.42 : 6.25;
        target = target.clampLength(.94 * cap);
        // Exact damped response over a constant-target interval. Velocity is carried
        // through release; a weaker, fading rim in the shader follows its derivative.
        const double w = 44. + fit(firmness) * 19.;
        const double zeta = held && (mode == Grab || mode == Press) ? .72 : .21 + .43 * fit(damping);
        const double k = zeta * w;
        const double wd = w * std::sqrt(1. - zeta * zeta);
        const double a = std::exp(-k * dt);
        const double c = std::cos(wd * dt), s = std::sin(wd * dt) / wd;
        const Vec d = displacement - target;
        displacement = target + (d * c + (velocity + d * k) * s) * a;
        velocity = (velocity * c - (velocity * k + d * (w * w)) * s) * a;
        if (displacement.length() > cap)
        {
            Vec n = unit(displacement);
            displacement = n * cap;
            velocity = velocity - n * std::max(0., n.dot(velocity));
        }
    }
};
} // namespace afterform
