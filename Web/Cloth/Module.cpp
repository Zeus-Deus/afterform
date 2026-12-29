// One solver per reactor. Staging and snapshots use metres, native solvers use cm.
#include "../Bridge.h"
#include "AFCorners.h"
#include "AFPads.h"
#include "AFPressure.h"
#include "AFFabric.h"
#include "AFDrawcord.h"
#include "AFSeamTool.h"

// AFW1's std::string copy uses precompiled libc++ even under -fno-exceptions.
// Route its out-of-line length failure to a trap, not WASI file descriptors.
#if defined(__wasm__) && defined(_LIBCPP_VERSION)
void std::__libcpp_verbose_abort(const char*, ...) noexcept
{
    __builtin_trap();
}
#endif

namespace
{
using namespace af;
constexpr unsigned MaxVertices = 65535, MaxIndices = 393216;
Pattern pattern;
Corners corners;
std::vector<unsigned char> source;
PadField pads;
Material textile;
std::vector<WaterState> film;
Drawcord cords;
Placket placket;
int tearRow = -1;
float opening = 0;
std::vector<Node> bindPose;
Weave cloth;
std::vector<float> staging, output;
std::vector<Point> normals;

Point readPoint(const float* a)
{
    return {a[0], a[1], a[2]};
}
void store(float* a, Point p)
{
    a[0] = p.x;
    a[1] = p.y;
    a[2] = p.z;
}

bool fit()
{
    if (!pattern.fit(cloth, Closure::Slider))
        return false;
    size_t n = cloth.p.size();
    normals.resize(n);
    bindPose = cloth.anchor;
    film.resize(n);
    output.resize(n * 12 + 96 + 2 * cloth.stitches.size() + 6 * Cord::Count + 10 + 7 * corners.nodes.size());
    // Two 32-capsule frames, two grabs, forces, tool settings and streamed pose.
    staging.resize(512 + 13 * n + 16 * pattern.bones.size());
    return true;
}

struct Reader
{
    const float* p = staging.data();
    float number() { return *p++; }
    Point point(float scale = 100.f)
    {
        Point q = readPoint(p);
        p += 3;
        return q * scale;
    }
    Grab grab() { return {int(number()), point(), number()}; }
    ContactFrame contacts()
    {
        ContactFrame f;
        int count = int(number());
        for (int i = 0; i < count; ++i)
            f.add({point(), point(), number() * 100});
        return f;
    }
    void pressure()
    {
        Hand hand;
        if (*p == -1)
        {
            ++p;
            Point center = point();
            Point across = point(1);
            float open = number();
            hand.fan(center, readPoint(p), across, open);
        }
        else
            hand.tips = contacts();
        Point outward = point(1);
        float depth = number() * 100;
        pads.paint(cloth, hand.tips, outward, depth);
    }
    void coat(float dt)
    {
        FabricBath bath;
        bath.kind = textile;
        bath.airSpeed = number() * 100;
        bath.soaked = number() != 0;
        // 0: air, 1/2: scalar/sampled waterline, 3/4: scalar/sampled override.
        int source = int(number());
        bath.enabled = source == 1 || source == 2;
        if (source == 1)
            bath.waterline = number() * 100;
        if (source == 3)
            bath.uniform = number();
        for (size_t i = 0; i < film.size(); ++i)
        {
            if (!source && !bath.soaked)
            {
                film[i].advance(dt, 0, textile, bath.airSpeed);
                bath.uniform = film[i].moisture;
            }
            if (source == 2)
                bath.waterline = number() * 100;
            if (source == 4)
                bath.uniform = number();
            bath.coat(cloth.anchor[i], film[i], cloth.p[i].z, dt);
        }
    }
    void fastener(Step& s)
    {
        tearRow = -1;
        int action = int(number());
        if (action != 4)
            cords.release();
        switch (action)
        {
        case 1:
            cloth.seam.setSlider(number());
            break;
        case 2:
            cloth.seam.setSlider(placket.fraction(cloth, point()));
            break;
        case 3:
            cloth.seam.pullCord(number() * 100);
            break;
        case 4:
        {
            int side = int(number());
            cords.hold(cloth, placket, side, point());
            break;
        }
        case 5:
        {
            unsigned row = unsigned(number());
            Point axis = point(1);
            float span = number() * 100;
            tearRow = pullApart(cloth, row, axis, span, s, number() * 100);
            break;
        }
        }
    }
    // Column-major rest-to-current joint matrices. Only translation is dimensional.
    void skinning()
    {
        for (size_t i = 0; i < cloth.anchor.size(); ++i)
        {
            const auto& v = pattern.vertices[i];
            Point pos{}, normal{};
            for (int j = 0; j < 4; ++j)
            {
                float weight = v.weight[j];
                if (weight <= .00001f)
                    continue;
                const float* m = p + 16 * v.joint[j];
                auto rotate = [m](Point x)
                { return readPoint(m) * x.x + readPoint(m + 4) * x.y + readPoint(m + 8) * x.z; };
                pos += (rotate(v.rest) + readPoint(m + 12) * 100) * weight;
                normal += rotate(v.normal) * weight;
            }
            auto& q = cloth.anchor[i];
            q.guide = pos;
            q.normal = normal.unit(v.normal);
            q.skin = pos - q.normal * v.gap;
        }
        p += 16 * pattern.bones.size();
    }
    // Fields are optional; changing just the guide carries the existing skin with it.
    void pose(unsigned fields)
    {
        auto& nodes = cloth.anchor;
        if (fields & 64)
            skinning();
        if (fields & 1)
            for (auto& q : nodes)
            {
                Point pos = point();
                q.skin += pos - q.guide;
                q.guide = pos;
            }
        if (fields & 2)
            for (size_t i = 0; i < nodes.size(); ++i)
            {
                auto& q = nodes[i];
                q.normal = point(1).unit({});
                q.skin = q.guide - q.normal * pattern.vertices[i].gap;
            }
        if (fields & 4)
            for (auto& q : nodes)
                q.skin = point();
        if (fields & 8)
            for (auto& q : nodes)
                q.pin = number();
        if (fields & 16)
            for (auto& q : nodes)
                q.leash = number() * 100;
        if (fields & 32)
            for (auto& q : nodes)
                q.region = int(number());
    }
};
} // namespace

