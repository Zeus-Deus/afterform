// Single-thread active-step microbench. Not renderer FPS. No hardware-dependent budget assertions.
#include "AFSea.h"
#include "AFRingWake.h"
#include "AFWakePatch.h"
#include "AFShallows.h"
#include <array>
#include <chrono>
#include <cstdio>
#include <cstdlib>

using namespace af::hydro;
using af::Point;
constexpr float Dt = 1.f / 60;

template <class Work> void measure(const char* label, std::size_t buffers, Work work)
{
    using Clock = std::chrono::steady_clock;
    std::array<double, 720> times{};
    double response = 0;
    for (int i = 0; i < 120; ++i)
        work(i);
    for (unsigned i = 0; i < times.size(); ++i)
    {
        const auto start = Clock::now();
        response += work(120 + i);
        times[i] = std::chrono::duration<double, std::micro>(Clock::now() - start).count();
    }
    std::sort(times.begin(), times.end());
    std::printf("%s,%zu,%.4f,%.4f,%.4f,%zu,%.5f\n", label, times.size(), times[times.size() / 2],
                times[(times.size() * 95 - 1) / 100], times.back(), buffers, response);
}

template <class Wake> void wake(const char* label, unsigned side)
{
    Wake w;
    if (!w.configure({}, {}, {side, 480, 32}))
        std::abort();
    std::size_t bytes = 0;
    if constexpr (requires { w.capacityBytes(); })
        bytes = w.capacityBytes();
    measure(label, bytes,
            [&](int i)
            {
                const Point p{55 * std::sin(.041f * i), 70 * std::cos(.027f * i), 0};
                if (!w.follow(p) || !w.disturb({p, {100, 50, 0}, 12, 12, 1}, Dt) || !w.advance(Dt, {35, 14, 0}))
                    std::abort();
                float value = 0;
                for (int j = 0; j < 16; ++j)
                {
                    auto s = w.read(p + Point{float(j - 8) * 3, 0, 0});
                    value += std::abs(s.heightCm) + s.foam;
                }
                return value;
            });
}

void shore(const char* label, int nx, int ny)
{
    Shallows patch;
    if (!patch.reset({nx, ny, 14. / nx, 9.80665, 16, .008}))
        std::abort();
    for (int j = 0; j < ny; ++j)
        for (int i = 0; i < nx; ++i)
            if (!patch.setCell(i, j, .085 * (14. * (i + .5) / nx - 11) + .04 * std::sin(j * .45), 0, 0, 0,
                               (i - nx / 2) * (i - nx / 2) + (j - ny / 2) * (j - ny / 2) < 9))
                std::abort();
    measure(label, patch.capacityBytes(),
            [&](int tick)
            {
                const double head = .17 * std::sin(tick * .033);
                const auto step = patch.advance(Dt, {{true, head, head * 3, 0}, {}});
                if (!step.complete)
                    std::abort();
                return std::abs(patch.cell(nx / 3, ny / 2).heightM);
            });
}

// Exact same sixteen ambient queries with no wake backend, a sleeping grid or empty analytic rings.
// Compare these three rows to each other. The moving-contact runs above do different work.
template <class Backend> void ambient(const char* label, Backend* backend, std::size_t bytes)
{
    Sea ocean;
    if (!ocean.configure({}, {}, 380, {21, 1, 0}) || !ocean.addWave({1, .4f, 0}, 2, 850, .6f))
        std::abort();
    measure(label, bytes,
            [&](int tick)
            {
                if (backend && (!backend->advance(Dt, {21, 1, 0}) || backend->active()))
                    std::abort();
                double value = 0;
                for (int i = 0; i < 16; ++i)
                {
                    const Point p{float(i - 8) * 6, 14, -30};
                    const auto ambient = query(ocean, p, tick / 60.);
                    value += std::abs(ambient.velocity.x) + ambient.immersionCm
                             + (backend ? backend->read(p).heightCm : 0.f);
                }
                return value;
            });
}

int main()
{
    std::puts("case,measured,median_us,p95_us,max_us,buffer_bytes,response");
    WakePatch grid;
    RingWake rings;
    if (!grid.configure({}, {}, {81, 480, 32}) || !rings.configure({}, {}, {81, 480, 32}))
        std::abort();
    ambient<WakePatch>("base_only16", nullptr, 0);
    ambient("grid81_sleep16", &grid, grid.capacityBytes());
    ambient("rings_sleep16", &rings, 0);
    if (grid.workSteps() != 0)
        std::abort();
    wake<RingWake>("ring16", 81);
    wake<WakePatch>("grid41", 41);
    wake<WakePatch>("grid81", 81);
    wake<WakePatch>("grid161", 161);
    Sea ocean;
    if (!ocean.configure({}, {}, 380, {21, 1, 0}))
        std::abort();
    for (int i = 0; i < 8; ++i)
        if (!ocean.addWave({std::cos(.7f * i), std::sin(.7f * i), 0}, 3.f / (1 + i), 900.f / (1 + i), .42f * i))
            std::abort();
    measure("waves1024", 0,
            [&](int tick)
            {
                double value = 0;
                for (int i = 0; i < 1024; ++i)
                {
                    const auto s = query(ocean, {12.f * (i % 32), 12.f * (i / 32), -10}, tick / 60.);
                    value += std::abs(s.velocity.x) + std::abs(s.immersionCm) + s.normal.z;
                }
                return value;
            });
    shore("shallow64x24", 64, 24);
    shore("shallow128x48", 128, 48);
}
