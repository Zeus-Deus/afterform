#include "../Bridge.h"
#include "AFHydroForces.h"
#include "AFReach.h"
#include "AFRingWake.h"
#include "AFSea.h"
#include "AFShoreSource.h"
#include "AFSpray.h"
#include "AFSurfaceTraces.h"
#include "AFWakePatch.h"
#include "AFWater.h"
#include "AFWaterStep.h"
#include <vector>

// A game provider is a read, not a second world clock. The callback fills only its own scratch.
#if defined(__wasm__)
extern "C" __attribute__((import_module("game"), import_name("read"))) int readSurface(double, double, double,
                                                                                     double, double*);
#else
static int readSurface(double, double, double, double, double*) { return 0; }
#endif

namespace
{
using namespace af::hydro;
using af::Point;
Fluid fluid;
Sea sea;
Reach reach;
WakePatch grid;
RingWake rings;
StepOwner owner;
double clockS = 0;
Shallows basin;
ShoreSource shore;
SurfaceTraces traces;
af::Wake pool;
enum Model { Ocean, River, Callback, Terrain };
unsigned model = Ocean, method = 0;
float result[24];
double io[1024], stats[10];
std::vector<float> texture;
struct Still
{
    bool canAdvance(float, Point) const { return true; }
    bool follow(Point) const { return true; }
    void impact(Point, float, float) const {}
    void disturb(const Contact&, float) const {}
    void advance(float, Point) const {}
} off;
Point point(const double* v) { return {float(v[0]), float(v[1]), float(v[2])}; }
Point cm(const double* v) { return {float(100 * v[0]), float(100 * v[1]), float(100 * v[2])}; }
void send(int n, Point v)
{
    result[n] = v.x;
    result[n + 1] = v.y;
    result[n + 2] = v.z;
}
Sample external(double x, double y, double z, double time)
{
    double f[9]{};
    int kind = readSurface(x, y, z, time, f);
    if (kind == 1) return Sample::dry();
    const Point velocity = cm(f + 5);
    if (kind == 2)
    {
        // Subtract in the provider's metre frame before narrowing to native centimetres.
        return Sample::column({float(x * 100), float(y * 100), float(f[0] * 100)}, point(f + 2), velocity,
                              float((f[0] - z) * 100), float(f[1] * 100), float(f[8]));
    }
    if (kind == 3) return Sample::volume(velocity, float(f[1] * 100));
    return {};
}
Sample along(const double* a, const double* b, af::hydro::detail::PathFraction u, double t)
{
    return external(u.between(a[0], b[0]), u.between(a[1], b[1]), u.between(a[2], b[2]), t);
}
Sample base(Point p, double t)
{
    if (model == River) return reach(p, t);
    if (model == Terrain) return shore(p, t);
    return sea(p, t);
}
// Only the solver geometry is in float centimetres. Use the actual path
// fraction, not a reconstruction from a rounded point or native timestamp.
Sample motionAt(const double* v, Point p, af::hydro::detail::PathFraction u, double dt)
{
    const double t = clockS + u * dt;
    return model == Callback ? along(v, v + 3, u, t) : base(p, t);
}
Sample at(double x, double y, double z, double t, bool wake)
{
    const Point p{float(100 * x), float(100 * y), float(100 * z)};
    if (model == Terrain)
    {
        // Resolve half-open boundaries before conversion to the native float frame.
        const auto [i, j] = basin.cellIndex(x, y);
        Sample s = shore.atCell(i, j, p);
        if (s.hasSurface()) s.aeration = traces.at(i, j);
        return s;
    }
    const auto s = model == Callback ? external(x, y, z, t) : base(p, t);
    if (wake && method == 1) return overlay(s, rings, fluid);
    if (wake && method == 2) return overlay(s, grid, fluid);
    return s;
}
} // namespace

