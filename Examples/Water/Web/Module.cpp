// Single-station binding for the example. Not a game engine or an Unreal export.
#include "Shoal.h"
#if defined(__wasm__)
#define AF_EXPORT(Name) extern "C" __attribute__((export_name(#Name)))
#else
#include <cstdio>
#define AF_EXPORT(Name) extern "C"
#endif

namespace
{
station::Shoal pool;
constexpr auto maxColumns = station::Shoal::columns(station::Profile::High);
constexpr auto maxCells = maxColumns * maxColumns / 2;
station::Pixel output[maxCells];
std::unique_ptr<float[]> survey;
int surveyWidth = 0;
static_assert(sizeof(station::Pixel) == sizeof(float) * 4 && sizeof(af::hydro::WakeCell) == sizeof(float) * 3);
} // namespace
AF_EXPORT(start) int start(unsigned profile, unsigned sea)
{
    return pool.reset(station::Profile(profile), station::Scenario(sea));
}
// A separate entry point keeps the old two-argument demo ABI (which includes the buoy).
AF_EXPORT(columns) int columns(unsigned profile)
{
    return station::Shoal::columns(station::Profile(profile));
}

// Only a custom survey needs scratch. Each cell has two floats: bed metres and a solid flag.
AF_EXPORT(gameBed) float* gameBed(unsigned profile)
{
    const int n = columns(profile);
    surveyWidth = n;
    survey.reset(n ? new (std::nothrow) float[n * n]{} : nullptr);
    return survey.get();
}

AF_EXPORT(gameStart) int gameStart(unsigned profile, unsigned sea, unsigned marker, unsigned custom)
{
    const auto detail = station::Profile(profile);
    const auto mode = station::Scenario(sea);
    if (marker > 1 || custom > 1 || !columns(profile) || mode > station::Scenario::Coast)
        return 0;
    if (!custom)
        return pool.reset(detail, mode, marker != 0);
    const int n = columns(profile);
    if (!survey || n != surveyWidth)
        return 0;
    auto input = std::move(survey);
    const auto read = [&](double x, double y, double)
    {
        // resetOn supplies cell centres, not the faces at the edge of the domain.
        const int i = int((x + 4.8) * n / 19.2), j = int((y + 4.8) * n / 19.2);
        const int offset = 2 * (j * n + i);
        return station::BedCell{input[offset], input[offset + 1] != 0};
    };
    return pool.resetOn(detail, mode, marker != 0, read)
           && (!marker || pool.water(station::Shoal::MarkerX, station::Shoal::MarkerY).hasSurface());
}

// Private scratch, overwritten by the next probe on this instance. Runtime.js copies the result.
// Local metres and m/s in both directions. Keep JS x,y as doubles through cell selection.
// Zero radius is a query without a force calculation.
AF_EXPORT(probe)
const float* probe(double x, double y, float z, float radius, float vx, float vy, float vz, unsigned withWake)
{
    using namespace af::hydro;
    static_assert(QueryVersion == 1);
    static float data[18];
    const af::Point velocity{vx * 100, vy * 100, vz * 100};
    if (!std::isfinite(x) || !std::isfinite(y) || !(std::abs(z) <= 1.e5f) || !(velocity.sq() <= 1.e14f)
        || !(radius == 0 || (radius >= .00001f && radius <= 1000.f)) || withWake > 1)
        return nullptr;
    auto s = pool.water(x, y);
    if (s.hasSurface())
    {
        // Sample at the local datum to retain precision above and below the waterline.
        s.immersionCm -= z * 100;
        if (withWake)
            s = overlay(s, pool.patch(), {});
    }
    // .00001 metres is exactly the supported lower bound but rounds down in binary32.
    const float radiusCm = std::max(.001f, radius * 100);
    const Load f = radius == 0 ? Load{} : sphereLoad(s, {}, radiusCm, velocity, {});
    data[0] = s.hasSurface() ? 2 : s.known() ? 1 : 0;
    data[1] = float(s.inside());
    data[2] = s.surface.z * .01f;
    data[3] = s.depthCm * .01f;
    data[4] = s.immersionCm * .01f;
    data[5] = gaugePa(s, {});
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
    return data;
}

AF_EXPORT(step) int step(unsigned count)
{
    if (count == 0 || count > 120)
        return 0;
    for (unsigned left = count; left > 0; --left)
        if (!pool.tick(left))
            return 0;
    return 1;
}
AF_EXPORT(splash) int splash(double x, double y, float strength)
{
    return pool.splash(x, y, strength);
}
AF_EXPORT(drag) int drag(double x, double y)
{
    return pool.drag(x, y);
}
AF_EXPORT(lift) void lift()
{
    pool.endDrag();
}
AF_EXPORT(seconds) double seconds()
{
    return pool.elapsed();
}
AF_EXPORT(front) double front()
{
    return pool.frontFaceM();
}
AF_EXPORT(buoy) float buoy()
{
    return pool.markerZ();
}
AF_EXPORT(peak) float peak()
{
    return pool.patch().peakCm();
}
AF_EXPORT(width) int width()
{
    return pool.nx();
}
AF_EXPORT(height) int height()
{
    return pool.ny();
}
AF_EXPORT(side) int side()
{
    return int(pool.patch().side());
}
AF_EXPORT(ripples) const af::hydro::WakeCell* ripples()
{
    return pool.patch().data();
}
AF_EXPORT(pixels) const station::Pixel* pixels()
{
    return pool.frame(output, maxCells) ? output : nullptr;
}

#if !defined(__wasm__)
// Native trace: identical public calls to the browser. Sums exercise every published water cell.
int main()
{
    std::printf("[");
    for (unsigned p = 0; p < 3; ++p)
    {
        if (!start(p, 1))
            return 1;
        for (int i = 0; i < 60; ++i)
        {
            if (i == 17 && !splash(.5f, 0, 1.2f))
                return 2;
            if (i >= 30 && i < 41 && !drag(.4 + .125 * (i - 30), -.85))
                return 5;
            if (i == 41)
                lift();
            if (!step(10))
                return 3;
            const auto* field = pixels();
            if (!field)
                return 4;
            double air = 0, mass = 0;
            for (int j = 0; j < width() * height(); ++j)
            {
                air += field[j].air;
                mass += field[j].depthM;
            }
            std::printf("%s[%u,%.13g,%.13g,%.13g,%.13g,%.13g,%.13g]", (i || p) ? "," : "", p, seconds(), front(),
                        buoy(), peak(), air, mass);
        }
    }
    std::puts("]");
}
#endif
