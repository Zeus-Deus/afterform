#pragma once
#include <array>
#include <cmath>
#include <cstddef>
#include <vector>

// Reduced-order volumetric tissue. A finite-element solid is reduced offline to a few vibration
// modes; at run time each mode is one damped oscillator. Because every skin point has its own
// row, a load lands where it touches instead of being summed over a whole region.
// Units: cm, seconds, grams. Everything is expressed in the frame of the supporting bone.
namespace afterform
{
using Triple = std::array<double, 3>;
using Matrix = std::array<double, 9>; // row major

struct ModalBasis
{
    unsigned modes = 0, points = 0;
    std::vector<double> omega;  // rad/s, one per mode
    std::vector<float> shape;   // points * modes * 3, mass normalized displacement
    std::vector<double> linear; // modes * 3, response to a uniform acceleration
    std::vector<double> affine; // modes * 9, response to acceleration that varies as A x
    bool valid() const
    {
        if (!modes || omega.size() != modes || shape.size() != size_t(points) * modes * 3
            || linear.size() != size_t(modes) * 3 || affine.size() != size_t(modes) * 9)
            return false;
        for (double w : omega)
            if (!std::isfinite(w) || w <= 0)
                return false;
        return true;
    }
};

struct ModalBody
{
    const ModalBasis* basis = nullptr;
    std::vector<double> q, speed, force;
    double damping = .16;
    // Displacement in cm at which the tissue is twice as stiff. Keeps large swings bounded.
    double stiffening = 3.2;

    bool bind(const ModalBasis& b)
    {
        if (!b.valid())
            return false;
        basis = &b;
        q.assign(b.modes, 0);
        speed = force = q;
        peak = 0;
        for (size_t i = 0; i < b.shape.size(); i += 3)
            peak = std::fmax(peak, std::hypot(double(b.shape[i]), double(b.shape[i + 1]), double(b.shape[i + 2])));
        return true;
    }
    // Force in dyn on one skin point. Cleared after each step.
    void push(unsigned point, const Triple& f)
    {
        const float* s = &basis->shape[size_t(point) * basis->modes * 3];
        for (unsigned m = 0; m < basis->modes; ++m, s += 3)
            force[m] += s[0] * f[0] + s[1] * f[1] + s[2] * f[2];
    }
    // Apparent acceleration of the frame at x is linear + affine * x.
    void step(double dt, const Triple& linear, const Matrix& affine)
    {
        if (!basis || !(dt > 0 && dt <= .125))
            return;
        double size = 0;
        for (double v : q)
            size += v * v;
        const double strain = std::sqrt(size) * peak / stiffening, stiffen = 1 + strain * strain;
        for (unsigned m = 0; m < basis->modes; ++m)
        {
            double f = force[m];
            for (int k = 0; k < 3; ++k)
                f += basis->linear[m * 3 + k] * linear[k];
            for (int k = 0; k < 9; ++k)
                f += basis->affine[m * 9 + k] * affine[k];
            // Exact for a constant load, so the frame rate does not change the motion.
            const double w = basis->omega[m] * std::sqrt(stiffen), hold = f / (w * w);
            const double decay = damping * w, wd = w * std::sqrt(1 - damping * damping);
            const double e = std::exp(-decay * dt), c = std::cos(wd * dt), s = std::sin(wd * dt);
            const double x = q[m] - hold, v = speed[m];
            q[m] = hold + e * (x * c + (v + decay * x) / wd * s);
            speed[m] = e * (v * c - (decay * v + w * w * x) / wd * s);
            force[m] = 0;
        }
    }
    Triple offset(unsigned point) const
    {
        Triple r{};
        const float* s = &basis->shape[size_t(point) * basis->modes * 3];
        for (unsigned m = 0; m < basis->modes; ++m, s += 3)
            for (int k = 0; k < 3; ++k)
                r[k] += s[k] * q[m];
        return r;
    }

private:
    double peak = 0;
};
} // namespace afterform
