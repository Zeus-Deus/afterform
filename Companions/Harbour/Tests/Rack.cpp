// A provider can accept a fixed-step input once. Refusing another step must not change its outputs.
#include "DockExposure.h"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <limits>

int main()
{
    dock::Exposure state;
    constexpr float dt = 1.f / 60.f;
    const float nan = std::numeric_limits<float>::quiet_NaN();
    const float inf = std::numeric_limits<float>::infinity();
    assert(state.lastId() == -1 && !state.canAdvance(dt));
    assert(!state.queue(-1, .2f, 0) && !state.queue(0, -.2f, 0));
    assert(!state.queue(0, 1.1f, 0) && !state.queue(0, .4f, -1));
    assert(!state.queue(0, nan, 0) && !state.queue(0, .4f, inf));
    assert(!state.queue(0, inf, 0) && !state.queue(0, 0.f, nan));
    assert(state.queue(0, 1, 0));
    assert(!state.queue(1, .1f, 0)); // An uncommitted observation cannot be silently replaced.
    for (float val : {0.f, -.01f, nan, inf, .126f})
    {
        assert(!state.canAdvance(val));
        state.commit(val);
        assert(state.lastId() == -1 && state.cotton() == 0.f && state.canAdvance(dt));
    }
    state.cancel();
    assert(!state.canAdvance(dt));
    for (int i = 0; i < 120; ++i)
    {
        assert(state.queue(i, 1, 0));
        assert(state.canAdvance(dt) && state.canAdvance(dt));
        state.commit(dt);
        const float wet = state.cotton();
        assert(state.lastId() == i && !state.queue(i, .75f, 0) && !state.canAdvance(dt));
        state.commit(dt);
        assert(state.cotton() == wet);
    }
    assert(state.cotton() > .99f && state.shell() > .99f);
    assert(state.cottonLoad() > 1.77f && state.shellLoad() < 1.09f);
    dock::Exposure sheltered = state;
    for (int i = 120; i < 300; ++i)
    {
        assert(state.queue(i, 0, 200) && sheltered.queue(i, 0, 0));
        state.commit(dt);
        sheltered.commit(dt);
    }
    // Closed-form dry-down after 2 seconds in water, 3 seconds in the wind.
    const double canvas = (1 - std::exp(-2 * 5.4)) * std::exp(-3 * .058 * 1.5);
    const double shell = (1 - std::exp(-2 * 3.8)) * std::exp(-3 * .68 * 1.5);
    assert(std::abs(state.cotton() - canvas) < 2.e-5 && std::abs(state.shell() - shell) < 2.e-5);
    assert(state.cotton() < sheltered.cotton() && state.shell() < sheltered.shell());
    assert(state.cottonLoad() > state.shellLoad());
    std::printf("RACK PASS once-only samples, rejected batch retry, wet/dry, wind. Canvas %.6f shell %.6f\n",
                state.cotton(), state.shell());
    state = {};
    assert(state.lastId() == -1 && state.cotton() == 0 && state.shellLoad() == 1 && state.queue(0, 0, 0));
}
