#pragma once
#include "AFWeave.h"
namespace af
{
// Press a sheet on its outward side. Unlike symmetric sphere collision, a
// fast tool cannot flip and push nodes forward after crossing their plane.
struct PadField
{
    float maximum = 0;
    void paint(Weave& w, const ContactFrame& tips, Point outward, float maxDepth)
    {
        maximum = 0;
        if (!tips.count)
        {
            w.pads.clear();
            return;
        }
        outward = outward.unit({1, 0, 0});
        w.pads.assign(w.anchor.size(), {});
        for (unsigned i = 0; i < w.anchor.size(); ++i)
        {
            const auto& q = w.anchor[i];
            if (q.pin >= .999f || q.normal.dot(outward) < .35f)
                continue;
            float amount = 0;
            for (const auto& tip : tips)
            {
                Point d = q.guide - tip.nearest(q.guide);
                float x = outward.dot(d);
                float size = tip.radius * 1.95f;
                float r2 = (d - outward * x).sq();
                if (r2 >= size * size || x > maxDepth + 6.f)
                    continue;
                float weight = ease(1.f - r2 / (size * size));
                amount = std::max(amount, std::min(maxDepth, x + tip.radius) * weight);
            }
            w.pads[i] = {outward, amount};
            maximum = std::max(maximum, amount);
        }
    }
};
} // namespace af
