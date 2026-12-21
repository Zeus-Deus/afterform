// One world per Wasm instance. The host owns the sample function, clock and bodies.
#include "AFHydroForces.h"
#include "AFRingWake.h"
#include "AFWakePatch.h"
#include "AFWaterStep.h"

#ifdef __wasm__
#define KEEL_EXPORT(Name) extern "C" __attribute__((export_name(#Name)))
#else
#define KEEL_EXPORT(Name) extern "C"
#endif

namespace
{
using namespace af::hydro;
using af::Point;
static_assert(QueryVersion == 1);
constexpr float Dt = 1.f / 60.f;
constexpr PatchSettings Patch{81, 960, 38, 1.3f, 2.45f, 7};
Fluid water;
WakePatch grid;
RingWake rings;
int method = -1;
} // namespace

KEEL_EXPORT(keelInit) int keelInit(int mode, float density)
{
    if (mode < 0 || mode > 2 || !(density >= 1 && density <= 5000))
        return 0;
    Fluid next;
    next.densityKgM3 = density;
    if (mode == 2 && !grid.configure({}, next, Patch))
        return 0;
    if (mode == 1 && !rings.configure({}, next, Patch))
        return 0;
    if (mode != 2)
        grid = {};
    if (mode != 1)
        rings = {};
    method = mode;
    water = next;
    return 1;
}

KEEL_EXPORT(keelActive) int keelActive()
{
    return (method == 1 && rings.active()) || (method == 2 && grid.active());
}

KEEL_EXPORT(keelClear) void keelClear()
{
    if (method == 1)
        rings.reset();
    if (method == 2)
        grid.reset();
}

KEEL_EXPORT(keelImpact) int keelImpact(float x, float y, float strength, float radiusM = .15f)
{
    if (!(x * x + y * y < 4.8f * 4.8f && std::abs(strength) <= 2 && strength != 0 && radiusM >= .12f
          && radiusM <= 1.f))
        return 0;
    const Point p{x * 100, y * 100, 0};
    if (method == 1)
        return rings.impact(p, strength, radiusM * 100);
    return method == 2 && grid.impact(p, strength, radiusM * 100);
}

KEEL_EXPORT(keelAdvance) int keelAdvance(float vx, float vy)
{
    if (!(std::abs(vx) <= 50 && std::abs(vy) <= 50))
        return 0;
    const Point current{vx * 100, vy * 100, 0};
    if (method == 1)
        return rings.advance(Dt, current);
    return method == 0 || (method == 2 && grid.advance(Dt, current));
}

// The JS facade handles Unknown and Dry before calling the reactor. A query with zero
// radius is read-only. For a sealed volume, level is pressure head, not an altitude.
// Return values are scratch for one call; the facade hands out independent copies.
KEEL_EXPORT(keelLoad)
const float* keelLoad(int kind, double x, double y, double z, double level, double depth, float nx, float ny,
                      float nz, float ux, float uy, float uz, float air, float radius, float vx, float vy, float vz,
                      float rx, float ry, float rz, int wake)
{
    if (method < 0
        || !(std::abs(x) <= 10000 && std::abs(y) <= 10000 && std::abs(z) <= 10000 && std::abs(level) <= 10000
             && (radius == 0 || (radius >= .0001f && radius <= 100)) && (wake == 0 || wake == 1)))
        return nullptr;
    const Point velocity{100 * vx, 100 * vy, 100 * vz}, flow{100 * ux, 100 * uy, 100 * uz};
    const Point arm{100 * rx, 100 * ry, 100 * rz};
    if (!(velocity.sq() <= 1.e14f && arm.sq() <= 1.e14f))
        return nullptr;
    Sample s;
    if (kind == 2 && nz > 0 && depth >= .0001 && depth <= 10000)
    {
        s = Sample::column({float(100 * x), float(100 * y), float(100 * level)}, {nx, ny, nz}, flow,
                           float((level - z) * 100), float(depth * 100), air);
        if (wake && method == 1)
            s = overlay(s, rings, water);
        if (wake && method == 2)
            s = overlay(s, grid, water);
    }
    else if (kind == 3 && level >= 0)
        s = Sample::volume(flow, float(level * 100));
    if (!s.valid())
        return nullptr;
    const Load f = radius == 0 ? Load{} : sphereLoad(s, water, 100 * radius, velocity, arm);
    static float data[21];
    data[0] = float(s.domain);
    data[1] = float(s.inside());
    data[2] = s.surface.z * .01f;
    data[3] = s.depthCm * .01f;
    data[4] = s.immersionCm * .01f;
    data[5] = gaugePa(s, water);
    data[6] = s.normal.x;
    data[7] = s.normal.y;
    data[8] = s.normal.z;
    data[9] = s.velocity.x * .01f;
    data[10] = s.velocity.y * .01f;
    data[11] = s.velocity.z * .01f;
    data[12] = f.immersed;
    data[13] = f.displacedM3;
    data[14] = f.forceN.x;
    data[15] = f.forceN.y;
    data[16] = f.forceN.z;
    data[17] = s.aeration;
    data[18] = f.torqueNm.x;
    data[19] = f.torqueNm.y;
    data[20] = f.torqueNm.z;
    return data;
}
