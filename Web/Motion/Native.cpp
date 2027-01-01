// Match the public examples in Test.mjs without a JS runtime. Feed the same
// ABI but measure the native poses directly, before packing into outbox().
#include "Module.cpp"
#include <cstdio>

namespace
{
constexpr float dt = 1.f / 60;
bool stairs;
bool bindDefault()
{
    Writer b{inbox()};
    b.vector({0, 0, .9f});
    b.vector({0, 0, 1});
    b.vector({0, 0, 1.18f});
    b.vector({.02f, 0, 1.5f});
    for (float y : {-1.f, 1.f})
    {
        b.vector({0, .09f * y, .87f});
        b.vector({.02f, .09f * y, .48f});
        b.vector({0, .09f * y, .09f});
        b.vector({0, .18f * y, 1.4f});
        b.vector({0, .2f * y, 1.12f});
        b.vector({.08f, .21f * y, .87f});
        b.vector({.09f, .1f * y, .015f});
        b.vector({-.06f, .09f * y, 0});
        b.vector({.17f, .11f * y, 0});
        b.vector({0, -y, 0});
    }
    for (float v : {1.f, 1.f, 1.f, 1.f, 1.f, .72f, .1f, 1.f, 1.22f})
        b.put(v);
    b.put(0); // girth
    return bindBody(1, 1) > 0;
}

bool gripBend(float& bend)
{
    // Same hanging right hand as defaultHandRig().
    const double start[5][2] = {{.032, -.025}, {.034, -.09}, {.012, -.094}, {-.01, -.09}, {-.03, -.082}};
    const double lengths[5][3] = {
        {.034, .032, .028}, {.04, .026, .023}, {.044, .029, .024}, {.04, .027, .024}, {.031, .02, .02}};
    Writer b{inbox()};
    b.vector({});
    for (int f = 0; f < 5; ++f)
    {
        double x = start[f][0], y = 0, z = start[f][1], a = f ? .1 : .2;
        b.vector({float(x), float(y), float(z)});
        for (int k = 0; k < 3; ++k)
        {
            a += k ? .17 : .08;
            const double dx = f ? 0 : .62, dy = -std::sin(a) * (f ? 1 : .8), dz = f ? -std::cos(a) : -.7;
            const double length = lengths[f][k] / std::hypot(dx, dy, dz);
            x += dx * length;
            y += dy * length;
            z += dz * length;
            b.vector({float(x), float(y), float(z)});
        }
    }
    b.put(.0075f);
    if (!bindHand(1))
        return false;
    Writer propInput{inbox()};
    propInput.vector({});
    propInput.vector({.07f, 0, 0});
    propInput.put(.016f);
    propInput.vector(hand.across.unit({}));
    propInput.vector(hand.reach.unit({}));
    holdProp(1, 1);
    Writer{inbox()}.rotation({});
    for (int i = 0; i < 120; ++i)
        stepHand(dt, 1, 0, 1, 1);
    bend = 0;
    for (float a : hand.shape.curl[2])
        bend += a;
    return bend > 1.4f;
}

void frame(Point start = {}, Point target = {}, Reach request = {})
{
    Writer b{inbox()};
    b.vector(start);
    b.vector(target);
    b.vector({});
    b.vector({});
    b.vector({});
    b.rotation({});
    b.put(0);
    b.vector(request.at);
    b.rotation(request.turn);
    b.put(request.weight);
}
} // namespace

extern "C" float terrain(float x, float)
{
    const double run = std::clamp(std::min(x - 1., 5. - x), 0., 1.6);
    return float(stairs ? .12 * std::ceil(run / .32) : .2 * run);
}

int main()
{
    if (!bindDefault())
        return 1;
    int steps = 0;
    float highest = 0, tilt = 0, tread = 0, bend = 0;
    const auto& g = actor.gait;
    const auto& p = g.pose;
    bool down[2]{};
    for (int i = 1; i <= 240; ++i)
    {
        frame({float(i - 1) / 60, 0, 0}, {float(i) / 60, 0, 0});
        if (!stepBody(dt, 1, 0, 0, i == 1, 0, 0, 0, 0))
            return 1;
        for (int j = 0; j < 2; ++j)
        {
            if (down[j] && !g.grounded(j))
                ++steps;
            down[j] = g.grounded(j);
            highest = std::max(highest, p.foot[j].at.z * .01f);
        }
    }
    const float pelvisZ = p.pelvis.at.z * .01f;
    for (bool stepped : {false, true})
    {
        stairs = stepped;
        Point last;
        for (int i = 1; i <= 420; ++i)
        {
            const float x = float(i) / 70;
            const Point here{x, 0, terrain(x, 0)};
            frame(last, here);
            if (!stepBody(dt, 1, 0, 0, i == 1, 1, 0, 0, 0))
                return 1;
            for (int j = 0; j < 2; ++j)
                if (g.grounded(j))
                {
                    if (stairs)
                    {
                        const Point heel = p.foot[j].at + p.foot[j].turn * (rig.heel[j] - rig.ankle[j]);
                        const Point toe = p.toe[j].at + p.toe[j].turn * (rig.toe[j] - rig.ball[j]);
                        tread = std::max(tread, std::min(heel.z, toe.z) * .01f);
                    }
                    else
                        tilt = std::max(tilt, std::abs(g.foot[j].tilt));
                }
            last = here;
        }
    }
    frame({}, {}, {{.36f, .24f, 1.17f}, {}, 1});
    if (!stepBody(dt, 1, 0, 0, 1, 0, 0, 0, 0))
        return 1;
    const float reachZ = p.hand[1].at.z * .01f;
    for (int i = 1; i <= 120; ++i)
    {
        frame({float(i - 1) / 60, 0, 0}, {float(i) / 60, 0, 0});
        input[28] = .5f;
        input[29] = 1;
        input[30] = .7f;
        if (!stepBody(dt, 1, 0, 0, i == 1, 0, 1, 1, 6))
            return 1; // Drunk -> Zombie
    }
    const float blendZ = p.hand[0].at.z * .01f;
    frame();
    const float dance[] = {0, 1, 120, 2, 1, 1, 0};
    std::copy(std::begin(dance), std::end(dance), input + 28);
    for (int i = 1; i <= 315; ++i)
        if (!stepBody(dt, 1, 0, 0, i == 1, 0, 2, 1, 1))
            return 1; // Salsa
    const float salsaX = p.hand[1].at.x * .01f;
    if (!gripBend(bend) || steps < 5 || highest < .14f || tilt < .17f || tread < .55f)
        return 1;
    std::printf(
        R"({"steps":%d,"highest":%.9g,"pelvisZ":%.9g,"tilt":%.9g,"tread":%.9g,"reachZ":%.9g,"blendZ":%.9g,"salsaX":%.9g,"bend":%.9g})"
        "\n",
        steps, highest, pelvisZ, tilt, tread, reachZ, blendZ, salsaX, bend);
}
