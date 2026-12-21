#include "AFShallows.h"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <limits>

using namespace af::hydro;

static void gridContract()
{
    Shallows sea;
    assert(!sea.sample(0, 0).valid);
    assert(sea.reset({4, 3, .25}));
    assert(sea.config().nx == 4 && sea.config().ny == 3);
    assert(sea.setCell(1, 2, -.5, .25, -2, 1));
    const auto wet = sea.sample(.375, .625);
    assert(wet.valid && wet.wet && !wet.solid && wet.heightM == .25 && wet.bedM == -.5);
    assert(wet.depthM == .75 && wet.vxMS == -2 && wet.vyMS == 1);
    assert(sea.volumeM3() == .75 * .25 * .25);
    assert(sea.setCell(0, 0, 2, 0, 3, 5));
    const auto dry = sea.sample(0, 0);
    assert(dry.valid && !dry.wet && !dry.solid && dry.heightM == 2 && dry.depthM == 0);
    assert(dry.vxMS == 0 && dry.vyMS == 0);
    assert(!sea.cell(-1, 1).valid && !sea.cell(2, 3).valid);
    assert(!sea.sample(-.01, .5).valid && !sea.sample(1, .1).valid && !sea.sample(.1, .75).valid);
    assert(sea.setCell(3, 1, -3, 1, 0, 0, true));
    const auto post = sea.cell(3, 1);
    assert(post.valid && post.solid && !post.wet && post.depthM == 0);
    // Round-off in x / cellM must not steal the final representable point of a cell.
    assert(sea.reset({17, 44, .1}));
    assert(sea.setCell(16, 43, 0, .35));
    const double xmax = 17 * .1, seam = 43 * .1;
    assert(sea.sample(std::nextafter(xmax, 0.), seam).depthM == .35);
    assert(!sea.sample(xmax, seam).valid);
}

static void badInputs()
{
    Shallows sea;
    const double inf = std::numeric_limits<double>::infinity(), nan = std::nan("");
    assert(sea.reset({2, 1, .1}));
    assert(sea.setCell(0, 0, 2, 3));
    assert(!sea.reset({0, 1, 1}) && !sea.reset({513, 400, 1}));
    assert(!sea.reset({2, 2, nan}) && !sea.reset({2, 2, 0}) && !sea.reset({2, 2, 1e30}));
    assert(!sea.setCell(0, 0, 2, inf) && !sea.setCell(0, 0, 1e90, 1));
    assert(!sea.setCell(0, 0, 2, 3, nan) && !sea.setCell(0, 0, 2, 3, 0, -2000));
    assert(!sea.setCell(2, 0, 0, 0));
    assert(!sea.sample(nan, 0).valid && !sea.sample(0, inf).valid && !sea.sample(1e72, 0).valid);
    assert(sea.cell(0, 0).heightM == 3 && sea.config().nx == 2);
    // An underflowed wave speed must not turn a trace film into a NaN flux.
    assert(sea.reset({2, 1, 1, .01}));
    assert(sea.setCell(0, 0, 0, std::numeric_limits<double>::denorm_min()));
    assert(sea.advance(.01).complete && std::isfinite(sea.volumeM3()));
}

static void firstFlux()
{
    // A unit column next to a dry cell. With g=4 the HLL speeds are -2 and +2.
    Shallows channel;
    assert(channel.reset({2, 1, 1, 4}));
    assert(channel.setCell(0, 0, 0, 1));
    const auto step = channel.advance(.05);
    assert(step.valid && step.complete && step.substeps == 1 && step.advancedS == .05);
    const auto a = channel.cell(0, 0), b = channel.cell(1, 0);
    assert(std::abs(a.depthM - .95) < 1e-14 && std::abs(b.depthM - .05) < 1e-14);
    assert(std::abs(a.depthM * a.vxMS - .05) < 1e-14 && std::abs(b.vxMS - 1) < 1e-14);
    assert(a.vyMS == 0 && b.vyMS == 0);
    // The advancing water must also carry its transverse momentum. The centre
    // row sees no transverse gradient and is one face away from either wall.
    assert(channel.reset({2, 3, 1, 4}));
    for (int j = 0; j < 3; ++j)
        assert(channel.setCell(0, j, 0, 1, 0, -.75));
    assert(channel.advance(.05).complete);
    assert(std::abs(channel.cell(1, 1).vyMS + .75) < 1e-14);
}

