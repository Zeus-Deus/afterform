#pragma once
#include "AFContactFrame.h"
#include <vector>
namespace af
{
// Reusable, allocation-free after warm-up. Hash collisions only add distance checks.
// A particle is inserted after querying so contacts are visited in a stable order.
struct Separation
{
    struct Cell
    {
        int x, y, z, next;
    };
    std::vector<int> heads;
    std::vector<Cell> cells;
    static unsigned key(int x, int y, int z)
    {
        return unsigned(x) * 73856093u ^ unsigned(y) * 19349663u ^ unsigned(z) * 83492791u;
    }
    template <typename Eligible>
    unsigned resolve(std::vector<Point>& points, const std::vector<float>& mobility, float gap, Eligible allow)
    {
        if (!(gap > .0001f) || points.empty() || points.size() != mobility.size())
            return 0;
        size_t count = 128;
        while (count < points.size() * 2)
            count *= 2;
        heads.assign(count, -1);
        cells.resize(points.size());
        unsigned pairs = 0;
        for (unsigned i = 0; i < points.size(); ++i)
        {
            Point pos = points[i] / gap;
            if (!pos.finite() || pos.sq() > 1.e17f)
                continue;
            int x = int(std::floor(pos.x)), y = int(std::floor(pos.y)), z = int(std::floor(pos.z));
            for (int u = x - 1; u <= x + 1; ++u)
                for (int v = y - 1; v <= y + 1; ++v)
                    for (int w = z - 1; w <= z + 1; ++w)
                    {
                        for (int j = heads[key(u, v, w) & (count - 1)]; j != -1; j = cells[j].next)
                        {
                            const Cell& c = cells[j];
                            if (c.x != u || c.y != v || c.z != w)
                                continue;
                            Point d = points[i] - points[j];
                            float d2 = d.sq();
                            if (d2 >= gap * gap)
                                continue;
                            float weight = mobility[i] + mobility[j];
                            if (weight <= 0 || !allow(i, unsigned(j)))
                                continue;
                            float r = std::sqrt(d2);
                            Point corr = (r < .00001f ? Point{1, 0, 0} : d / r) * ((gap - r) / weight);
                            points[i] += corr * mobility[i];
                            points[j] -= corr * mobility[j];
                            ++pairs;
                        }
                    }
            auto& first = heads[key(x, y, z) & (count - 1)];
            cells[i] = {x, y, z, first};
            first = int(i);
        }
        return pairs;
    }
};
} // namespace af
