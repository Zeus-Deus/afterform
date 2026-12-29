// A renderer-free integration. This deliberately includes every family in one translation unit.
#include "AFExtensions.h"
#include "AFGovernor.h"
#include "AFDrawcord.h"
#include "AFFabric.h"
#include "AFPressure.h"
#include "AFGuides.h"
#include "AFHand.h"
#include "AFDance.h"
#include "AFRigs.h"
#include "AfterformNeural.h"
#include "AfterformContact.h"
#include "AfterformFold.h"
#include "AfterformLoad.h"
#include "AFSea.h"
#include "AFHydroForces.h"
#include <cstdio>

struct Weather final : af::Provider
{
    bool loaded = false;
    int ticks = 0;
    af::Extensions* world = nullptr;
    bool nested = false;
    bool canAdvance(float) const noexcept override { return loaded; }
    void advance(float dt) noexcept override
    {
        if (world) nested = world->step(dt) || world->reset() || world->remove(this);
        ++ticks;
    }
    void reset() noexcept override { ticks = 0; }
};

int main()
{
    constexpr float dt = 1.f / 60;
    af::Extensions world;
    auto air = std::make_shared<Weather>(), tide = std::make_shared<Weather>();
    air->loaded = true;
    air->world = &world;
    af::Descriptor d{"air", 1, {"guides"}, {"wind"}};
    if (!world.add(d, air) || !world.add({"tide", 1, {"water"}, {"level"}}, tide)) return 1;
    d.id = "another";
    if (!world.has("air") || world.add(d, std::make_shared<Weather>()) || world.step(dt) || air->ticks) return 2;
    tide->loaded = true;
    if (!world.step(dt) || air->ticks != 1 || tide->ticks != 1 || air->nested) return 3;
    if (!world.remove(tide.get()) || tide->ticks || !world.reset() || air->ticks || world.has("tide")) return 4;

    af::hydro::Sea sea;
    if (!sea.configure({}, {}, 200, {}) || !sea.addWave({1, 0, 0}, 3, 300)) return 5;
    af::Bundle guides;
    if (!guides.bind({{0, 0, 100}, {0, 0, 90}, {0, 0, 80}}, 3)) return 6;
    af::GuideStep breeze;
    breeze.wind = {600, 0, 0};
    afterform::NeuralModel tissue;
    af::PressureHand contact;
    contact.fan({}, {0, 0, 1}, {1, 0, 0}, .5f);
    af::RiggedHand hand{};
    if (hand.bind({}, 1) || contact.tips.count != 5) return 7;
    double peak = 0;
    for (int i = 0; i < 60; ++i)
    {
        const auto water = sea({0, 0, 0}, dt * i);
        const auto load = af::hydro::sphereLoad(water, {}, 10, {}, {});
        if (!water.hasSurface() || !(load.forceN.z > 0) || !world.step(dt)) return 8;
        guides.advance(breeze);
        guides.advance(breeze);
        peak = std::max(peak, tissue.step(dt, {0, 0, i < 3 ? 500. : 0.}, {}).length());
    }
    if (!(peak > 0 && guides.curve(0, 1).x > 0 && air->ticks == 60)) return 9;
    std::printf("PASS: %d world ticks, %.3f cm peak displacement, %.3f cm guide tip\n", air->ticks, peak,
                guides.curve(0, 1).x);
}
