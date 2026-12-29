#include "AfterformModal.h"
#include <cassert>
#include <cstdio>
using namespace afterform;
int main()
{
    // Two skin points on two independent modes.
    ModalBasis b;
    b.modes = 2;
    b.points = 2;
    b.omega = {20, 35};
    b.shape = {.1f, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, .08f};
    b.linear = {10, 0, 0, 0, 0, 8};
    b.affine.assign(18, 0);
    assert(b.valid());
    ModalBasis broken = b;
    broken.omega[1] = 0;
    ModalBody body;
    assert(!body.bind(broken) && body.bind(b));

    // A steady push settles at force / stiffness, only where it touches.
    body.stiffening = 1.e9;
    for (int i = 0; i < 2400; ++i)
    {
        body.push(0, {400, 0, 0});
        body.step(1. / 120, {}, {});
    }
    assert(std::abs(body.offset(0)[0] - .1 * .1 * 400 / (20. * 20)) < 1.e-6 && body.offset(1)[2] == 0);

    // The same half second at 30 and 240 steps per second ends in the same place.
    double at[2];
    for (int k = 0; k < 2; ++k)
    {
        ModalBody one;
        one.bind(b);
        one.stiffening = 1.e9;
        const int rate = k ? 240 : 30;
        for (int i = 0; i < rate / 2; ++i)
            one.step(1. / rate, {0, 0, 900}, {});
        at[k] = one.offset(1)[2];
    }
    assert(std::abs(at[0] - at[1]) < 1.e-9);

    // Released tissue comes to rest, and a six g jolt stays bounded.
    ModalBody shaken;
    shaken.bind(b);
    double most = 0;
    for (int i = 0; i < 1200; ++i)
    {
        shaken.step(1. / 120, {i < 60 ? 6000. : 0., 0, 0}, {});
        most = std::fmax(most, std::abs(shaken.offset(0)[0]));
    }
    assert(std::isfinite(most) && most < 9 && std::abs(shaken.offset(0)[0]) < 1.e-4);
    shaken.step(0, {1.e9, 0, 0}, {});
    shaken.step(9, {1.e9, 0, 0}, {});
    assert(std::abs(shaken.offset(0)[0]) < 1.e-4);
    printf("PASS modal tissue: local, frame-rate independent, bounded at %.1f cm\n", most);
}
