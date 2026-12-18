#pragma once
#include <cmath>
#include <algorithm>
#include <cstddef>
#include <cstdint>

namespace af
{
// Positions/radii in cm, velocities cm/s. A frame belongs to the caller; all layers
// use the same local or world coordinate system and read a snapshot for one step.
struct Point
{
    float x = 0, y = 0, z = 0;
    Point operator+(Point b) const { return {x + b.x, y + b.y, z + b.z}; }
    Point operator-(Point b) const { return {x - b.x, y - b.y, z - b.z}; }
    Point operator-() const { return {-x, -y, -z}; }
    Point operator*(float f) const { return {x * f, y * f, z * f}; }
    Point operator/(float f) const { return (*this) * (1 / f); }
    Point& operator+=(Point b) { return *this = *this + b; }
    Point& operator-=(Point b) { return *this = *this - b; }
    float dot(Point b) const { return x * b.x + y * b.y + z * b.z; }
    Point cross(Point b) const { return {y * b.z - z * b.y, z * b.x - x * b.z, x * b.y - y * b.x}; }
    float sq() const { return dot(*this); }
    float norm() const { return std::sqrt(sq()); }
    Point unit(Point fallback) const
    {
        float d = sq();
        return d > 1.e-10f ? *this / std::sqrt(d) : fallback;
    }
    Point limit(float maxLen) const
    {
        float d = sq();
        return d > maxLen * maxLen ? *this * (maxLen / std::sqrt(d)) : *this;
    }
    bool finite() const { return std::isfinite(x) && std::isfinite(y) && std::isfinite(z); }
};
inline Point mix(Point a, Point b, float u)
{
    return a + (b - a) * u;
}
inline float sat(float x)
{
    return std::clamp(x, 0.f, 1.f);
}
inline float ease(float x)
{
    x = sat(x);
    return x * x * (3 - 2 * x);
}
struct Collider
{
    Point a, b;
    float radius = 0;
    int region = -1;
    Point nearest(Point p) const
    {
        const Point v = b - a;
        return a + v * sat((p - a).dot(v) / std::max(v.sq(), 1.e-8f));
    }
    float expell(Point& p, float extra = 0.f) const
    {
        const float r = radius + extra;
        Point d = p - nearest(p);
        if (d.sq() >= r * r)
            return 0;
        const float len = d.norm();
        if (len < 1.e-5f)
        {
            Point axis = (b - a).unit({0, 0, 1});
            d = axis.cross(std::abs(axis.y) < .9f ? Point{0, 1, 0} : Point{1, 0, 0}).unit({1, 0, 0});
        }
        else
            d = d / len;
        p += d * (r - len);
        return r - len;
    }
};
struct ContactFrame
{
    Collider shapes[32]{};
    unsigned count = 0;
    bool add(Collider c)
    {
        if (count >= 32 || !c.a.finite() || !c.b.finite() || !(c.radius > 0.f && c.radius < 1.e5f))
            return false;
        shapes[count++] = c;
        return true;
    }
    void clear() { count = 0; }
    const Collider& operator[](unsigned index) const { return shapes[index]; }
    const Collider* begin() const { return shapes; }
    const Collider* end() const { return shapes + count; }
};
} // namespace af
