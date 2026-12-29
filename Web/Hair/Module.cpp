#include "../Bridge.h"
#include "AFGuides.h"

namespace
{
af::Bundle hair;
std::vector<float> rest, output;
float settings[16 + 32 * 7];
float sampled[3];
double timeBank = 0;
unsigned hits = 0, pairs = 0;

af::Point readPoint(const float* v) { return {100 * v[0], 100 * v[1], 100 * v[2]}; }
void writePoint(float* v, af::Point p)
{
    v[0] = p.x * .01f;
    v[1] = p.y * .01f;
    v[2] = p.z * .01f;
}
} // namespace

AF_EXPORT(allocate) float* allocate(unsigned n)
{
    if (!n || n > 65536)
        return nullptr;
    output.resize(n * 3);
    rest.resize(n * 3);
    return rest.data();
}
AF_EXPORT(bindGuides) int bindGuides(unsigned span)
{
    std::vector<af::Point> points(rest.size() / 3);
    for (unsigned i = 0; i < points.size(); ++i)
        points[i] = readPoint(&rest[3 * i]);
    if (!hair.bind(points, span))
        return 0;
    timeBank = 0;
    return 1;
}
AF_EXPORT(options) float* options() { return settings; }
AF_EXPORT(pose) void pose(unsigned snap)
{
    for (unsigned i = 0; i < hair.p.size(); ++i)
        hair.guide[i] = readPoint(&rest[3 * i]);
    if (snap)
    {
        hair.snap();
        timeBank = 0;
        return;
    }
    for (unsigned i = 0; i < hair.p.size(); i += hair.stride)
    {
        // Follow a moving attachment between ticks. Rebase an entire teleported chain at once.
        const unsigned n = (hair.p[i] - hair.guide[i]).sq() > 45.f * 45.f ? hair.stride : 1;
        for (unsigned j = i; j < i + n; ++j)
        {
            hair.p[j] = hair.before[j] = hair.guide[j];
            hair.velocity[j] = {};
        }
    }
}
AF_EXPORT(runGuides) int runGuides(double seconds, unsigned tier, unsigned count)
{
    if (!(seconds > 0 && seconds <= .125) || count > 32 || tier > 3 || !hair.stride)
        return -1;
    af::GuideStep step;
    step.quality = af::profile(af::Tier(tier));
    step.wind = readPoint(settings);
    step.gravity = readPoint(settings + 3);
    step.inertia = readPoint(settings + 6);
    step.wet = settings[9];
    step.immersed = settings[10];
    step.stiffness = settings[11];
    step.viscosity = settings[12];
    step.radius = settings[13] * 100;
    step.group = int(settings[14]);
    for (unsigned i = 0; i < count; ++i)
    {
        const float* c = settings + 16 + 7 * i;
        if (!step.contacts.add({readPoint(c), readPoint(c + 3), c[6] * 100}))
            return -1;
    }
    int ticks = 0;
    hits = pairs = 0;
    if (!tier)
    {
        hair.snap();
        timeBank = 0;
        return 0;
    }
    const double interval = step.quality.stride / 120.;
    step.dt = float(interval);
    timeBank += seconds;
    while (timeBank + 1.e-10 >= interval)
    {
        hair.advance(step);
        hits += hair.contacts;
        pairs += hair.collisions;
        ++ticks;
        timeBank -= interval;
    }
    return ticks;
}
AF_EXPORT(contacts) unsigned contacts() { return hits; }
AF_EXPORT(collisions) unsigned collisions() { return pairs; }
AF_EXPORT(positions) const float* positions()
{
    for (unsigned i = 0; i < hair.p.size(); ++i)
        writePoint(&output[3 * i], hair.p[i]);
    return output.data();
}
AF_EXPORT(curve) const float* curve(unsigned index, float fraction)
{
    writePoint(sampled, hair.curve(index, fraction));
    return sampled;
}
