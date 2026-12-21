#pragma once
#include "Shoal.h"

namespace station
{
// Passive coating on this game's vertical rock faces. Keep a receding high-water
// mark at each adjacent wettable cell, never on a solid or across the whole bay.
struct TideLine
{
    float highM = 0, cover = 0, exposed = 0;
    void observe(bool wet, float levelM)
    {
        constexpr float slide = .082f * float(Shoal::Step); // metres drained per tick
        if (wet)
        {
            highM = cover > 0 ? std::max(levelM, highM - slide) : levelM;
            cover = 1;
            exposed = std::clamp((highM - levelM) / .064f, 0.f, 1.f);
        }
        else if (cover > 0)
        {
            highM -= slide;
            cover = std::max(0.f, cover - float(Shoal::Step / 3.));
            exposed = cover;
        }
    }
};

class Runup
{
public:
    struct Edge
    {
        int i, j;
        TideLine line;
    };
    bool reset(const Shoal& site)
    {
        // Static bed: size exactly once at reset. Neither a read nor an extra camera advances the film.
        used = 0;
        edges.reset();
        auto walk = [&](auto add)
        {
            for (int j = 0; j < site.ny(); ++j)
                for (int i = 0; i < site.nx(); ++i)
                {
                    const auto c = site.cell(i, j);
                    if (c.valid && !c.solid
                        && (site.cell(i - 1, j).solid || site.cell(i + 1, j).solid || site.cell(i, j - 1).solid
                            || site.cell(i, j + 1).solid))
                        add(i, j);
                }
        };
        int size = 0;
        walk([&](int, int) { ++size; });
        if (!size)
            return true;
        edges.reset(new (std::nothrow) Edge[size]);
        if (!edges)
            return false;
        walk([&](int i, int j) { edges[used++] = {i, j, {}}; });
        step(site);
        return true;
    }
    int count() const { return used; }
    const Edge& operator[](int k) const { return edges[k]; }
    void step(const Shoal& site)
    {
        for (int k = 0; k < used; ++k)
        {
            auto& e = edges[k];
            const auto c = site.cell(e.i, e.j);
            e.line.observe(c.wet, float(c.heightM));
        }
    }

private:
    int used = 0;
    std::unique_ptr<Edge[]> edges;
};
} // namespace station
