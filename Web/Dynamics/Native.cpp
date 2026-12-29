// Ground the browser trace against the shipped portable headers as well as the bridge.
#include "Module.cpp"
#include <cstdio>

namespace
{
constexpr double dt = 1. / 120.;
bool near(double a, double b)
{
    return std::abs(a - b) < 1.e-10;
}

const double* tissue(unsigned index, double seconds, Region kind, bool learned, double heavy, Vec input = {},
                     Vec limb = {}, bool track = false, double y = 0.)
{
    return advance(index, seconds, int(kind), .04, 1., learned, .5, .5, .42, .22, heavy, .35, input.x, input.y,
                   input.z, 0, 0, 0, 1, track, 0, y, 0, 0, 0, 0, limb.x, limb.y, limb.z);
}
bool checkAxes()
{
    // Asymmetric inputs catch swapped axes and sign errors for every material class.
    for (Region region : {Region::Chest, Region::Hip, Region::Leg, Region::Arm, Region::Belly})
    {
        const Params p{.5, .5, .42, .22, region};
        Model spring;
        NeuralModel neural;
        clearRegion(0, 0);
        for (int k = 0; k < 120; ++k)
        {
            bool learned = k < 60;
            const Vec a{4., -12., 3.};
            const Vec expected =
                learned ? neural.step(dt, {-1200., 400., 300.}, p) : spring.step(dt, {-1200., 400., 300.}, p);
            auto d = tissue(0, dt, region, learned, 0, a);
            if (!d || !near(d[0], expected.y * .01) || !near(d[1], expected.x * .01)
                || !near(d[2], expected.z * .01))
                return false;
        }
    }
    return true;
}
} // namespace

int main()
{
    if (!checkAxes())
        return 1;
    double peak[2]{};
    for (int i = 0; i < 2; ++i)
    {
        clearRegion(0, 0);
        for (int k = 0; k < 12; ++k)
        {
            auto d = tissue(0, dt, Region::Chest, i == 0, 0, {0, 0, -10.5});
            peak[i] = std::max(peak[i], -d[2]);
        }
        if (!(peak[i] > .001))
            return 2;
    }
    clearRegion(0, 0);
    regionLoad(0, 0, 0., 0., -.3);
    double swing = 0.;
    for (int k = 0; k < 9; ++k)
        swing = tissue(0, dt, Region::Hip, true, 1.)[2];
    clearRegion(0, 0);
    for (int k = 0; k < 2; ++k)
        tissue(0, .01, Region::Chest, true, 0., {}, {}, true);
    double tracking = tissue(0, .02, Region::Chest, true, 0., {}, {}, true, .003)[1];
    clearRegion(0, 0);
    tissue(0, dt, Region::Hip, true, 0., {}, {0, 0, -1});
    double stretch = 0.;
    for (int k = 0; k < 120; ++k)
        stretch = std::max(stretch, tissue(0, dt, Region::Hip, true, 0., {}, {1, 0, 0})[7]);
    if (!(swing < 0 && tracking < 0 && stretch > .93))
        return 3;

    double peaks[6]{};
    for (int mode = LocalContact::Tap; mode <= LocalContact::Punch; ++mode)
    {
        LocalContact reference;
        for (int k = 1; k <= 360; ++k)
        {
            reference.step(dt, mode, k * dt, k < 76, {1, 0, 0}, {0, -1, 0}, {0, -4, 4}, .85, 1, .51, .38, .28);
            auto c = contact(0, dt, mode, k * dt, k < 76, k == 1, 1, 0, 0, 0, -1, 0, 0, -.04, .04, .85, 1, .51, .38,
                             .28, 0);
            if (!c || !near(c[0], reference.displacement.x * .01) || !near(c[4], reference.velocity.y * .01)
                || !near(c[8], reference.drive.z * .01))
                return 4;
            peaks[mode] = std::max(peaks[mode], reference.displacement.length() * .01);
        }
        if (!(peaks[mode] > .001))
            return 5;
    }
    auto thumb = fan(2, 3, 7, 0, 0, 1, 1, 0, 0, .68f);
    auto v = vertexBuffer();
    std::copy_n(thumb, 3, v);
    v[5] = 1;
    auto displacement = pressureBatch(5, 1, 1.6f);
    if (!displacement || !(displacement[2] < -.009) || !(thumb[0] < -3.))
        return 6;
    const double compression = displacement[2];
    fingerBuffer()[7] = .25f; // Reject malformed region IDs before narrowing the scratch float to int.
    if (pressureBatch(5, 1, 1.6f) || pressureBatch(33, 1, 1.6f) || pressureBatch(0, 4097, 1.6f))
        return 7;
    std::printf(
        R"({"neural":%.17g,"spring":%.17g,"swing":%.17g,"tracking":%.17g,"stretch":%.17g,)"
        R"("tap":%.17g,"press":%.17g,"grab":%.17g,"slap":%.17g,"punch":%.17g,"compression":%.17g,"thumb":%.17g})"
        "\n",
        peak[0], peak[1], swing, tracking, stretch, peaks[1], peaks[2], peaks[3], peaks[4], peaks[5], compression,
        thumb[0] / 100.);
}
