#include <cassert>
#include <cstdio>
#include <cmath>
#if __has_include("AFFabric.h")
#include "AFFabric.h"
using namespace af;
int main()
{
    Node bottom, collar;
    WaterState riverside, air;
    FabricBath bath;
    bath.waterline = 10.f;
    bath.enabled = true;
    for (int k = 0; k < 200; ++k)
    {
        bath.coat(bottom, riverside, 5, 1.f / 120);
        bath.coat(collar, air, 15, 1.f / 120);
    }
    assert(bottom.immersed == 1 && collar.immersed == 0 && bottom.wet > .98f && !collar.wet);
    assert(bottom.mass > 1.7f && collar.mass == 1.f && bottom.adhesion > .8f);
    FabricBath shell = bath;
    shell.kind = Material::Shell;
    auto coating = riverside;
    Node rain;
    for (int k = 0; k < 480; k++)
    {
        shell.coat(rain, coating, 52, 1.f / 120);
        bath.coat(bottom, riverside, 52, 1.f / 120);
    }
    assert(rain.wet < .12f && bottom.wet > .7f && rain.mass < 1.01f);
    auto wet = bottom.wet;
    bath.enabled = false;
    bath.uniform = .28f;
    bath.coat(bottom, riverside, 6, 1.f / 120);
    assert(bottom.wet == .28f && bottom.immersed == 0 && bottom.mass > 1);
    bath.uniform = NAN;
    bath.coat(bottom, riverside, 6, 1.f / 120);
    assert(std::isfinite(bottom.mass + bottom.wet));
    printf("PASS external garment: local waterline, cotton %.3f vs shell %.3f after four seconds out of water, dry "
           "override\n",
           wet, rain.wet);
}
#else
int main()
{
    puts("FAIL no per-node waterline on a portable garment");
    return 1;
}
#endif
