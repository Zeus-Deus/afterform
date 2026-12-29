// One character per module instance. API coordinates are +X forward, +Y right, +Z up.
#include "../Bridge.h"
#include "AfterformNeural.h"
#include "AfterformFold.h"
#include "AfterformLoad.h"
#include "AfterformContact.h"
#include "AFPressure.h"
#include <optional>

namespace
{
using namespace afterform;
// The tissue headers use lateral, forward, up bind axes, in centimetres.
Vec swapAxes(Vec v)
{
    return {v.y, v.x, v.z};
}
Vec cross(Vec a, Vec b)
{
    return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}
struct Rotation
{
    Vec xyz;
    double w;
    Vec unrotate(Vec v) const
    {
        const Vec t = cross(xyz, v) * 2.;
        return v - t * w + cross(xyz, t);
    }
};

// Port of the component's sample tracking and load composition, without engine types.
struct Binding
{
    Model spring;
    NeuralModel learned;
    RegionLoad loads;
    Sway sway;
    Fold fold;
    bool lastNeural = true;
    Vec previous, velocity, accel, delta;
    int frames = 0;
    double lastDt = 0.;
    double out[11]{};

    bool track(double dt, Vec position)
    {
        const Vec shift = position - previous;
        if (frames && shift.length() > std::max(45., dt * 2100.))
        {
            // A discontinuity starts a fresh two-sample warmup, without consuming queued loads.
            frames = 0;
            accel = delta = {};
            spring.reset();
            learned.reset();
            sway.reset();
            fold.reset();
        }
        const Vec v = shift * (1. / dt);
        const bool ready = frames >= 2;
        if (ready)
        {
            const Vec a = ((v - velocity) * (2. / (dt + lastDt))).clampLength(4700.);
            accel = accel + (a - accel) * (1. - std::exp(-54. * dt));
        }
        velocity = v;
        previous = position;
        lastDt = dt;
        frames = std::min(frames + 1, 3);
        return ready;
    }
    void advance(double dt, const Params& p, bool neural, double heavy, Rotation orientation, Vec external)
    {
        if (neural != lastNeural)
        {
            learned.reset();
            spring.reset();
            lastNeural = neural;
        }
        const Vec gravity{0., 0., -980.665};
        const Vec load = loads.consume(dt);
        const Vec input = swapAxes(orientation.unrotate(gravity - accel + load) - gravity + external);
        delta = neural ? learned.step(dt, input, p) : spring.step(dt, input, p);
        if (heavy > 0.)
        {
            const Vec motion = swapAxes(orientation.unrotate(load - accel) + external);
            delta = hang(delta + sway.step(dt, motion, p) * heavy, heavy);
        }
    }
    const double* output(double weight, double span)
    {
        const Vec d = swapAxes(delta * weight).clampLength(span);
        out[0] = d.x * .01;
        out[1] = d.y * .01;
        out[2] = d.z * .01;
        out[3] = std::clamp(d.x / span, -1., 1.);
        out[4] = std::clamp(d.y / span, -1., 1.);
        out[5] = std::clamp(d.z / span, -1., 1.);
        const double amount = std::min(1., weight);
        out[6] = amount * std::clamp(fold.crease, -1.2, 1.2);
        out[7] = amount * std::clamp(fold.stretch, -.2, 1.2);
        out[8] = accel.x * .01;
        out[9] = accel.y * .01;
        out[10] = accel.z * .01;
        return out;
    }
};
constexpr unsigned capacity = 128;
// Avoid embedding 128 copies of the default material in the WASM data segment.
std::optional<Binding> states[capacity];
Binding& ensureBinding(unsigned index)
{
    auto& slot = states[index];
    return slot ? *slot : slot.emplace();
}
} // namespace

