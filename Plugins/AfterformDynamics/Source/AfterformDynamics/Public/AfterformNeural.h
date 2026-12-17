#pragma once
#include "AfterformModel.h"
#include "AFNetwork.inl"

namespace afterform
{
// Three stable damped modes per axis. The network predicts modal parameters only when a
// slider or region changes; no tensor framework or graphics read-back is needed at runtime.
struct Coefficients
{
    double omega[9]{}, compliance[9]{};
    static Coefficients predict(const Params& p)
    {
        using namespace weights;
        auto fit = [](double x) { return float(2. * std::clamp(x, 0., 1.) - 1.); };
        float input[8] = {fit(p.size), fit(p.firmness), fit(p.support), 0, 0, 0, 0, 0};
        input[3 + std::clamp(int(p.region), 0, 4)] = 1;
        auto dense =
            [](int cols, int rows, const float* x, const float* w, const float* b, float* y, bool nonlinear)
        {
            for (int i = 0; i < rows; ++i)
            {
                float sum = b[i];
                for (int j = 0; j < cols; ++j)
                    sum += w[cols * i + j] * x[j];
                y[i] = nonlinear ? std::tanh(sum) : sum;
            }
        };
        float t[40], h[40], y[18];
        dense(8, 40, input, W0, B0, t, true);
        dense(40, 40, t, W1, B1, h, true);
        dense(40, 18, h, W2, B2, y, false);
        Coefficients out;
        constexpr double Dc0[3] = {.00065, .00014, .00064}, WInit[3] = {43., 71., 43.};
        for (int i = 0; i < 3; ++i)
        {
            const float* k = y + 6 * i;
            int j = 3 * i;
            const double w = WInit[i] * std::exp(k[1]), d = Dc0[i] * std::exp(k[0]);
            const double b = .40 * std::tanh(k[4]), c = .22 * std::tanh(k[5]);
            out.omega[j] = w;
            out.omega[j + 1] = w * (1.82 + .59 * std::tanh(k[2]));
            out.omega[j + 2] = w * (3.74 + 1.40 * std::tanh(k[3]));
            out.compliance[j] = d * (1. - b - c);
            out.compliance[j + 1] = d * b;
            out.compliance[j + 2] = d * c;
        }
        return out;
    }
};
struct NeuralModel
{
    struct ModeState
    {
        double x = 0., v = 0.;
    };
    ModeState state[9]{};
    Coefficients coef;
    Params last;
    bool loaded = false;
    Vec surface;
    void reset() { *this = NeuralModel{}; }
    Vec step(double dt, Vec input, const Params& p)
    {
        if (!std::isfinite(dt) || dt > .125 || !std::isfinite(input.dot(input))
            || !std::isfinite(p.size + p.firmness + p.damping + p.support))
        {
            reset();
            return {};
        }
        if (dt <= 0.)
            return surface;
        if (!loaded || p.region != last.region
            || std::abs(p.size - last.size) + std::abs(p.firmness - last.firmness)
                       + std::abs(p.support - last.support)
                   > .00025)
        {
            coef = Coefficients::predict(p);
            last = p;
            loaded = true;
        }
        // Closed-form state transition for piecewise constant acceleration. The previous displacement
        // and velocity survive between steps, including when a user changes material or size mid-stride.
        const double zeta = .17 + .47 * std::clamp(p.damping, 0., 1.) + .10 * std::clamp(p.support, 0., 1.);
        const double beta = std::sqrt(1. - zeta * zeta);
        const Vec a = input.clampLength(3800.);
        const double f[] = {a.x, a.y, a.z};
        double sum[3] = {};
        for (int i = 0; i < 9; ++i)
        {
            auto& m = state[i];
            double w = coef.omega[i], wd = beta * w, k = zeta * w, e = std::exp(-k * dt),
                   cs = e * std::cos(wd * dt), sn = e * std::sin(wd * dt) / wd;
            const double equilibrium = coef.compliance[i] * f[i / 3];
            double d = m.x - equilibrium;
            m.x = equilibrium + d * cs + (m.v + k * d) * sn;
            m.v = m.v * cs - (k * m.v + w * w * d) * sn;
            sum[i / 3] += m.x;
        }
        // A soft anatomical travel stop beyond the linear range. Keep small displacements exact.
        const double Limits[] = {1., .86, .64, .48, .96};
        double cap = Limits[std::clamp(int(p.region), 0, 4)] * (1.15 + 2.6 * std::clamp(p.size, 0., 1.))
                     * (1. - .24 * std::clamp(p.support, 0., 1.));
        Vec v{sum[0], sum[1], sum[2]};
        double d = v.length();
        if (d > cap * .58)
        {
            double room = .42 * cap;
            v = v * ((.58 * cap + room * std::tanh((d - .58 * cap) / room)) / d);
        }
        if (p.region == Region::Chest || p.region == Region::Belly)
            v.y = std::max(v.y, -.35 * cap);
        if (p.region == Region::Hip)
            v.y = std::min(v.y, .39 * cap);
        surface = v;
        return surface;
    }
};
} // namespace afterform
