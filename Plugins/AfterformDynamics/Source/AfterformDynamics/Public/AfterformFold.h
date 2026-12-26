#pragma once
#include "AfterformModel.h"
namespace afterform
{
// Tissue that spans a joint, such as the seat between pelvis and thigh. Two parts:
// carry() mixes the motion of both bones, so a moving leg excites the tissue model;
// Fold turns the joint angle into a crease that deepens, opens and overshoots a little.
// Axes are the bind mesh: X lateral, Y forward, Z up.
inline Vec carry(Vec onPelvis, Vec onThigh, double share)
{
    const double s = std::isfinite(share) ? std::clamp(share, 0., 1.) : 0.;
    return onPelvis * (1. - s) + onThigh * s;
}
// The slow swing of heavy tissue. It sits on top of the tissue model and grows with size, so a slim
// body barely shows it. Feed it movement only, without the gravity term: the tissue model already sags,
// and a slow spring would add centimetres of droop to a raised limb.
struct Sway
{
    Vec at, speed;
    void reset() { *this = Sway{}; }
    Vec step(double dt, Vec input, const Params& p)
    {
        if (!std::isfinite(dt) || dt > .125 || !std::isfinite(input.dot(input)))
        {
            reset();
            return {};
        }
        auto fit = [](double v) { return std::isfinite(v) ? std::clamp(v, 0., 1.) : .5; };
        const double size = fit(p.size), firm = fit(p.firmness), support = fit(p.support);
        const double w = 6.2831853 * (5.2 - 2.2 * size) * (.86 + .5 * firm + .3 * support);
        const double z = .07 + .22 * fit(p.damping) + .12 * support;
        const Vec to = input.clampLength(3800.) * (size * size * (1. - .6 * support) / (w * w));
        if (dt > 0.)
        {
            const double k = z * w, wd = w * std::sqrt(1. - z * z), e = std::exp(-k * dt);
            const double cs = e * std::cos(wd * dt), sn = e * std::sin(wd * dt) / wd;
            const Vec d = at - to, v = speed;
            at = to + d * cs + (v + d * k) * sn;
            speed = v * cs - (v * k + d * (w * w)) * sn;
        }
        // Soft travel stop; small movement stays exact.
        const double most = .4 + 3.2 * size, l = at.length();
        return l > .5 * most ? at * (.5 * most * (1. + std::tanh((l - .5 * most) / (.5 * most))) / l) : at;
    }
};
// Skin holds tissue from above, so it drops further than it lifts. Small movement stays exact.
inline Vec hang(Vec offset, double heavy)
{
    if (offset.z > 0. && heavy > 0.)
        offset.z /= 1. + .45 * std::min(heavy, 1.) * offset.z;
    return offset;
}
struct Fold
{
    // Zero is the authored rest shape. Positive crease is deeper, a little negative is opened out.
    // Stretch is 0 at rest and 1 with the thigh fully raised.
    double crease = 0., stretch = 0.;
    double creaseSpeed = 0., stretchSpeed = 0.;
    bool started = false;
    void reset() { *this = Fold{}; }

    static double ease(double x)
    {
        x = std::clamp(x, 0., 1.);
        return x * x * (3. - 2. * x);
    }
    // Direction of the thigh in the pelvis' bind axes; straight down is standing.
    static double flexion(Vec thigh) { return std::atan2(thigh.y, -thigh.z); }
    static double creaseAt(double angle) { return angle < 0. ? ease(-angle / .42) : -.3 * ease(angle / 1.05); }
    static double stretchAt(double angle) { return ease((angle - .25) / 1.45); }

    void step(double dt, Vec thigh, const Params& p)
    {
        const double length = thigh.length();
        if (!std::isfinite(dt) || dt > .125 || !std::isfinite(length) || length < 1.e-6)
        {
            reset();
            return;
        }
        if (dt <= 0.)
            return;
        // Near straight up and back the angle wraps; a hip never gets there, so hold the raised side.
        double angle = flexion(thigh);
        if (angle < -1.6)
            angle = 3.14159265;
        const double c = creaseAt(angle), s = stretchAt(angle);
        if (!started)
        {
            crease = c;
            stretch = s;
            started = true;
            return;
        }
        auto fit = [](double v) { return std::isfinite(v) ? std::clamp(v, 0., 1.) : .5; };
        const double size = fit(p.size), firm = fit(p.firmness);
        const double w = (30. + 16. * firm) / std::sqrt(.7 + .8 * size);
        const double z = .42 + .40 * fit(p.damping) + .12 * fit(p.support);
        settle(crease, creaseSpeed, c, w, z, dt);
        settle(stretch, stretchSpeed, s, w, z, dt);
    }

private:
    // Exact damped spring for a target held over the step, so frame rate does not change it.
    static void settle(double& x, double& v, double to, double w, double z, double dt)
    {
        const double k = z * w, wd = w * std::sqrt(1. - z * z), e = std::exp(-k * dt);
        const double cs = e * std::cos(wd * dt), sn = e * std::sin(wd * dt) / wd, d = x - to;
        x = to + d * cs + (v + k * d) * sn;
        v = v * cs - (k * v + w * w * d) * sn;
    }
};
} // namespace afterform