AF_EXPORT(clearRegion) void clearRegion(unsigned index, int loadsOnly)
{
    if (index >= capacity)
        return;
    if (!loadsOnly)
        states[index].reset();
    else if (states[index])
        states[index]->loads.clear();
}
AF_EXPORT(regionLoad) void regionLoad(unsigned index, int hold, double x, double y, double z)
{
    if (index >= capacity)
        return;
    const Vec drive = Vec{x, y, z} * 100.;
    auto& loads = ensureBinding(index).loads;
    if (hold)
        loads.pressure(drive);
    else
        loads.impulse(drive);
}
AF_EXPORT(advance)
const double* advance(unsigned index, double dt, int region, double span, double weight, int neural, double size,
                      double firmness, double damping, double support, double heavy, double share, double ax,
                      double ay, double az, double qx, double qy, double qz, double qw, int tracked, double x,
                      double y, double z, double tx, double ty, double tz, double lx, double ly, double lz)
{
    if (index >= capacity || region < 0 || region > 4 || !(dt >= 1.e-6 && dt <= .125) || !(span > 0.))
        return nullptr;
    auto& state = ensureBinding(index);
    const Params params{size, firmness, damping, support, Region(region)};
    bool ready = true;
    if (tracked)
    {
        Vec anchor = Vec{x, y, z} * 100.;
        if (tracked == 2)
            anchor = carry(anchor, Vec{tx, ty, tz} * 100., share);
        ready = state.track(dt, anchor);
    }
    else
    {
        // Direct acceleration mode: no positions to differentiate and no warmup.
        state.frames = 0;
        state.accel = {};
    }
    const Vec limb{lx, ly, lz};
    if (limb.length() > 0.)
        state.fold.step(dt, swapAxes(limb), params);
    if (ready)
    {
        Vec external = Vec{ax, ay, az} * 100.;
        if (tracked)
            external = external.clampLength(3600.);
        state.advance(dt, params, neural != 0, heavy, {{qx, qy, qz}, qw}, external);
    }
    return state.output(weight, span * 100.);
}

namespace
{
LocalContact surfaces[capacity];
} // namespace

AF_EXPORT(clearContact) void clearContact(unsigned index)
{
    if (index < capacity)
        surfaces[index].reset();
}
AF_EXPORT(contact)
const double* contact(unsigned index, double dt, int mode, double age, int held, int restart, double nx, double ny,
                      double nz, double rx, double ry, double rz, double gx, double gy, double gz, double force,
                      double mobility, double firmness, double damping, double support, double grip)
{
    if (index >= capacity || mode < LocalContact::Orbit || mode > LocalContact::Punch
        || !(dt >= 1.e-6 && dt <= .125))
        return nullptr;
    auto& point = surfaces[index];
    if (restart)
        point.reset();
    point.step(dt, mode, age, held != 0, {nx, ny, nz}, {rx, ry, rz}, Vec{gx, gy, gz} * 100., force, mobility,
               firmness, damping, support, grip * 100.);
    static double out[10];
    int i = 0;
    for (Vec v : {point.displacement, point.velocity, point.drive})
    {
        out[i++] = v.x * .01;
        out[i++] = v.y * .01;
        out[i++] = v.z * .01;
    }
    out[9] = LocalContact::duration(mode);
    return out;
}

// Shared scratch for generated and tracked capsules, in native cm. The pressure field
// uses bounded batches; the native Hand and its 32-shape limit are the same in both paths.
namespace
{
constexpr unsigned batch = 4096;
float fingers[32 * 8];     // a, b, radius, region
float vertices[batch * 6]; // position, normal, interleaved on input; packed offsets on output
af::Point readPoint(const float* p)
{
    return {p[0], p[1], p[2]};
}
} // namespace

AF_EXPORT(fingerBuffer) float* fingerBuffer()
{
    return fingers;
}
AF_EXPORT(vertexBuffer) float* vertexBuffer()
{
    return vertices;
}
AF_EXPORT(fan)
const float* fan(float x, float y, float z, float nx, float ny, float nz, float ax, float ay, float az, float open)
{
    af::Hand hand;
    hand.fan({x, y, z}, {nx, ny, nz}, {ax, ay, az}, open);
    float* dest = fingers;
    for (const auto& tip : hand.tips)
    {
        for (af::Point p : {tip.a, tip.b})
        {
            *dest++ = p.x;
            *dest++ = p.y;
            *dest++ = p.z;
        }
        *dest++ = tip.radius;
        *dest++ = float(tip.region);
    }
    return fingers;
}
AF_EXPORT(pressureBatch) const float* pressureBatch(unsigned count, unsigned n, float depth)
{
    if (count > 32 || n > batch)
        return nullptr;
    af::Hand hand;
    for (unsigned i = 0; i < count; ++i)
    {
        const float* f = fingers + 8 * i;
        if (!(f[7] >= -1.f && f[7] <= 16777215.f && std::trunc(f[7]) == f[7])
            || !hand.tips.add({readPoint(f), readPoint(f + 3), f[6], int(f[7])}))
            return nullptr;
    }
    for (unsigned i = 0; i < n; ++i)
    {
        const float* v = vertices + 6 * i;
        const auto d = hand.sample(readPoint(v), readPoint(v + 3).unit({}), depth);
        vertices[3 * i] = d.x / 100.f;
        vertices[3 * i + 1] = d.y / 100.f;
        vertices[3 * i + 2] = d.z / 100.f;
    }
    return vertices;
}
AF_EXPORT(kernel) float kernel(float distance, float radius)
{
    return af::pressureKernel(distance * distance, radius);
}
