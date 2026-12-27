#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>
namespace af
{
// What the mouth does for a sound. Sounds that look the same on the lips share one entry.
enum class Lip
{
    Rest,
    Closed, // m b p
    Tuck,   // f v
    Tongue, // th
    Ridge,  // t d n l
    Hiss,   // s z
    Hush,   // sh ch j
    Back,   // k g ng h
    Glide,  // w
    Curl,   // r
    Ah,
    Eh,
    Ee,
    Oh,
    Oo,
    Uh,
    Count
};
inline constexpr int Lips = int(Lip::Count);
struct Heard
{
    std::array<float, Lips> chance{1}; // adds up to 1
    float level = 0;                   // against the loudest moment so far, 0 to 1
};
// The weights, shared by everyone who speaks. See Content/Face/LIPS.md for what they were trained on.
struct Ear
{
    struct Layer
    {
        int out = 0, in = 0, width = 0;
        std::vector<float> w, bias;
    };
    Layer layer[5];
    bool load(const void* data, size_t bytes)
    {
        const uint8_t *p = static_cast<const uint8_t*>(data), *const end = p + bytes;
        if (bytes < 4 || std::memcmp(p, "AFL1", 4) != 0)
            return false;
        p += 4;
        for (int n = 0; n < 5; ++n)
        {
            int32_t d[3];
            if (end - p < 12)
                return false;
            std::memcpy(d, p, 12);
            p += 12;
            Layer& l = layer[n];
            l.out = d[0];
            l.in = d[1];
            l.width = d[2];
            const bool fits = l.in == (n ? layer[n - 1].out : 26)
                              && l.width
                                     == (n == 0  ? 5
                                         : n < 4 ? 3
                                                 : 1)
                              && l.out == (n < 4 ? (n ? layer[0].out : l.out) : Lips);
            if (!fits || l.out < 1 || l.out > 512 || end - p < std::ptrdiff_t(l.out) * (8 + l.in * l.width))
                return false;
            std::vector<float> scale(l.out);
            l.bias.resize(l.out);
            std::memcpy(scale.data(), p, l.out * 4);
            std::memcpy(l.bias.data(), p + l.out * 4, l.out * 4);
            p += l.out * 8;
            l.w.resize(size_t(l.out) * l.in * l.width);
            for (int o = 0; o < l.out; ++o)
                for (int k = 0; k < l.in * l.width; ++k)
                    l.w[size_t(o) * l.in * l.width + k] = float(int8_t(*p++)) * scale[o];
        }
        return true;
    }
    bool ready() const { return !layer[4].w.empty(); }
};
// Any sample rate to the 16000 a Listener wants.
inline std::vector<float> resample(const float* x, int count, int rate)
{
    if (rate == 16000 || rate <= 0 || count <= 0)
        return std::vector<float>(x, x + std::max(count, 0));
    const double step = rate / 16000., wide = std::max(1., step) * 8;
    std::vector<float> y(size_t(count / step));
    for (size_t i = 0; i < y.size(); ++i)
    {
        const double at = double(i) * step;
        double sum = 0, total = 0;
        for (int k = std::max(0, int(std::ceil(at - wide))); k <= std::min(count - 1, int(at + wide)); ++k)
        {
            const double d = (k - at) / std::max(1., step), pi = 3.14159265358979;
            const double w =
                (std::fabs(d) < 1.e-9 ? 1 : std::sin(pi * d) / (pi * d)) * (.5 + .5 * std::cos(pi * d / 8));
            sum += w * x[k];
            total += w;
        }
        y[i] = float(total > 0 ? sum / total : 0);
    }
    return y;
}
// One voice. Give it sound as it comes; it says a hundred times a second which mouth shape it hears.
struct Listener
{
    static constexpr int Rate = 16000, Hop = 160;
    // An answer describes the sound this long ago, because a little of what follows is needed to tell.
    static constexpr float Delay = .06f;
    std::vector<Heard> heard; // everything so far, or since clear()

