#pragma once
#include "AFCordContact.h"

namespace af
{
// Two tails, one release. Holding a tail after release pulls on that eyelet
// only. The hand target and the optional authored colliders are world cm.
struct Drawcord
{
    Cord tails[2];
    CordContact contact;
    unsigned row = 0;
    int held = -1;
    bool ready = false;
    float tension = 0, travel = 0;
    Point goal{}, restGrip{};

    void release()
    {
        held = -1;
        tension = travel = 0.f;
    }
    Point eyelet(const Weave& w, const SeamFrame& f, int side) const
    {
        const auto e = w.stitches[row];
        return w.p[side ? e.b : e.a] + f.normal * .76f + f.across * (side ? .38f : -.38f);
    }
    bool reset(const Weave& w, const Placket& path, unsigned at)
    {
        release();
        row = at;
        ready = w.seam.mode == Closure::Knot && row < w.stitches.size();
        if (!ready)
            return false;
        const auto f = path.frame(w, row);
        for (int side = 0; side < 2; ++side)
        {
            Point start = eyelet(w, f, side);
            auto& tail = tails[side];
            Point dir = (f.along + f.normal * .22f + f.across * (side ? .26f : -.26f)).unit({0, 0, -1});
            for (int j = 0; j < Cord::Count; ++j)
                tail.last[j] = tail.p[j] = start + dir * (j * Cord::Length / (Cord::Count - 1));
        }
        return true;
    }
    static Point local(Point p, const SeamFrame& f) { return {p.dot(f.normal), p.dot(f.across), p.dot(f.along)}; }
    bool hold(const Weave& w, const Placket& path, int side, Point target)
    {
        if (!ready || unsigned(side) > 1 || row >= w.stitches.size() || w.seam.mode != Closure::Knot
            || !target.finite())
            return false;
        if (held != side)
        {
            const auto f = path.frame(w, row);
            restGrip = local(tails[side].end() - eyelet(w, f, side), f);
            held = side;
        }
        goal = target;
        return true;
    }
    // Call before cloth integration; preserve externally supplied grabs. No
    // instantaneous impulse on a hand teleport and no double load per iteration.
    void load(Weave& w, const Placket& path, const Step& s)
    {
        if (held < 0 || !ready || row >= w.stitches.size() || w.seam.mode != Closure::Knot
            || !(s.dt > 0 && s.dt <= .05f) || !s.quality.iterations)
            return;
        const auto f = path.frame(w, row);
        auto e = w.stitches[row];
        unsigned v = held ? e.b : e.a;
        // A pinned vertex is kinematic: its position will snap to this tick's
        // guide in Weave::advance. Do not count that guide motion as hand travel.
        Point at = eyelet(w, f, held);
        if (w.anchor[v].pin >= .999f)
            at += w.anchor[v].guide - w.p[v];
        const Point d = goal - at;
        travel = (local(d, f) - restGrip).norm();
        w.seam.pullCord(travel);
        tension = std::clamp(d.norm() - Cord::Length, 0.f, 12.f);
        if (w.anchor[v].pin < .999f && tension > 0.f)
        {
            Point tug = d.unit({}) * (tension * 570.f * s.dt);
            w.velocity[v] = (w.velocity[v] + tug).limit(240.f);
        }
    }
    void advance(const Weave& w, const Placket& path, const Step& s, const Point* bothTargets = nullptr)
    {
        if (!ready || row >= w.stitches.size() || w.seam.mode != Closure::Knot || !s.quality.iterations)
            return;
        const auto f = path.frame(w, row);
        for (int side = 0; side < 2; ++side)
        {
            Point start = eyelet(w, f, side);
            if ((tails[side].p.front() - start).sq() > 65.f * 65.f)
            {
                reset(w, path, row);
                return;
            }
            ContactFrame blockers = s.contacts;
            // Approximate adjacent trim with short, outward-facing capsules. No
            // dependency on the wearer's skeleton, clothing topology or UV map.
            for (unsigned k = row; k < w.stitches.size() && k <= row + 14; k += 2)
            {
                auto e = w.stitches[k];
                unsigned id = side ? e.b : e.a;
                Point back = w.p[id] - w.anchor[id].normal * 3.94f;
                blockers.add({back - f.across * 2, back + f.across * 2, 4.16f});
            }
            const Point* target = held == side ? &goal : ((held < 0 && bothTargets) ? &bothTargets[side] : nullptr);
            tails[side].advance(s.dt, start, blockers, target, s.gravity + s.wind * .52f);
        }
        contact.gather(w, f, tails);
        for (auto& tail : tails)
            contact.resolve(tail);
    }
};
} // namespace af
