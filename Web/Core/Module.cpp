#include "../Bridge.h"
#include "AFGovernor.h"
#include "AFWaterFilm.h"

namespace
{
constexpr unsigned MaxRequests = 4096;
af::Request actors[MaxRequests];
af::Governor governor;
float result[6];
} // namespace

AF_EXPORT(quality) const float* quality(float metres, unsigned tier, unsigned mask)
{
    const auto level = af::distanceTier(af::Tier(tier), metres * 100);
    const auto q = af::profile(level);
    result[0] = unsigned(level);
    result[1] = q.stride;
    result[2] = q.iterations;
    result[3] = q.strands;
    result[4] = q.selfCollision;
    result[5] = af::estimate(level, mask);
    return result;
}
AF_EXPORT(request) void request(unsigned i, float metres, int priority, unsigned ceiling, unsigned mask)
{
    if (i < MaxRequests)
        actors[i] = {metres * 100, priority, af::Tier(ceiling), mask};
}
AF_EXPORT(assigned) unsigned assigned(unsigned i)
{
    return i < MaxRequests ? unsigned(actors[i].assigned) : 0;
}
AF_EXPORT(plan) unsigned plan(unsigned count, float targetMs, float lastCpuMs)
{
    return count <= MaxRequests ? governor.plan(actors, count, targetMs, lastCpuMs) : 0;
}
AF_EXPORT(assign) unsigned assign(unsigned count, unsigned limit)
{
    return count <= MaxRequests ? af::distribute(actors, count, limit) : 0;
}
AF_EXPORT(reset) void reset() { governor = {}; }

AF_EXPORT(film) const float* film(float dt, unsigned kind, float moisture, float surface, unsigned inside,
                                  float airSpeed, float spray)
{
    using namespace af::hydro;
    Film state{moisture, surface};
    const auto material = af::Material(kind);
    if (!state.step(inside ? Sample::volume({}, 0) : Sample::dry(), Retention::from(material), dt,
                    airSpeed * 100, spray))
        return nullptr;
    result[0] = state.moisture;
    result[1] = state.surface;
    result[2] = af::WaterState{state.moisture}.load(material);
    result[3] = af::material(material).adhesion * state.moisture;
    result[4] = af::material(material).transmission * state.moisture;
    return result;
}
