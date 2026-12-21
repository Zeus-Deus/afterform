// Position arrives in world centimetres as doubles. Test rebase, optionality and conservation.
#include "MillChannel.h"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <limits>

int main()
{
    using namespace mill;
    using af::hydro::Domain;
    const WorldPoint a{1000000000., -2000000000., 500000000.};
    const WorldPoint b{a.x, a.y + 1000., a.z - 10.};
    Channel channel;
    const auto nan = std::numeric_limits<double>::quiet_NaN();
    assert(!channel.read(a, 0).known());
    assert(!channel.configure(a, a, 200, 100, 60, 40, 1.2f));
    assert(!channel.configure(a, b, 0, 100, 60, 40, 1.2f));
    assert(!channel.configure(a, {nan, 1, 0}, 200, 100, 60, 40, 1.2f));
    assert(channel.configure(a, b, 200, 100, 60, 40, 1.2f));
    const WorldPoint p{a.x, a.y + 500., a.z - 11.};
    const auto mid = channel.read(p, 0);
    assert(mid.inside() && mid.depthCm == 50 && mid.immersionCm == 6);
    assert(mid.normal.y > 0 && mid.velocity.y > 0 && std::abs(mid.velocity.dot(mid.normal)) < .001f);
    assert(!channel.read(p, nan).known());
    assert(!channel.read({nan, p.y, p.z}, .1).known());
    assert(!channel.read({p.x, p.y - 502, p.z}, 0).known());
    assert(!channel.read({p.x, p.y + 502, p.z}, 0).known());
    assert(channel.read({p.x + 150, p.y, p.z}, 0).domain == Domain::Dry);
    assert(!channel.read({p.x, p.y, a.z - 64}, 0).inside());
    assert(channel.read({p.x, p.y, a.z + 75}, 0).hasSurface());
    assert(channel.read({p.x, p.y, a.z + 75}, 0).immersionCm == -80);
    for (double y : {a.y, p.y, b.y})
    {
        double q = 0;
        for (int i = -200; i < 200; ++i)
        {
            auto s = channel.read({a.x + i + .5, y, p.z}, 3.5);
            if (s.hasSurface())
                q += s.velocity.y * s.depthCm * 1.e-6;
        }
        assert(std::abs(q - 1.2) < 1.e-5);
    }
    assert(!channel.configure(b, b, 200, 100, 60, 40, 1.2f)); // bad replacement preserves the existing source
    assert(channel.read(p, 123).velocity.y == mid.velocity.y);
    assert(channel.configure(a, b, 200, 100, 60, 40, -1.2f));
    assert(channel.read(p, 0).velocity.y == -mid.velocity.y);
    assert(!channel.configure({1.e60, 0, 0}, {0, 0, 0}, 30, 30, 50, 50, 1.f));
    assert(!channel.read({1.e60, 0, 0}, 0).known());
    assert(channel.read(p, 0).velocity.y == -mid.velocity.y);
    std::printf("CHANNEL PASS three sections, rebase, dry bank, invalid replacement, signed flow +/-%.3f cm/s\n",
                mid.velocity.y);
}
