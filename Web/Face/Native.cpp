#include "Module.cpp"
#include <cstdio>

namespace
{
// Same synthetic excitation as Test.mjs. Use the portable solvers directly
// here so this comparison also covers the binding's clocks and packet edges.
std::vector<float> vowel(int rate, int f1 = 750, int f2 = 1200, int pitch = 100)
{
    std::vector<float> period(rate / 100);
    for (int f = pitch; f < 4500; f += pitch)
    {
        auto resonance = [f](int center)
        {
            const double x = (f - center) / 95.;
            return 1. / (1 + x * x);
        };
        const double gain =
            .12 * (resonance(f1) + .5 * resonance(f2) + .18 * resonance(3100) + .5 * resonance(pitch));
        for (size_t i = 0; i < period.size(); ++i)
            period[i] += gain * std::sin(6.283185307179586 * f * i / rate);
    }
    std::vector<float> sound(rate);
    for (int i = rate * 15 / 100; i < rate * 3 / 4; ++i)
        sound[i] = period[i % period.size()];
    return sound;
}
constexpr float dt = 1.f / 60;
const af::Heard& play(af::Performer& p, int steps, const af::Line* words = nullptr)
{
    int frame = 0;
    for (int i = 1; i <= steps; ++i)
    {
        const float t = float(i) / 60;
        frame = int((t + .03f + af::Listener::Delay) * 100);
        p.advance(listener.heard[frame], dt, words, t);
    }
    return listener.heard[frame];
}
void analyse(const std::vector<float>& sound, int rate)
{
    listener.reset();
    const auto x = af::resample(sound.data(), int(sound.size()), rate);
    listener.feed(x.data(), int(x.size()));
    const float silence[1600]{};
    listener.feed(silence, 1600);
}
} // namespace

int main()
{
    if (start(5) != 52)
        return 1;
    af::Performer joy(5), open(5), wide(5), speaking(5), stream(5), gaze(5);
    joy.advance({}, dt);
    joy.mood.joy = .8f;
    for (int i = 0; i < 90; ++i)
        joy.advance({}, dt);
    analyse(vowel(48000), 48000);
    const float ah = play(open, 24).chance[int(af::Lip::Ah)];
    analyse(vowel(44100, 310, 2400), 44100);
    play(wide, 24);

    auto words = vowel(16000);
    const auto ee = vowel(16000, 310, 2400);
    words.insert(words.end(), ee.begin(), ee.end());
    analyse(words, 16000);
    if (!line.align("{M AA} {IY}", listener.heard))
        return 2;
    const auto second =
        std::find_if(line.sounds.begin(), line.sounds.end(), [](const auto& s) { return s.word == 1; });
    if (second == line.sounds.end())
        return 3;
    play(speaking, 12, &line);

    auto packet = vowel(48000, 750, 1200, 200);
    const auto change = vowel(48000, 310, 2400);
    std::copy_n(change.begin(), 24000, packet.begin() + 12960);
    // 0.511 s of packets: last complete 10 ms block at 0.510 s.
    const auto x = af::resample(packet.data(), int(packet.size()), 48000);
    listener.reset();
    listener.feed(x.data(), 51 * af::Listener::Hop);
    stream.advance(listener.heard.back(), dt);
    gaze.glance({-.5f / ToRadians, .1f / ToRadians}, .8f);
    for (int i = 0; i < 36; ++i)
        gaze.advance({}, dt);

    using enum af::Shape;
    std::printf("{\"headYaw\":%.9g,\"eyePitch\":%.9g,\"liveJaw\":%.9g,\"wordStart\":%.9g,\"seal\":%.9g,"
                "\"smile\":%.9g,\"jaw\":%.9g,\"ah\":%.9g,\"stretch\":%.9g}\n",
                gaze.out.headYaw * ToRadians, gaze.out.eyePitch * ToRadians, stream.out[JawOpen], second->start,
                speaking.out[MouthClose], joy.out[MouthSmileL], open.out[JawOpen], ah, wide.out[MouthStretchL]);
}