AF_EXPORT(allocate) float* allocate(unsigned count)
{
    if (!count || count > MaxVertices * 13 + MaxIndices)
        return nullptr;
    staging.resize(count);
    return staging.data();
}

AF_EXPORT(mesh) int mesh(unsigned n, unsigned m, unsigned pairs)
{
    if (n < 3 || n > MaxVertices || !m || m > MaxIndices || m % 3 || pairs > n / 2
        || staging.size() != n * 12 + m + 2 * pairs)
        return 0;
    const float* a = staging.data();
    pattern.vertices.resize(n);
    for (unsigned i = 0; i < n; ++i)
    {
        auto& v = pattern.vertices[i];
        v.rest = readPoint(a + 3 * i) * 100;
        v.normal = readPoint(a + 3 * n + 3 * i).unit({});
        v.pin = a[6 * n + i];
        v.leash = 100 * a[7 * n + i];
        v.gap = 100 * a[8 * n + i];
        v.region = int(a[9 * n + i]);
        v.u = a[10 * n + 2 * i];
        v.v = a[10 * n + 2 * i + 1];
    }
    a += n * 12;
    pattern.indices.assign(a, a + m);
    a += m;
    pattern.seam.resize(pairs);
    for (unsigned i = 0; i < pairs; ++i)
        pattern.seam[i] = {unsigned(a[2 * i]), unsigned(a[2 * i + 1])};
    return fit();
}