AF_EXPORT(input) double* input() { return io; }
AF_EXPORT(setup) int setup(unsigned mode, unsigned wakes, float density, float gravity, float viscosity,
                           float depth, unsigned side, float width, float column, float damping, float foam,
                           float limit)
{
    model = mode;
    method = wakes;
    fluid = {{0, 0, -100 * gravity}, density, viscosity};
    if (!fluid.valid() || model > Callback || method > 2) return 0;
    const Point origin = cm(io);
    const PatchSettings options{side, width * 100, column * 100, damping, foam, limit * 100};
    if (method == 2 && !grid.configure(origin, fluid, options)) return 0;
    if (method == 1 && !rings.configure(origin, fluid, options)) return 0;
    if (model == River)
        return reach.configure(fluid, {cm(io + 6), float(io[9] * 100), float(io[10] * 100)},
                               {cm(io + 11), float(io[14] * 100), float(io[15] * 100)}, io[16]);
    return model == Callback || sea.configure(origin, fluid, depth * 100, cm(io + 3));
}
AF_EXPORT(swell) int swell(float amplitude, float length, float phase)
{
    return sea.addWave(point(io), amplitude * 100, length * 100, phase);
}
AF_EXPORT(timeS) double timeS() { return clockS; }
AF_EXPORT(active) bool active() { return method == 1 ? rings.active() : method == 2 && grid.active(); }
AF_EXPORT(clear) void clear()
{
    owner.reset(grid);
    clockS = 0;
    rings.reset();
}
AF_EXPORT(flow) int flow(double id, double dt, unsigned moves, unsigned hits, float teleport)
{
    if (moves > 64 || hits > 64 || !(id >= 0 && id <= 9007199254740991.)) return 0;
    Motion motion[64];
    Impact impact[64];
    const double* p = io + 6;
    for (unsigned i = 0; i < moves; ++i, p += 8)
        motion[i] = {cm(p), cm(p + 3), float(p[6] * 100), float(p[7] * 100)};
    for (unsigned i = 0; i < hits; ++i, p += 5)
        impact[i] = {cm(p), float(p[3]), float(p[4] * 100)};
    const WaterStep step{std::uint64_t(id), float(dt), cm(io), cm(io + 3), motion, moves, impact, hits, teleport * 100};
    auto path = [&](unsigned index, af::hydro::detail::PathFraction u, Point q, double)
    { return motionAt(io + 6 + 8 * index, q, u, dt); };
    auto tap = [&](unsigned index, Point q, double)
    {
        const double* v = io + 6 + 8 * moves + 5 * index;
        return model == Callback ? external(v[0], v[1], v[2], clockS + dt) : base(q, clockS + dt);
    };
    const bool ok = method == 1 ? owner.advancePaths(rings, step, path, tap)
                  : method == 2 ? owner.advancePaths(grid, step, path, tap)
                                : owner.advancePaths(off, step, path, tap);
    if (ok) clockS += dt;
    return ok;
}
AF_EXPORT(probe) const float* probe(double x, double y, double z, double t, unsigned wake, float radius, float drag)
{
    const auto s = at(x, y, z, t, wake);
    const auto load = radius > 0 ? sphereLoad(s, fluid, 100 * radius, cm(io), cm(io + 3), drag) : Load{};
    result[0] = unsigned(s.domain);
    result[1] = s.inside();
    result[2] = s.surface.z * .01f;
    result[3] = s.depthCm * .01f;
    result[4] = s.immersionCm * .01f;
    result[5] = gaugePa(s, fluid);
    result[6] = s.aeration;
    send(7, s.normal);
    send(10, s.velocity * .01f);
    result[13] = load.immersed;
    result[14] = load.displacedM3;
    send(15, load.forceN);
    send(18, load.torqueNm);
    return result;
}
AF_EXPORT(crossing) const float* crossing(unsigned n)
{
    Point chain[128];
    if (n > 128) return nullptr;
    for (unsigned i = 0; i < n; ++i) chain[i] = cm(io + 3 * i);
    auto segment = [](unsigned index, af::hydro::detail::PathFraction u, Point p, double t)
    {
        const double* v = io + 3 * index;
        return model == Callback ? along(v, v + 3, u, t) : query(base, p, t);
    };
    const auto hit = af::hydro::detail::intersectAlong(segment, chain, n, clockS);
    if (!hit.valid) return nullptr;
    send(0, hit.point * .01f);
    result[3] = hit.segment;
    return result;
}
AF_EXPORT(brush) const float* brush(double rx, double ry, double dt, float limit)
{
    auto read = [&](af::hydro::detail::PathFraction u, Point p, double) { return motionAt(io, p, u, dt); };
    const auto hit = af::hydro::detail::contactAlong(read, cm(io), cm(io + 3), float(rx * 100), float(ry * 100),
                                                      clockS + dt, float(dt), limit * 100);
    if (!hit.active()) return nullptr;
    send(0, hit.point * .01f);
    send(3, hit.relativeCmS * .01f);
    result[6] = hit.radiusXCm * .01f;
    result[7] = hit.radiusYCm * .01f;
    result[8] = hit.coupling;
    return result;
}
AF_EXPORT(field) const float* field(double x, double y, unsigned nx, unsigned ny, double h, unsigned wake)
{
    if (!nx || !ny || nx > 1024 || ny > 1024) return nullptr;
    texture.resize(nx * ny * 4);
    for (unsigned j = 0; j < ny; ++j)
        for (unsigned i = 0; i < nx; ++i)
        {
            float* dst = &texture[4 * (j * nx + i)];
            const auto s = at(x + i * h, y + j * h, 0, clockS, wake);
            dst[0] = s.surface.z * .01f;
            dst[1] = s.normal.x;
            dst[2] = s.normal.y;
            dst[3] = s.hasSurface() ? s.aeration : (s.domain == Domain::Dry ? -1.f : -2.f);
        }
    return texture.data();
}
AF_EXPORT(sheet) const float* sheet(float width, float discharge, float drop, float age)
{
    Sheet waterfall;
    if (!waterfall.configure(fluid, cm(io), cm(io + 3), width * 100, discharge, drop * 100)) return nullptr;
    const auto jet = waterfall.at(age);
    if (!jet.valid) return nullptr;
    send(0, jet.position * .01f);
    send(3, jet.velocity * .01f);
    result[6] = jet.widthCm * .01f;
    result[7] = jet.thicknessCm * .01f;
    result[8] = waterfall.flightSeconds();
    return result;
}
AF_EXPORT(spray) const float* spray(double age, float drag)
{
    const auto s = flight({cm(io), cm(io + 3)}, fluid, age, cm(io + 6), drag);
    if (!s.valid) return nullptr;
    send(0, s.position * .01f);
    send(3, s.velocity * .01f);
    return result;
}