static void lakeAtRest()
{
    Shallows lake;
    assert(lake.reset({36, 23, .25}));
    const double level = .37;
    for (int j = 0; j < 23; ++j)
        for (int i = 0; i < 36; ++i)
        {
            const double z = .07 * i - .9 + .18 * std::sin(i + j * .3) + (j < 11 ? -.4 : .15);
            assert(lake.setCell(i, j, z, level));
        }
    const double before = lake.volumeM3();
    for (int t = 0; t < 480; ++t)
        assert(lake.advance(1. / 120).complete);
    double error = 0, speed = 0;
    for (int j = 0; j < 23; ++j)
        for (int i = 0; i < 36; ++i)
        {
            const auto c = lake.cell(i, j);
            assert(c.wet == (level - c.bedM >= Shallows::wetThresholdM));
            error = std::max(error, std::abs(c.heightM - std::max(level, c.bedM)));
            speed = std::max(speed, std::hypot(c.vxMS, c.vyMS));
        }
    assert(error < 1e-12 && speed < 1e-11 && std::abs(lake.volumeM3() - before) < 1e-12);
    std::printf("lake at 4 s: elevation error %.3g m, speed %.3g m/s\n", error, speed);
}

static void walls()
{
    // A one-cell-wide solid breakwater and the outer rim must both reflect.
    Shallows flume;
    assert(flume.reset({9, 3, .25}));
    for (int j = 0; j < 3; ++j)
        for (int i = 0; i < 9; ++i)
            assert(flume.setCell(i, j, 0, i < 4 ? .5 : 0, 1, 0, i == 4));
    const double volume = flume.volumeM3();
    double minV = 0;
    for (int t = 0; t < 120; ++t)
    {
        assert(flume.advance(1. / 120).complete);
        assert(!flume.cell(4, 1).wet && flume.cell(5, 1).depthM == 0);
        assert(std::abs(flume.volumeM3() - volume) < 1e-12);
        minV = std::min(minV, flume.cell(2, 1).vxMS);
    }
    assert(minV < -.1);
    assert(flume.reset({1, 1, .25}));
    assert(flume.setCell(0, 0, 0, .5, -1, 2));
    for (int t = 0; t < 60; ++t)
        assert(flume.advance(1. / 120).complete);
    const auto c = flume.cell(0, 0);
    assert(c.depthM == .5 && std::hypot(c.vxMS, c.vyMS) < .001);
    // An unerodible cliff above the waterline must behave like a reflecting wall.
    assert(flume.reset({2, 1, .25}));
    assert(flume.setCell(0, 0, 0, .5, 1));
    assert(flume.setCell(1, 0, 4, .5));
    for (int t = 0; t < 60; ++t)
        assert(flume.advance(1. / 120).complete);
    assert(flume.cell(1, 0).depthM == 0 && std::abs(flume.cell(0, 0).vxMS) < .001);
}

static void explicitClock()
{
    Shallows sea;
    assert(!sea.advance(.01).valid);
    assert(!sea.reset({8, 8, .05, 0}) && !sea.reset({8, 8, .05, 10, 0}));
    assert(!sea.reset({8, 8, .05, 101}) && !sea.reset({8, 8, .05, 10, 65}));
    assert(sea.reset({8, 8, .05, 4, 2}));
    assert(sea.setCell(2, 1, 0, 1, 2, -1));
    const auto pause = sea.advance(0);
    assert(pause.valid && pause.complete && pause.substeps == 0 && pause.advancedS == 0);
    assert(!sea.advance(-.01).valid && !sea.advance(1.01).valid && !sea.advance(std::nan("")).valid);
    assert(sea.cell(2, 1).vxMS == 2);
    const auto partial = sea.advance(.5);
    assert(partial.valid && !partial.complete && partial.substeps == 2);
    assert(partial.advancedS > .003 && partial.advancedS < .01);
    assert(sea.cell(2, 1).depthM < 1);
    assert(sea.reset({1, 1, .05, 4, 8}));
    assert(sea.setCell(0, 0, 0, 1));
    const auto full = sea.advance(.02);
    assert(full.valid && full.complete && full.substeps == 4 && full.advancedS == .02);
    assert(sea.reset({1, 1, .05, 4, 1}));
    assert(sea.advance(1).complete); // dry domain: no wave speed
}

