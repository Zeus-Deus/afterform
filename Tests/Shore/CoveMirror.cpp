#include <cassert>
#include <cmath>
#include <cstdio>
#if __has_include("../../Source/Afterform/ShoalMirror.h")
#include "../../Source/Afterform/ShoalMirror.h"
using af::Point;
using namespace station;
int main()
{
    int cases = 0;
    for (float aspect : {16.f / 9, 1.f, 9.f / 16})
        for (int v = 0; v < 6; ++v)
            for (float t : {0.f, 3.8f, 9.3f})
            {
                auto src = frame(v, t, .13f, .043f, 1.1f, aspect);
                auto plane = mirror(src, aspect);
                assert(plane.eye.z == -src.eye.z && plane.forward.z == -src.forward.z && plane.width > src.lens);
                assert(std::abs(plane.right.dot(plane.forward)) < 1e-5 && plane.right.y == src.right.y);
                assert(plane.nx > 0 && plane.ny > 0 && plane.nx <= 1280 && plane.ny <= 1280);
                assert(std::abs(float(plane.nx) / plane.ny - aspect) < .006f);
                for (float u : {-.8f, -.2f, .0f, .65f, .9f})
                    for (float w : {-.9f, -.25f, 0.f, .31f, .8f})
                    {
                        auto ray = src.direction(u, w / aspect);
                        if (ray.z > -.06f)
                            continue;
                        auto surface = src.eye + ray * (-src.eye.z / ray.z);
                        assert(std::abs(surface.z) < .00001);
                        auto reflected = Point{ray.x, ray.y, -ray.z};
                        for (float travel : {.1f, 1.3f, 9.6f})
                        {
                            auto rock = surface + reflected * travel;
                            const auto param = plane.project(rock);
                            assert(param.x > 0 && param.x < 1 && param.y > 0 && param.y < 1 && param.z > 0);
                            // Mirror camera has inverted up, so top of principal view samples bottom of capture.
                            assert(std::abs(param.x - (.5f + .5f * u * src.lens / plane.width)) < 1e-5);
                            assert(std::abs(param.y
                                            - (.5f
                                               + .5f * w * src.lens / plane.width * (float(plane.nx) / plane.ny)
                                                     / aspect))
                                   < 1e-5);
                            assert((plane.reconstruct(param) - rock).norm() < .0001f);
                            ++cases;
                        }
                    }
            }
    assert(cases > 1500);
    std::printf(
        "PASS reflected camera: %d valid ray/point/depth round-trips over every lens and both orientations\n",
        cases);
}
#else
int main()
{
    std::puts("FAIL no 3D reflection camera");
    return 1;
}
#endif