// Only the documented little-endian AFW1 and AFU1 layouts cross the wire.
AF_EXPORT(bytes) unsigned char* bytes(unsigned patternBytes, unsigned uvBytes)
{
    if (patternBytes < 20 || patternBytes > 7 * 1024 * 1024 || uvBytes > 8 + 8 * MaxIndices)
        return nullptr;
    source.resize(patternBytes + uvBytes);
    return source.data();
}
AF_EXPORT(loadPattern) int loadPattern(unsigned patternBytes)
{
    if (patternBytes > source.size() || !pattern.parse(source.data(), patternBytes)
        || pattern.indices.size() > MaxIndices)
        return 0;
    if (source.size() > patternBytes
        && !corners.build(pattern, source.data() + patternBytes, source.size() - patternBytes))
        return 0;
    std::vector<unsigned char>().swap(source);
    return fit();
}
AF_EXPORT(vertices) const PatternVertex* vertices()
{
    return pattern.vertices.data();
}
AF_EXPORT(triangles) const unsigned* triangles()
{
    return pattern.indices.data();
}
AF_EXPORT(pairs) const Pair* pairs()
{
    return pattern.seam.data();
}
AF_EXPORT(bone) const char* bone(unsigned i)
{
    return i < pattern.bones.size() ? pattern.bones[i].c_str() : nullptr;
}
AF_EXPORT(cornerCount) unsigned cornerCount()
{
    return unsigned(corners.nodes.size());
}
AF_EXPORT(cornerNodes) const Corners::Vertex* cornerNodes()
{
    static_assert(sizeof(Corners::Vertex) == 12);
    return corners.nodes.data();
}
AF_EXPORT(cornerIndices) const unsigned* cornerIndices()
{
    return corners.indices.data();
}

AF_EXPORT(configure)
int configure(int mode, unsigned row, float strength, float release, float allowance, int material)
{
    cloth.seam.configure(Closure(mode), unsigned(cloth.stitches.size()));
    cloth.seam.strength = strength * 100;
    cloth.seam.releaseCm = release * 100;
    // 0.3 m rounds slightly above the native 30 cm ceiling in float.
    opening = std::min(allowance * 100, 30.f);
    textile = Material(material);
    placket.bind(cloth);
    return cords.reset(cloth, placket, row) || cloth.seam.mode != Closure::Knot;
}
AF_EXPORT(fraction) float fraction(float x, float y, float z)
{
    return placket.fraction(cloth, Point{x, y, z} * 100);
}
AF_EXPORT(seamFrame) const float* seamFrame(unsigned row)
{
    const auto f = placket.frame(cloth, row);
    auto* a = staging.data();
    store(a, f.at * .01f);
    store(a + 3, f.normal);
    store(a + 6, f.across);
    store(a + 9, f.along);
    return a;
}
// Match the native trim attachment without constructing any render geometry.
AF_EXPORT(fastener) const float* fastener()
{
    if (cloth.stitches.empty() || cloth.seam.mode == Closure::Rip)
        return nullptr;
    auto track = [](unsigned row, float free)
    {
        auto f = placket.frame(cloth, row);
        return mix(f.at, cloth.p[cloth.stitches[row].a], free) + f.normal * .58f;
    };
    Point result;
    if (cords.ready)
        result = track(cords.row, 0);
    else
    {
        unsigned last = unsigned(cloth.stitches.size() - 1);
        float progress = cloth.seam.aperture * last;
        unsigned row = unsigned(progress);
        float free = ease((cloth.seam.aperture - .94f) / .06f);
        result = mix(track(row, free), track(std::min(last, row + 1), free), progress - row);
    }
    store(staging.data(), result * .01f);
    return staging.data();
}
AF_EXPORT(input) float* input()
{
    return staging.data();
}

AF_EXPORT(capacity) unsigned capacity()
{
    return unsigned(staging.size());
}

AF_EXPORT(pick) int pick(float x, float y, float z, float dx, float dy, float dz)
{
    auto hit = cloth.pick(Point{x, y, z} * 100, Point{dx, dy, dz}.unit({}));
    store(staging.data(), hit.position * .01f);
    staging[3] = hit.distance * .01f;
    return hit.vertex;
}

