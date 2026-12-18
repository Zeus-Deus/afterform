#pragma once
#include "AFWeave.h"
#include <cstring>
#include <string>
namespace af
{
// AFW1 is little-endian. No Unreal pointer, bone paths or absolute file names in the stream.
struct PatternVertex
{
    Point rest, normal;
    float u, v, pin, leash, gap;
    int32_t region;
    unsigned char joint[4];
    float weight[4];
};
static_assert(sizeof(PatternVertex) == 68 && sizeof(Pair) == 8 && sizeof(unsigned) == 4);
struct Pattern
{
    std::vector<std::string> bones;
    std::vector<PatternVertex> vertices;
    std::vector<unsigned> indices;
    std::vector<Pair> seam;
    bool fit(Weave& output, Closure type) const
    {
        std::vector<Node> nodes(vertices.size());
        for (size_t i = 0; i < vertices.size(); ++i)
        {
            const auto& v = vertices[i];
            auto& n = nodes[i];
            n.guide = v.rest;
            n.normal = v.normal;
            n.pin = v.pin;
            n.leash = v.leash;
            n.region = v.region;
            n.skin = v.rest - v.normal * v.gap;
        }
        Weave temp;
        if (!temp.build(nodes, indices) || !temp.sew(seam, type))
            return false;
        output = std::move(temp);
        return true;
    }
    bool parse(const unsigned char* data, size_t size)
    {
        if (!data || size < 20 || std::memcmp(data, "AFW1", 4))
            return false;
        unsigned sizes[4];
        std::memcpy(sizes, data + 4, 16);
        const unsigned n = sizes[0], m = sizes[1], k = sizes[2], b = sizes[3];
        if (n < 3 || n > 65535 || !m || m % 3 || m > 65535 * 12 || k > n / 2 || b < 1 || b > 255
            || 20 + 32 * b + 68 * n + 4 * m + 8 * k != size)
            return false;
        Pattern candidate;
        const auto* cursor = data + 20;
        for (unsigned j = 0; j < b; ++j, cursor += 32)
        {
            unsigned length = 0;
            for (; length < 32 && cursor[length]; ++length)
                if (cursor[length] < 32 || cursor[length] > 126)
                    return false;
            if (!length || length == 32)
                return false;
            std::string name(reinterpret_cast<const char*>(cursor), length);
            for (const auto& bone : candidate.bones)
                if (bone == name)
                    return false;
            candidate.bones.push_back(name);
        }
        candidate.vertices.resize(n);
        std::memcpy(candidate.vertices.data(), cursor, 68 * n);
        cursor += 68 * n;
        for (auto& v : candidate.vertices)
        {
            if (!v.rest.finite() || std::max({std::abs(v.rest.x), std::abs(v.rest.y), std::abs(v.rest.z)}) > 50000
                || !v.normal.finite() || std::abs(v.normal.norm() - 1) > .01f
                || !std::isfinite(v.u + v.v + v.pin + v.gap + v.leash) || v.pin < 0 || v.pin > 1 || v.leash < 0
                || v.leash > 500 || v.gap < 0 || v.gap > 100 || v.region < -1 || v.region >= 32)
                return false;
            float sum = 0;
            for (int j = 0; j < 4; ++j)
            {
                if (v.joint[j] >= b || !(v.weight[j] >= 0 && v.weight[j] <= 1.0001f))
                    return false;
                sum += v.weight[j];
            }
            if (std::abs(sum - 1.f) > .0001f)
                return false;
        }
        candidate.indices.resize(m);
        std::memcpy(candidate.indices.data(), cursor, 4 * m);
        cursor += 4 * m;
        for (unsigned i : candidate.indices)
            if (i >= n)
                return false;
        candidate.seam.resize(k);
        if (k)
            std::memcpy(candidate.seam.data(), cursor, k * 8);
        std::vector<unsigned char> used(n);
        for (auto e : candidate.seam)
        {
            if (e.a >= n || e.b >= n || e.a == e.b || used[e.a] || used[e.b])
                return false;
            used[e.a] = used[e.b] = 1;
        }
        *this = std::move(candidate);
        return true;
    }
};
} // namespace af
