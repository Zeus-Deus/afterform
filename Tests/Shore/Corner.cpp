#include <cassert>
#include <cstdio>
#if __has_include("AFCorners.h")
#include "AFCorners.h"
using namespace af;
int main()
{
    // Two simulated triangles have a shared edge, but the leftmost UV jumps on the second face.
    Pattern pattern;
    pattern.vertices.resize(4);
    pattern.indices = {0, 1, 2, 0, 2, 3};
    Corners uv;
    assert(uv.build(pattern, nullptr, 0));
    assert(uv.nodes.size() == 4 && uv.indices == pattern.indices);
    unsigned char data[8 + 8 * 6] = {'A', 'F', 'U', '1', 6};
    float st[] = {0, 0, 1, 0, 1, 1, .25f, .7f, 1, 1, 0, 1};
    std::memcpy(data + 8, st, sizeof st);
    assert(uv.build(pattern, data, sizeof data));
    assert(uv.nodes.size() == 5 && uv.indices[0] != uv.indices[3] && uv.indices[2] == uv.indices[4]);
    for (int k = 0; k < 6; k++)
    {
        auto v = uv.nodes[uv.indices[k]];
        assert(v.owner == pattern.indices[k] && v.u == st[2 * k] && v.v == st[2 * k + 1]);
    }
    for (size_t n = 0; n < sizeof data; n++)
        assert(!uv.build(pattern, data, n));
    data[4] = 5;
    assert(!uv.build(pattern, data, sizeof data));
    data[4] = 6;
    float bad = NAN;
    std::memcpy(data + 8, &bad, 4);
    assert(!uv.build(pattern, data, sizeof data));
    assert(uv.nodes.size() == 5);
    pattern.indices[1] = 80;
    assert(!uv.build(pattern, nullptr, 0));
    puts("PASS 4 simulation vertices / 5 draw vertices, UV break preserved without a physical split; invalid "
         "sidecars rejected");
}
#else
int main()
{
    puts("FAIL external mesh has unrepresented UV islands");
    return 1;
}
#endif