AF_EXPORT(tick)
void tick(float dt, int quality, unsigned fields, float stretch, float bend, float follow, float drag,
          float clearance, float thickness)
{
    Step s;
    s.dt = dt;
    s.quality = profile(Tier(quality));
    s.stretch = stretch;
    s.bend = bend;
    s.follow = follow;
    s.drag = drag;
    s.clearance = clearance * 100;
    s.thickness = thickness * 100;
    Reader r;
    s.gravity = r.point();
    s.wind = r.point();
    s.inertia = r.point();
    s.grab = r.grab();
    s.secondary = r.grab();
    s.contacts = r.contacts();
    r.pose(fields);
    r.pressure();
    r.fastener(s);
    r.coat(dt);
    placket.relax(cloth, s, opening);
    cords.load(cloth, placket, s);
    cloth.advance(s);
    cords.advance(cloth, placket, s);
}

AF_EXPORT(snap) void snap(unsigned fields)
{
    Reader{}.pose(fields);
    pads.maximum = 0;
    cloth.snap();
    tearRow = -1;
    cords.reset(cloth, placket, cords.row);
}
AF_EXPORT(restart) void restart()
{
    cloth.anchor = bindPose;
    std::fill(film.begin(), film.end(), WaterState{});
    pads.maximum = 0;
    cloth.reset();
    tearRow = -1;
    std::fill(placket.blend.begin(), placket.blend.end(), 0.f);
    cords.reset(cloth, placket, cords.row);
}

AF_EXPORT(snapshot) const float* snapshot()
{
    std::fill(normals.begin(), normals.end(), Point{});
    const auto& p = cloth.p;
    for (size_t j = 0; j < cloth.indices.size(); j += 3)
    {
        auto a = cloth.indices[j], b = cloth.indices[j + 1], c = cloth.indices[j + 2];
        Point face = (p[b] - p[a]).cross(p[c] - p[a]);
        // AFW1 uses Unreal's clockwise fronts; raw game meshes use counterclockwise.
        if (!pattern.bones.empty())
            face = -face;
        normals[a] += face;
        normals[b] += face;
        normals[c] += face;
    }
    const size_t n = p.size();
    double total = 0;
    float* dest = output.data();
    for (size_t i = 0; i < n; ++i)
    {
        store(dest + 3 * i, p[i] * .01f);
        store(dest + 3 * n + 3 * i, normals[i].unit(cloth.anchor[i].normal));
        store(dest + 6 * n + 3 * i, cloth.velocity[i] * .01f);
        const auto& node = cloth.anchor[i];
        dest[9 * n + i] = node.wet;
        dest[10 * n + i] = node.immersed;
        dest[11 * n + i] = node.mass;
        total += node.wet;
    }
    float* next = dest + n * 12;
    for (auto q : cloth.reaction)
    {
        store(next, q * .01f);
        next += 3;
    }
    for (auto d : cloth.seam.damage)
        *next++ = d;
    for (unsigned i = 0; i < cloth.stitches.size(); ++i)
        *next++ = float(cloth.seam.closed(i));
    if (cords.ready)
        for (auto& tail : cords.tails)
            for (auto q : tail.p)
            {
                store(next, q * .01f);
                next += 3;
            }
    *next++ = float(cloth.work);
    *next++ = float(cloth.separations);
    *next++ = pads.maximum * .01f;
    *next++ = float(cloth.seam.engaged());
    *next++ = cloth.seam.aperture;
    *next++ = float(tearRow);
    *next++ = float(cords.held);
    *next++ = cords.travel * .01f;
    *next++ = cords.tension * .01f;
    *next++ = float(total / double(n));
    const size_t count = corners.nodes.size();
    for (size_t i = 0; i < count; ++i)
    {
        unsigned id = corners.nodes[i].owner;
        store(next + 3 * i, readPoint(dest + 3 * id));
        store(next + 3 * count + 3 * i, readPoint(dest + 3 * n + 3 * id));
        next[6 * count + i] = cloth.anchor[id].wet;
    }
    return dest;
}