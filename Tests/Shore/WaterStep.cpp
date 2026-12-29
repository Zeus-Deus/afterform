#include <cassert>
#include <cstdio>
#include <cmath>
#if __has_include("AFWaterStep.h")
#include "AFWaterStep.h"
#include "AFWakePatch.h"
#include "AFRingWake.h"
using af::Point;
using namespace af::hydro;
int main()
{
    const Fluid fluid{};
    WakePatch p;
    assert(p.configure({}, {}, {41, 480, 32}));
    StepOwner owner;
    unsigned queries = 0;
    auto project = [&](Point x, double t)
    {
        ++queries;
        return x.y > 95 || t < 0 ? Sample{} : Sample::column({x.x, x.y, 0}, {0, 0, 1}, {80, 0, 0}, -x.z, 100);
    };
    Motion poses[] = {{{}, {}, 12, 12}, {{0, 100, 0}, {1, 100, 0}, 15, 10}};
    const Impact splash{{20, 30, 0}, 1.f, 24};
    WaterStep step{};
    step.id = 1;
    step.dt = 1.f / 60;
    step.transport = {80, 0, 0};
    step.motions = poses;
    step.motionCount = 2;
    step.impacts = &splash;
    step.impactCount = 1;
    // The second sample is unavailable. The first must not have advanced or committed.
    assert(!owner.advance(p, project, step) && queries > 0);
    assert(!p.active() && !p.workSteps() && owner.time() == 0);
    step.motionCount = 1;
    assert(owner.advance(p, project, step));
    auto t = owner.time();
    auto peak = p.peakCm();
    auto n = p.workSteps();
    auto count = queries;
    assert(t > 0 && peak > 0 && p.active() && n > 0);
    assert(!owner.advance(p, project, step) && queries == count && owner.time() == t && p.workSteps() == n);
    step.id = 2;
    step.dt = NAN;
    assert(!owner.advance(p, project, step));
    step.dt = .016f;
    step.motionCount = 65;
    assert(!owner.advance(p, project, step));
    step.motionCount = 1;
    step.follow = {NAN, 0, 0};
    assert(!owner.advance(p, project, step));
    step.follow = {};
    poses[0].current.x = NAN;
    assert(!owner.advance(p, project, step));
    assert(owner.time() == t && p.peakCm() == peak && p.workSteps() == n);
    auto pos = Point{20, 30, 0};
    auto base = query(project, pos, t);
    auto both = overlay(base, p, fluid);
    assert(base.immersionCm == 0 && both.immersionCm > .01f && both.surface.z == both.immersionCm
           && both.aeration > .05f);
    assert(!overlay(Sample::dry(), p, fluid).inside());
    auto volume = overlay(Sample::volume({}, 40), p, fluid);
    assert(!volume.hasSurface() && volume.immersionCm == 40);
    owner.reset(p);
    assert(owner.time() == 0 && !p.active() && !p.workSteps());
    poses[0].current = {};
    step.id = 0;
    assert(owner.advance(p, project, step));
    // A high-precision host samples the original path, never a fraction reconstructed
    // from a rounded timestamp or a rounded centimetre point. Teleports make no reads.
    {
        StepOwner pathOwner;
        WakePatch water;
        const bool bound = water.configure({}, {}, {41, 480, 32});
        assert(bound);
        const Motion moves[] = {{{400, 0, 0}, {}}, {{51, 0, 0}, {59, 0, 20}}};
        WaterStep path{};
        path.id = 7;
        path.dt = 1.f / 60;
        path.motions = moves;
        path.motionCount = 2;
        path.impacts = &splash;
        path.impactCount = 1;
        unsigned reads = 0, impacts = 0;
        bool missing = true;
        auto along = [&](unsigned index, double u, Point q, double time)
        {
            assert(index == 1);
            ++reads;
            if (u == .25 && missing)
                return Sample{};
            return project(q, time);
        };
        auto impact = [&](unsigned index, Point q, double time)
        {
            assert(index == 0);
            ++impacts;
            return project(q, time);
        };
        const bool refused = !pathOwner.advancePaths(water, path, along, impact);
        assert(refused && reads == 3 && impacts == 1 && pathOwner.time() == 0 && !water.active());
        missing = false;
        const bool retried = pathOwner.advancePaths(water, path, along, impact);
        assert(retried && reads == 6 && impacts == 2 && pathOwner.time() == path.dt && water.active());
    }
    // A custom backend may accept any stride. The common contact clock must still reject
    // invalid steps before sampling, following or changing a game-owned object.
    struct Permissive : WakePatch
    {
        bool canAdvance(float, Point) const { return true; }
    };
    Permissive alternate;
    assert(alternate.configure({}, {}, {41, 480, 32}));
    StepOwner other;
    auto trial = step;
    for (float v : {0.f, -.01f, .126f, NAN})
    {
        trial.dt = v;
        assert(!other.advance(alternate, project, trial));
    }
    trial.dt = step.dt;
    trial.transport.x = NAN;
    assert(!other.advance(alternate, project, trial) && other.time() == 0 && !alternate.active());
    assert(other.advance(alternate, project, step));
    // A project callback must not re-enter the same owner between validation and commit.
    const auto full = p.workSteps();
    const double elapsed = owner.time();
    step.id = 1;
    bool tried = false, reentered = false;
    auto callback = [&](Point q, double when)
    {
        if (!tried)
        {
            tried = true;
            auto nested = step;
            nested.id = 2;
            reentered = owner.advance(p, project, nested);
            owner.reset(p);
        }
        return project(q, when);
    };
    assert(owner.advance(p, callback, step) && tried);
    assert(!reentered && p.workSteps() == full * 2 && owner.time() == elapsed + step.dt);
    step.id = 2;
    assert(owner.advance(p, project, step));
    // A positive float can round away on the accumulated double clock. Don't consume the ID
    // or call project code (even preflight) when the step cannot advance simulation time.
    struct Rings : RingWake
    {
        unsigned checks = 0;
        bool canAdvance(float dt, Point current)
        {
            ++checks;
            return RingWake::canAdvance(dt, current);
        }
    } rings;
    assert(rings.configure({}, fluid));
    StepOwner clock;
    WaterStep tick{};
    tick.dt = .125f;
    assert(clock.advance(rings, project, tick));
    tick.id = 1;
    tick.dt = 1.e-18f;
    tick.follow = splash.point;
    tick.impacts = &splash;
    tick.impactCount = 1;
    const unsigned before = queries;
    assert(!clock.advance(rings, project, tick));
    assert(clock.time() == .125 && !rings.active() && rings.centre().sq() == 0);
    assert(queries == before && rings.checks == 1);
    tick.dt = .125f;
    assert(clock.advance(rings, project, tick));
    assert(clock.time() == .25 && rings.active() && queries == before + 1 && rings.checks == 2);
    std::puts("PASS one owner: batch preflight, missing tiles, monotone stamps, nested advance/reset excluded");
}
#else
int main()
{
    std::puts("FAIL no water contact step owner");
    return 1;
}
#endif
