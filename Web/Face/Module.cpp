#include "../Bridge.h"
#include "AFPerformance.h"
#include <numeric>

#if defined(__wasm__)
// The SDK's precompiled std::string paths call this hook even when the
// header-only abort macro is set. Keep their error reporting free of WASI I/O.
void std::__libcpp_verbose_abort(const char*, ...) noexcept
{
    __builtin_trap();
}
#endif

namespace
{
constexpr float ToRadians = 3.14159265358979323846f / 180.f;
// The plugin's generated model uses Unreal's name for uint32_t.
using uint32 = uint32_t;
#include "AfterformLips.inl"

af::Ear model;
af::Listener listener(model);
af::Performer actor;
af::Line line;
bool awaitingVoice = false;
bool voiced(const af::Heard& h)
{
    return h.level > .25f && h.chance[0] < .6f;
}

void releaseBreath()
{
    // Performer holds an anticipatory inhale until a voiced frame. On a stop
    // or a seek past the line, deliver the onset event without advancing the
    // pose or the clock. Otherwise the jaw stays open indefinitely.
    if (awaitingVoice)
    {
        const auto onset = std::find_if(listener.heard.begin(), listener.heard.end(), voiced);
        if (onset != listener.heard.end())
            actor.advance(*onset, 0.f);
        awaitingVoice = false;
    }
}

char transcript[513], language[33];
float timing[4];
std::vector<float> pcm;

// Keep a whole number of 16 kHz hops on the source clock. Reusing the
// neighbouring samples gives af::resample its full filter on both block edges.
struct Stream
{
    int rate = 0;
    int history = 0;
    float quiet = 0;
    std::vector<float> pending;

    void feed()
    {
        quiet = 0;
        if (rate == af::Listener::Rate)
        {
            listener.feed(pcm.data(), int(pcm.size()));
            return;
        }
        pending.insert(pending.end(), pcm.begin(), pcm.end());
        const int blocks = std::gcd(rate, 100); // 100 Hz, or a divisor for rates like 22,050
        const int span = rate / blocks;
        const int guard = (rate + 999) / 1000; // 1 ms covers the sinc kernel even at 8 kHz
        const int fresh = (int(pending.size()) - history - guard) / span;
        if (fresh < 1)
            return;
        const auto sound = af::resample(pending.data(), int(pending.size()), rate);
        const int converted = af::Listener::Rate / blocks;
        listener.feed(sound.data() + (history ? converted : 0), fresh * converted);
        pending.erase(pending.begin(), pending.begin() + history + (fresh - 1) * span);
        history = span;
    }
} live;
float output[af::Shapes + 7 + af::Lips];
} // namespace

AF_EXPORT(stop) void stop()
{
    releaseBreath();
    listener.reset();
    line = {};
    live = {};
}

AF_EXPORT(start) int start(uint32_t seed)
{
    if (!model.ready() && !model.load(GAfterformLips, sizeof(GAfterformLips)))
        return 0;
    stop();
    actor = af::Performer(seed);
    return af::Shapes;
}

AF_EXPORT(shapeName) const char* shapeName(int index)
{
    return af::shapeName(index);
}

AF_EXPORT(samples) float* samples(int count)
{
    if (count < 1 || count > 48000 * 30)
        return nullptr;
    pcm.resize(size_t(count));
    return pcm.data();
}

AF_EXPORT(hear) void hear(int rate)
{
    if (live.rate != rate)
    {
        stop();
        live.rate = rate;
    }
    live.feed();
    std::fill(pcm.begin(), pcm.end(), 0.f);
    // The convolution state lives in Listener, independent of the output journal.
    if (listener.heard.size() > 1)
        listener.heard.erase(listener.heard.begin(), listener.heard.end() - 1);
}

AF_EXPORT(textBuffer) char* textBuffer()
{
    return transcript;
}
AF_EXPORT(languageBuffer) char* languageBuffer()
{
    return language;
}
AF_EXPORT(wordAt) const char* wordAt(int i)
{
    return line.words[size_t(i)].c_str();
}
AF_EXPORT(soundCount) int soundCount()
{
    return int(line.sounds.size());
}
AF_EXPORT(soundAt) const float* soundAt(int i)
{
    const af::Sounded& s = line.sounds[size_t(i)];
    timing[0] = float(s.word);
    timing[1] = float(s.lip);
    timing[2] = s.start;
    timing[3] = s.end;
    return timing;
}

AF_EXPORT(recording) int recording(int rate)
{
    stop();
    auto sound = af::resample(pcm.data(), int(pcm.size()), rate);
    // Analyse through the end, including the network's look-ahead.
    sound.resize(sound.size() + af::Listener::Rate / 10);
    listener.feed(sound.data(), int(sound.size()));
    std::fill(pcm.begin(), pcm.end(), 0.f);

    // align() can force text onto silence or skip an unpronounceable word.
    // In either case prefer the audio-only result over reporting invented times.
    if (*transcript && std::any_of(listener.heard.begin(), listener.heard.end(), voiced)
        && line.align(transcript, listener.heard, language))
    {
        const float duration = float(pcm.size()) / rate;
        int words = 0;
        for (const af::Sounded& s : line.sounds)
            if (s.word == words && s.start < duration)
                ++words;
        if (words && words == int(line.words.size()))
            return words;
    }
    line = {};
    return 0;
}

AF_EXPORT(glance) void glance(float yaw, float pitch, float seconds)
{
    actor.glance({yaw / ToRadians, pitch / ToRadians}, seconds);
}
AF_EXPORT(flinch) void flinch(float strength)
{
    actor.flinch(strength);
}

AF_EXPORT(advance)
const float* advance(float dt, float joy, float anger, float sadness, float fear, float surprise, float disgust,
                     float energy, float unevenness, float attention, float yaw, float pitch, float carriedYaw,
                     float carriedPitch, float time)
{
    actor.mood = {joy, anger, sadness, fear, surprise, disgust};
    actor.energy = energy;
    actor.unevenness = unevenness;
    actor.attention = attention;
    actor.listener = {yaw / ToRadians, pitch / ToRadians};
    actor.carried = {carriedYaw / ToRadians, carriedPitch / ToRadians};
    af::Heard heard;
    if (time >= 0 && !listener.heard.empty())
    {
        constexpr float fps = float(af::Listener::Rate) / af::Listener::Hop;
        // Match native playback: compensate for network delay, then lead the sound by 30 ms.
        const int frame = int((time + .03f + af::Listener::Delay) * fps);
        heard = listener.heard[std::min(size_t(frame), listener.heard.size() - 1)];
    }
    else if (live.rate)
    {
        live.quiet += dt;
        if (live.quiet >= .25f)
            stop();
        else if (!listener.heard.empty())
            heard = listener.heard.back();
    }
    const af::Line* words = time >= 0 && !line.sounds.empty() ? &line : nullptr;
    if (!words)
        releaseBreath();
    else if (voiced(heard))
        awaitingVoice = false;
    else if (words->untilSpeech(time - dt) < .42f + dt)
        awaitingVoice = true;
    actor.advance(heard, dt, words, time);
    const af::Expression& e = actor.out;
    float* next = std::copy_n(e.shape, af::Shapes, output);
    *next++ = e.headYaw * ToRadians;
    *next++ = e.headPitch * ToRadians;
    *next++ = e.headRoll * ToRadians;
    *next++ = e.eyeYaw * ToRadians;
    *next++ = e.eyePitch * ToRadians;
    *next++ = e.breath;
    *next++ = heard.level;
    std::copy(heard.chance.begin(), heard.chance.end(), next);
    return output;
}
