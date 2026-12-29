// Native reference for Test.mjs. Use the reactor ABI for mesh transfer / skinning,
// and drive the same portable solvers directly for independent SI checks.
#include "Module.cpp"
#include <cstdio>

namespace
{
bool panels(Weave& w, Closure mode)
{
    std::vector<Node> nodes;
    std::vector<unsigned> indices;
    std::vector<Pair> seam;
    for (int side : {-1, 1})
        for (int j = 0; j < 7; ++j)
            for (int i = 0; i < 5; ++i)
            {
                Node q;
                q.guide = {0, float(side * i * 2), 100.f - j * 2.f};
                q.normal = {1, 0, 0};
                q.skin = q.guide - q.normal;
                q.pin = float(j == 0 && i > 1);
                auto k = unsigned(nodes.size());
                nodes.push_back(q);
                if (i && j)
                    indices.insert(indices.end(), {k - 6, k - 1, k, k, k - 5, k - 6});
                if (side == -1 && !i)
                    seam.push_back({k, k + 35});
            }
    return w.build(nodes, indices) && w.sew(seam, mode);
}
} // namespace

int main()
{
    const float positions[] = {0, 0, 1, 0, .2f, 1, 0, 0, .8f, 0, .2f, .8f};
    const unsigned indices[] = {0, 2, 1, 1, 2, 3};
    float* buffer = allocate(54);
    if (!buffer)
        return 1;
    std::copy_n(positions, 12, buffer);
    buffer[24] = buffer[25] = 1;
    std::fill_n(buffer + 28, 4, .18f);
    std::copy_n(indices, 6, buffer + 48);
    if (!mesh(4, 6, 0) || !configure(0, 0, .045f, .12f, 0, 0))
        return 1;
    std::fill_n(input(), capacity(), 0.f);
    input()[2] = -9.80665f;
    input()[3] = 8;
    input()[9] = input()[14] = -1;
    for (int i = 0; i < 32; ++i)
        tick(1.f / 120, 3, 0, .89f, .14f, 88, 4.8f, .0022f, .0058f);
    float drift = snapshot()[6];
    restart();
    Step s;
    s.gravity = {};
    for (auto& q : cloth.anchor)
    {
        q.normal = {1, 0, 0};
        q.skin = q.guide - q.normal;
        q.region = 2;
    }
    ContactFrame tips;
    tips.add({{-2, 0, 80}, {-2, 0, 80}, 1.6f});
    pads.paint(cloth, tips, {1, 0, 0}, 4.f);
    cloth.advance(s);
    float reaction = cloth.reaction[2].x * .01f;

    Weave w;
    Placket path;
    if (!panels(w, Closure::Slider))
        return 1;
    path.bind(w);
    auto relax = [&]
    {
        path.relax(w, s, 8);
        w.advance(s);
    };
    w.seam.setSlider(.5f);
    relax();
    w.seam.setSlider(path.fraction(w, {0, 0, 85}));
    s.gravity.z = -980.665f;
    relax();
    w.snap();
    s.gravity = {};
    for (int i = 0; i < 75; ++i)
        relax();
    float spread = std::abs(w.p[65].y - w.p[30].y) * .01f;

    if (!panels(w, Closure::Rip))
        return 1;
    for (int i = 0; i < 36; ++i)
    {
        if (pullApart(w, 0, {0, 1, 0}, i < 35 ? 2 : 9, s) != 0)
            return 1;
        w.advance(s);
    }
    float damage = w.seam.damage[0];
    if (!panels(w, Closure::Knot))
        return 1;
    path.bind(w);
    Drawcord tie;
    if (!tie.reset(w, path, 2))
        return 1;
    Point target = tie.tails[0].end();
    s = Step{};
    for (int i = 0; i < 2; ++i)
    {
        if (!tie.hold(w, path, 0, target))
            return 1;
        tie.load(w, path, s);
        w.advance(s);
        tie.advance(w, path, s);
        target.x += 40;
    }
    float tension = tie.tension * .01f;
    WaterState filmState;
    FabricBath bath;
    bath.enabled = true;
    bath.waterline = 90;
    Node q;
    for (int i = 0; i < 80; ++i)
        bath.coat(q, filmState, 80, s.dt);

    // Two rest-to-current joint transforms, 25/75 blend, second translated +0.4 m.
    pattern.bones = {"hip", "arm"};
    for (auto& v : pattern.vertices)
    {
        v.joint[1] = 1;
        v.weight[0] = .25f;
        v.weight[1] = .75f;
    }
    std::fill_n(input(), 32, 0.f);
    for (int j = 0; j < 32; j += 16)
        for (int k = 0; k < 16; k += 5)
            input()[j + k] = 1.f;
    input()[28] = .4f;
    snap(64);
    float skinned = snapshot()[0];
    std::printf("{\"drift\":%.9g,\"reaction\":%.9g,\"spread\":%.9g,\"damage\":%.9g,\"tension\":%.9g,\"moisture\":%."
                "9g,\"skinned\":%.9g}\n",
                drift, reaction, spread, damage, tension, q.wet, skinned);
    return 0;
}
