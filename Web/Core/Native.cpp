#include "Module.cpp"
#include <cstdio>

int main()
{
    request(0, 1, 0, 3, 31);
    request(1, 2, 1, 3, 31);
    request(2, 36, 0, 3, 31);
    const auto initial = plan(3, 2, 0), throttled = plan(3, 2, 10);
    const auto* wet = film(1.f / 60, 0, 0, 0, 1, 0, 0);
    if (!wet || !(wet[1] > wet[0] && wet[0] > 0) || !throttled || initial <= throttled)
        return 1;
    std::printf(R"({"initial":%u,"throttled":%u,"coat":%.9g,"cotton":%.9g})" "\n", initial, throttled,
                wet[1], wet[0]);
}
