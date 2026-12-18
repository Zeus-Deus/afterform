#include "AFCordContact.h"
#include <cassert>
#include <cstdio>

using namespace af;

int main()
{
    CordContact contact;
    contact.frame.at = {};
    contact.frame.across = {1, 0, 0};
    contact.frame.along = {0, 1, 0};
    contact.frame.normal = {0, 0, 1};
    contact.patch.push_back({{0, 0, 0}, {1, 0, 0}, {0, 1, 0}, 0, 1, 0, 1, 1});
    const float descending = contact.push({.25f, .25f, 0}, {.25f, .25f, -10});
    assert(descending > 0);
    const float ascending = contact.push({.25f, .25f, 0}, {.25f, .25f, 10});
    assert(ascending == 0);
    const float tangent = contact.push({.25f, .25f, .44f}, {.25f, .25f, .44f});
    assert(tangent > .05f);
    std::puts("PASS cord-contact depth chooses the minimum over a clipped segment");
}
