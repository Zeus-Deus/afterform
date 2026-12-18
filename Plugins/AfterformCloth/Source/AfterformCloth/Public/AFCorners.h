#pragma once
#include "AFPattern.h"
#include <tuple>

namespace af
{
// An optional AFU1 triangle-corner UV stream expands render vertices only.
// A UV boundary must not introduce a second physical seam or an extra particle.
struct Corners
{
    struct Vertex
    {
        unsigned owner;
        float u, v;
    };
    std::vector<Vertex> nodes;
    std::vector<unsigned> indices;
    bool build(const Pattern& cloth, const unsigned char* uv, size_t length)
    {
        const size_t count = cloth.indices.size();
        if (!count || count % 3 || count > 65535 * 12 || cloth.vertices.size() > 65535)
            return false;
        for (unsigned j : cloth.indices)
            if (j >= cloth.vertices.size())
                return false;
        Corners temp;
        if (!uv)
        {
            if (length)
                return false;
            temp.nodes.reserve(cloth.vertices.size());
            for (unsigned i = 0; i < cloth.vertices.size(); ++i)
            {
                const auto& v = cloth.vertices[i];
                temp.nodes.push_back({i, v.u, v.v});
            }
            temp.indices = cloth.indices;
        }
        else
        {
            if (length != 8 + 8 * count || std::memcmp(uv, "AFU1", 4) != 0)
                return false;
            unsigned stored;
            std::memcpy(&stored, uv + 4, 4);
            if (stored != count)
                return false;
            std::map<std::tuple<unsigned, float, float>, unsigned> table;
            temp.indices.reserve(count);
            for (size_t i = 0; i < count; ++i)
            {
                float xy[2];
                std::memcpy(xy, uv + 8 + 8 * i, 8);
                if (!std::isfinite(xy[0]) || !std::isfinite(xy[1]))
                    return false;
                const unsigned owner = cloth.indices[i];
                auto [it, inserted] =
                    table.emplace(std::make_tuple(owner, xy[0], xy[1]), unsigned(temp.nodes.size()));
                if (inserted)
                    temp.nodes.push_back({owner, xy[0], xy[1]});
                temp.indices.push_back(it->second);
            }
        }
        *this = std::move(temp);
        return true;
    }
};
} // namespace af