static void runUp()
{
    Shallows sea;
    assert(sea.reset({128, 10, .125}));
    for (int j = 0; j < 10; ++j)
        for (int i = 0; i < 128; ++i)
        {
            const double x = (i + .5) * .125, z = .1 * (x - 9);
            const double d = (x - 5) / .8;
            const double crest = .36 * std::exp(-d * d);
            assert(sea.setCell(i, j, z, crest, 4 * crest));
        }
    const double initial = sea.volumeM3();
    assert(!sea.sample(11, .4).wet && sea.sample(11, .4).recentWet01 == 0);
    double crestDepth = 0, onshore = 0, offshore = 0;
    for (int t = 0; t < 1560; ++t)
    {
        assert(sea.advance(1. / 120).complete);
        const auto p = sea.sample(11, .4);
        assert(p.valid && p.depthM >= 0 && std::abs(p.vyMS) < 1e-10);
        assert(p.recentWet01 >= 0 && p.recentWet01 <= 1);
        if (p.wet)
            assert(p.recentWet01 == 1);
        crestDepth = std::max(crestDepth, p.depthM);
        onshore = std::max(onshore, p.vxMS);
        offshore = std::min(offshore, p.vxMS);
    }
    const auto film = sea.sample(11, .4);
    assert(!film.wet && film.depthM < .001 && film.vxMS == 0);
    assert(film.recentWet01 > 0 && film.recentWet01 < 1);
    assert(crestDepth > .05 && onshore > 1 && offshore < -1);
    for (int i = 0; i < 240; ++i)
        assert(sea.advance(1. / 120).complete);
    assert(std::abs(sea.sample(11, .4).recentWet01 - .5 * film.recentWet01) < 1e-12);
    const double drift = sea.volumeM3() - initial;
    assert(std::abs(drift) < 1e-10);
    std::printf("run-up at x=11 m: peak %.4f m, velocity %+.3f to %+.3f m/s, dV %.3g m3\n", crestDepth, offshore,
                onshore, drift);
}

static void reservoirs()
{
    Shallows channel;
    assert(channel.reset({48, 5, .2}));
    ShallowsDrive drive;
    drive.xMin = {true, .6, 1, 0};
    double input = 0;
    for (int t = 0; t < 100; ++t)
    {
        const auto step = channel.advance(.01, drive);
        assert(step.valid && step.complete);
        input += step.boundaryM3;
    }
    assert(input > .5 && std::abs(input - channel.volumeM3()) < 1e-12);
    assert(channel.sample(1., .5).vxMS > 0);
    drive.xMin.heightM = std::nan("");
    assert(!channel.advance(.01, drive).valid && std::abs(input - channel.volumeM3()) < 1e-12);
    // Equal reservoirs with a negative current form a steady through-flow.
    drive.xMin = drive.xMax = {true, .55, -1.2, 0};
    for (int j = 0; j < 5; ++j)
        for (int i = 0; i < 48; ++i)
            assert(channel.setCell(i, j, -.25, .55, -1.2));
    const auto steady = channel.advance(.1, drive);
    assert(steady.complete && std::abs(steady.boundaryM3) < 1e-12);
    for (int i = 0; i < 48; ++i)
        assert(std::abs(channel.cell(i, 2).vxMS + 1.2) < 1e-12);
    assert(channel.reset({1, 1, .01, 4, 1}));
    drive.xMin = {true, 1, 0, 0};
    drive.xMax = {};
    const auto flood = channel.advance(1, drive);
    assert(!flood.complete && flood.advancedS > 0 && flood.advancedS < .002);
    assert(channel.cell(0, 0).depthM > 0 && channel.cell(0, 0).depthM < 1);
    // The inflow just sent a supercritical wave toward +x. Open the downstream end.
    assert(channel.cell(0, 0).vxMS > std::sqrt(4 * channel.cell(0, 0).depthM));
    drive.xMin = {};
    drive.xMax = {true, 0, 0, 0};
    const double held = channel.volumeM3();
    const auto drain = channel.advance(.001, drive);
    assert(drain.boundaryM3 < 0 && std::abs(held + drain.boundaryM3 - channel.volumeM3()) < 1e-14);
    std::printf("open boundary: %.6f m3 admitted in 1 s\n", input);
}