// A separate terrain instance exposes the finite-volume integrator's true (possibly short) step.
AF_EXPORT(terrain) int terrain(int nx, int ny, double cellM, double gravity, int substeps, double bedDrag,
                               float density)
{
    model = Terrain;
    fluid = {{0, 0, -100 * float(gravity)}, density};
    return fluid.valid() && basin.reset({nx, ny, cellM, gravity, substeps, bedDrag}) && shore.bind(basin, {})
           && traces.reset(basin);
}
AF_EXPORT(setCell) int setCell(int i, int j, double bed, double height, double vx, double vy, unsigned wall)
{
    return basin.setCell(i, j, bed, height, vx, vy, wall);
}
AF_EXPORT(getCell) const double* getCell(int i, int j)
{
    const auto s = basin.cell(i, j);
    if (!s.valid) return nullptr;
    stats[0] = s.heightM;
    stats[1] = s.depthM;
    stats[2] = s.vxMS;
    stats[3] = s.vyMS;
    stats[4] = s.bedM;
    stats[5] = s.recentWet01;
    stats[6] = s.solid;
    stats[7] = s.wet;
    stats[8] = traces.at(i, j);
    return stats;
}
AF_EXPORT(emit) int emit(int i, int j, float v) { return traces.emit(i, j, v); }
AF_EXPORT(volume) double volume() { return basin.volumeM3(); }
AF_EXPORT(solve) const double* solve(double dt, unsigned left, double h, double u, double v, unsigned right,
                                    double h2, double u2, double v2, float decay, float onset)
{
    const auto step = basin.advance(dt, {{left != 0, h, u, v}, {right != 0, h2, u2, v2}});
    if (!step.valid) return nullptr;
    traces.step(basin, float(step.advancedS), decay, onset);
    stats[0] = step.advancedS;
    stats[1] = step.boundaryM3;
    stats[2] = step.substeps;
    stats[3] = step.complete;
    return stats;
}
AF_EXPORT(terrainField) const float* terrainField()
{
    const auto cfg = basin.config();
    texture.resize(cfg.nx * cfg.ny * 4);
    for (int j = 0; j < cfg.ny; ++j)
        for (int i = 0; i < cfg.nx; ++i)
        {
            float* dst = &texture[4 * (j * cfg.nx + i)];
            const auto s = basin.cell(i, j);
            dst[0] = float(s.heightM);
            dst[1] = float(s.depthM);
            dst[2] = float(s.recentWet01);
            dst[3] = traces.at(i, j);
        }
    return texture.data();
}

// Legacy local wake used by the original garment/water sample.
AF_EXPORT(disturb) int disturb(float x, float y, float level, float dt)
{
    return pool.displace(cm(io), cm(io + 3), x * 100, y * 100, level * 100, dt);
}
AF_EXPORT(impulse) void impulse(float x, float y, float strength) { pool.impulse({x * 100, y * 100, 0}, strength); }
AF_EXPORT(advancePool) void advancePool(float dt) { pool.advance(dt); }
AF_EXPORT(height) float height(float x, float y) { return pool.sample(x * 100, y * 100) * .01f; }
AF_EXPORT(froth) float froth(float x, float y) { return pool.foamAt(x * 100, y * 100); }
AF_EXPORT(resetPool) void resetPool() { pool = {}; }
