// Independent solid-body checks in local SI with the actual game reactor entry points.
#include "Probe.cpp"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <limits>

int main()
{
    const auto test = [](int kind, float head, float z, float radius, float speed = 0, bool wakes = false)
    {
        return keelLoad(kind, .23f, -.3f, z, head, 2, 0, 0, 1, .7f, 0, 0, 0, radius, speed, 0, 0, .5f, .4f, -.2f,
                        int(wakes));
    };
    assert(!test(2, 0, 0, .2f));
    assert(!keelInit(3, 1000) && !keelInit(0, -1) && keelInit(0, 1000));
    assert(!keelImpact(0, 0, 1.2f) && !keelActive());
    const auto x = test(2, 0, 0, .2f, .7f);
    assert(x && x[0] == 2 && !x[1] && x[2] == 0 && x[3] == 2 && x[4] == 0);
    const double up = 1000 * 9.80665 * (4. / 3.) * std::acos(-1.) * .008;
    assert(std::abs(x[12] - .5f) < 1.e-6f && x[14] == 0 && std::abs(x[16] - up * .5) < .001);
    assert(std::abs(x[18] - .4 * up * .5) < .001 && std::abs(x[19] + .5 * up * .5) < .001);
    const auto y = test(2, 0, -2, .2f);
    assert(y[1] && std::abs(y[12] - .5f) < 1.e-6f && y[14] > 7 && std::abs(y[5] - 19613.3) < .005);
    assert(test(2, 0, -2.35f, .2f)[12] == 0 && test(2, 0, .21f, .2f)[12] == 0);
    const auto v = test(3, .25f, .75f, .2f);
    assert(v && v[0] == 3 && v[1] && v[12] == 1 && std::abs(v[5] - 2451.6625) < .001);
    assert(!test(3, -1, 0, .2f) && !test(2, NAN, 0, .2f) && !test(0, 0, 0, .2f));
    assert(!test(2, 0, 0, -1.f) && !test(2, 0, INFINITY, .1f));
    for (int mode : {1, 2})
    {
        assert(keelInit(mode, 1000) && !keelActive());
        assert(!keelImpact(NAN, 0, .8f) && !keelAdvance(NAN, .2f));
        assert(keelImpact(0, 0, 1.8f) && keelActive());
        float m = 0;
        for (int i = 0; i < 180; ++i)
        {
            assert(keelAdvance(0, 0));
            m = std::max(m, std::abs(test(2, 0, .02f, .13f, 0, true)[2]));
            assert(test(2, 0, .02f, .13f)[2] == 0);
        }
        assert(m > .0001f && m < .1f);
        assert(keelInit(0, 1000) && !keelActive());
        std::printf("mode %d, peak %.9fm\n", mode, m);
    }
    std::puts("PASS Keel reactor");
}