    explicit Listener(const Ear& e) : ear(&e) { reset(); }
    void reset()
    {
        // Frame 0 is centred on the first sample.
        sound.assign(Window / 2 + 1, 0.f);
        heard.clear();
        for (int n = 0; n < 4; ++n)
            past[n].assign(size_t(ear->layer[n].in) * Depth, 0.f);
        at = 0;
        top = 1.e-4f;
    }
    // Mono, 16000 samples a second.
    void feed(const float* x, int count)
    {
        sound.insert(sound.end(), x, x + count);
        size_t from = 0;
        for (; from + Window + 1 <= sound.size(); from += Hop)
            frame(&sound[from]);
        sound.erase(sound.begin(), sound.begin() + std::ptrdiff_t(from));
    }

private:
    static constexpr int Window = 400, Size = 512, Bands = 26, Depth = 16;
    struct Tables
    {
        float window[Window], sine[Size / 2], cosine[Size / 2];
        int first[Bands];
        std::vector<float> band[Bands];
        Tables()
        {
            const float tau = 6.283185307f;
            for (int i = 0; i < Window; ++i)
                window[i] = .5f - .5f * std::cos(tau * float(i) / Window);
            for (int i = 0; i < Size / 2; ++i)
            {
                sine[i] = -std::sin(tau * float(i) / Size);
                cosine[i] = std::cos(tau * float(i) / Size);
            }
            auto mel = [](double f) { return 1127 * std::log(1 + f / 700); };
            double edge[Bands + 2];
            for (int i = 0; i < Bands + 2; ++i)
                edge[i] = 700 * (std::exp((mel(80) + (mel(7600) - mel(80)) * i / (Bands + 1)) / 1127) - 1);
            for (int b = 0; b < Bands; ++b)
            {
                first[b] = -1;
                for (int k = 0; k <= Size / 2; ++k)
                {
                    const double f = double(k) * Rate / Size,
                                 v = std::min((f - edge[b]) / (edge[b + 1] - edge[b]),
                                              (edge[b + 2] - f) / (edge[b + 2] - edge[b + 1]));
                    if (v <= 0)
                        continue;
                    if (first[b] < 0)
                        first[b] = k;
                    band[b].push_back(float(v));
                }
            }
        }
    };
    static const Tables& tables()
    {
        static const Tables t;
        return t;
    }
    void frame(const float* x)
    {
        const Tables& t = tables();
        float re[Size]{}, im[Size]{};
        for (int i = 0; i < Window; ++i)
        {
            int j = 0;
            for (int b = 0; b < 9; ++b)
                j |= ((i >> b) & 1) << (8 - b);
            re[j] = (x[i + 1] - .97f * x[i]) * t.window[i];
        }
        for (int n = 2; n <= Size; n *= 2)
            for (int s = 0; s < Size; s += n)
                for (int k = 0; k < n / 2; ++k)
                {
                    const float c = t.cosine[k * (Size / n)], d = t.sine[k * (Size / n)];
                    const int a = s + k, b = a + n / 2;
                    const float r = re[b] * c - im[b] * d, i = re[b] * d + im[b] * c;
                    re[b] = re[a] - r;
                    im[b] = im[a] - i;
                    re[a] += r;
                    im[a] += i;
                }
        float power[Bands], mean = 0;
        for (int b = 0; b < Bands; ++b)
        {
            float e = 1.e-6f;
            for (size_t k = 0; k < t.band[b].size(); ++k)
            {
                const int f = t.first[b] + int(k);
                e += t.band[b][k] * (re[f] * re[f] + im[f] * im[f]);
            }
            power[b] = e;
            mean += e / Bands;
        }
        // Forget a shout after a while, so a whisper that follows is still heard.
        top = std::max({mean, top * .9997f, 1.e-4f});
        std::vector<float> h(Bands), y;
        for (int b = 0; b < Bands; ++b)
            h[b] = std::clamp((std::log(power[b] / top) + 5) / 4, -3.f, 3.f);
        static constexpr int Step[4] = {1, 1, 2, 4};
        for (int n = 0; n < 5; ++n)
        {
            const Ear::Layer& l = ear->layer[n];
            y = l.bias;
            if (n < 4)
                std::copy(h.begin(), h.end(), past[n].begin() + std::ptrdiff_t(at % Depth) * l.in);
            for (int k = 0; k < l.width; ++k)
            {
                const float* in =
                    n < 4 ? &past[n][size_t((at + Depth * 4 - (l.width - 1 - k) * Step[n]) % Depth) * l.in]
                          : h.data();
                for (int o = 0; o < l.out; ++o)
                {
                    const float* w = &l.w[(size_t(o) * l.width + k) * l.in];
                    float sum = 0;
                    for (int i = 0; i < l.in; ++i)
                        sum += w[i] * in[i];
                    y[o] += sum;
                }
            }
            if (n < 4)
                for (int o = 0; o < l.out; ++o)
                    y[o] = std::tanh(y[o]) + (n ? h[o] : 0.f);
            h.swap(y);
        }
        at = (at + 1) % (Depth * 1024);
        Heard r;
        const float most = *std::max_element(h.begin(), h.end());
        float total = 0;
        for (int i = 0; i < Lips; ++i)
            total += r.chance[i] = std::exp(h[i] - most);
        for (float& c : r.chance)
            c /= total;
        // About 40 dB from top to bottom. Room noise before the first word is not a loud voice.
        r.level = std::clamp(1.05f + .11f * std::log(mean / std::max(top, .2f)), 0.f, 1.f);
        heard.push_back(r);
    }
    const Ear* ear;
    std::vector<float> sound, past[4];
    int at = 0;
    float top = 1.e-4f;
};
} // namespace af