static void transport2D()
{
    Shallows patch;
    assert(patch.reset({72, 72, .125, 4}));
    for (int j = 28; j < 44; ++j)
        for (int i = 28; i < 44; ++i)
            assert(patch.setCell(i, j, 0, 1, .8, -.4));
    const double volume = patch.volumeM3();
    for (int t = 0; t < 30; ++t)
        assert(patch.advance(1. / 120).complete);
    double x = 0, y = 0, h = 0;
    for (int j = 0; j < 72; ++j)
        for (int i = 0; i < 72; ++i)
        {
            const auto c = patch.cell(i, j);
            assert(c.depthM >= 0 && std::isfinite(c.vxMS) && std::isfinite(c.vyMS));
            x += c.depthM * (i + .5 - 36) * .125;
            y += c.depthM * (j + .5 - 36) * .125;
            h += c.depthM;
        }
    assert(std::abs(volume - patch.volumeM3()) < 1e-12);
    assert(std::abs(x / h - .2) < .002 && std::abs(y / h + .1) < .002);
    std::printf("2D centroid shift: (%+.5f, %+.5f) m\n", x / h, y / h);
}

static void celerity()
{
    // A small right-going perturbation of a 1 m lake travels at sqrt(g h).
    for (double gravity : {4., 9.})
    {
        Shallows strip;
        assert(strip.reset({1, 240, .05, gravity}));
        const double speed = std::sqrt(gravity);
        for (int j = 0; j < 240; ++j)
        {
            const double d = ((j + .5) * .05 - 3) / .5;
            const double eta = .002 * std::exp(-d * d);
            assert(strip.setCell(0, j, -1, eta, 0, speed * eta));
        }
        for (int t = 0; t < 120; ++t)
            assert(strip.advance(1. / 120).complete);
        double peak = 0, station = 0;
        for (int j = 0; j < 240; ++j)
        {
            const auto c = strip.cell(0, j);
            if (c.heightM > peak)
            {
                peak = c.heightM;
                station = (j + .5) * .05;
            }
        }
        assert(peak > .001 && std::abs(station - 3 - speed) < .05);
        std::printf("g=%.0f: crest travelled %.3f m in 1 s (linear %.3f m)\n", gravity, station - 3, speed);
    }
}

static void bottomDrag()
{
    // With no face gradients the only change in the centre is quadratic bed drag.
    Shallows patch;
    ShallowsConfig cfg{3, 3, 2};
    cfg.bedDrag = -.1;
    assert(!patch.reset(cfg));
    cfg.bedDrag = .02;
    assert(patch.reset(cfg));
    for (int j = 0; j < 3; ++j)
        for (int i = 0; i < 3; ++i)
            assert(patch.setCell(i, j, 0, .5, -3, 4));
    const auto step = patch.advance(.05);
    assert(step.complete && step.substeps == 1);
    const auto c = patch.cell(1, 1);
    assert(std::abs(c.depthM - .5) < 1e-14);
    assert(std::abs(c.vxMS + 3 / 1.01) < 1e-14 && std::abs(c.vyMS - 4 / 1.01) < 1e-14);
}

int main()
{
    gridContract();
    badInputs();
    firstFlux();
    lakeAtRest();
    walls();
    explicitClock();
    runUp();
    reservoirs();
    transport2D();
    celerity();
    bottomDrag();
    std::puts("PASS Shallows");
}
