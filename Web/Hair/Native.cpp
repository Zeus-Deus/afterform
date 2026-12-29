#include "Module.cpp"
#include <cstdio>

int main()
{
    float* bind = allocate(6);
    const float points[] = {0, 0, 1, 0, 0, .9f, 0, 0, .8f, .03f, 0, 1, .03f, 0, .9f, .03f, 0, .8f};
    std::copy_n(points, 18, bind);
    if (!bindGuides(3))
        return 1;
    const float flags[] = {6, 0, 0, 0, 0, -9.80665f, 0, 0, 0, 0, 0, 59, 4.8f, .0025f, 0};
    std::copy_n(flags, 15, options());
    for (int i = 0; i < 30; ++i)
        if (runGuides(1. / 60, 3, 0) != 2)
            return 1;
    float tip = curve(0, 1)[0];
    options()[0] = 0;
    options()[9] = 1;
    options()[10] = .5f;
    options()[14] = 2;
    for (int i = 0; i < 60; ++i)
        if (runGuides(1. / 60, 3, 0) != 2)
            return 1;
    const float right = curve(1, 1)[0];
    const float clumped = right - curve(0, 1)[0];
    if (!(tip > .01f && clumped > 0 && clumped < .025f))
        return 1;
    std::printf(R"({"tip":%.9g,"clumped":%.9g})" "\n", tip, clumped);
}
