#undef NDEBUG
#include <cassert>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include "AFPerformance.h"
#include "AFRigs.h"
using namespace af;
// What a perfect ear would report: one shape at a time, with the network's delay.
static std::vector<Heard> script(const std::vector<std::pair<Lip, float>>& parts)
{
    std::vector<Heard> out(size_t(Listener::Delay * 100 + .5f));
    for (Heard& h : out)
        h.chance[0] = 1;
    for (auto [lip, seconds] : parts)
        for (int i = 0; i < int(seconds * 100 + .5f); ++i)
        {
            Heard h;
            for (int k = 0; k < Lips; ++k)
                h.chance[k] = k == int(lip) ? .91f : .006f;
            h.level = lip == Lip::Rest ? 0.f : .8f;
            out.push_back(h);
        }
    return out;
}
// Mouth shapes as letters: M closed, F tucked, T ridge, S hiss, X hush, K back, W glide, then the vowels.
static std::string lips(const std::string& word, const std::string& language)
{
    std::string s;
    for (Lip l : Line::spell(word, language))
        s += Spelling::Letters[int(l)];
    return s;
}
static float starts(const Line& line, int word)
{
    for (const Sounded& s : line.sounds)
        if (s.word == word)
            return s.start;
    return -1;
}
int main()
{
    // The network loads whole or not at all, and hears nothing in silence.
    std::ifstream in("Content/Face/Lips.aff", std::ios::binary);
    const std::vector<char> data{std::istreambuf_iterator<char>(in), {}};
    Ear ear, broken;
    assert(ear.load(data.data(), data.size()) && ear.ready());
    assert(!broken.load(data.data(), data.size() / 2));
    Listener none(ear);
    const std::vector<float> silence(16000);
    none.feed(silence.data(), int(silence.size()));
    assert(!none.heard.empty() && none.heard.back().level < .05f);
    // Sound may arrive in any pieces.
    std::vector<float> buzz(16000);
    for (size_t i = 0; i < buzz.size(); ++i)
        buzz[i] = .2f * std::sin(float(i) * .05f) + .1f * std::sin(float(i) * .29f);
    Listener whole(ear), pieces(ear);
    whole.feed(buzz.data(), 16000);
    for (int i = 0; i < 16000; i += 137)
        pieces.feed(buzz.data() + i, std::min(137, 16000 - i));
    assert(whole.heard.size() == pieces.heard.size());
    for (size_t i = 0; i < whole.heard.size(); ++i)
        for (int k = 0; k < Lips; ++k)
            assert(std::fabs(whole.heard[i].chance[k] - pieces.heard[i].chance[k]) < 1.e-4f);
    // 48 kHz keeps its pitch and length.
    std::vector<float> high(48000);
    for (size_t i = 0; i < high.size(); ++i)
        high[i] = std::sin(6.2831853f * 440 * float(i) / 48000);
    const auto low = resample(high.data(), 48000, 48000);
    assert(low.size() == 16000);
    for (size_t i = 100; i < 15900; ++i)
        assert(std::fabs(low[i] - std::sin(6.2831853f * 440 * float(i) / 16000)) < .01f);

    // Words land where they were said, and lips are together in the middle of an m.
    const auto heard = script({{Lip::Rest, .30f},
                               {Lip::Closed, .08f},
                               {Lip::Uh, .10f},
                               {Lip::Ridge, .06f},
                               {Lip::Ee, .16f},
                               {Lip::Rest, .50f},
                               {Lip::Curl, .07f},
                               {Lip::Ah, .12f},
                               {Lip::Ee, .08f},
                               {Lip::Ridge, .06f},
                               {Lip::Rest, .30f}});
    Line line;
    assert(line.align("Money, right!", heard) && line.words.size() == 2);
    assert(std::fabs(starts(line, 0) - .30f) < .03f && std::fabs(starts(line, 1) - 1.20f) < .03f);
    assert(line.at(.34f).press > .25f && line.at(.34f).jaw < line.at(.43f).jaw && line.at(.95f).jaw < .01f);
    assert(!Line().align("", heard));
    // A number keeps its place and its neighbours, though nobody wrote down how it is said.
    const auto priced = script({{Lip::Rest, .30f},
                                {Lip::Closed, .08f},
                                {Lip::Uh, .10f},
                                {Lip::Ridge, .06f},
                                {Lip::Ee, .16f},
                                {Lip::Ridge, .07f},
                                {Lip::Glide, .07f},
                                {Lip::Eh, .08f},
                                {Lip::Ridge, .12f},
                                {Lip::Ee, .10f},
                                {Lip::Curl, .07f},
                                {Lip::Ah, .12f},
                                {Lip::Ee, .08f},
                                {Lip::Ridge, .06f},
                                {Lip::Rest, .30f}});
    for (const char* text : {"Money 20 right!", "Money: 20% right"})
        assert(line.align(text, priced) && line.words.size() == 3 && std::fabs(starts(line, 0) - .30f) < .03f
               && std::fabs(starts(line, 1) - .70f) < .08f && std::fabs(starts(line, 2) - 1.14f) < .08f);
    assert(line.align("20", priced) && line.words.size() == 1);

    // Other languages close, tuck and round the lips where their own spelling says so.
    const struct
    {
        const char *language, *word, *lips;
    } known[] = {{"nl", "vrouw", "FTau"},
                 {"nl", "schip", "SKeM"},
                 {"nl", "goedemorgen", "KuTeMoTK@T"},
                 {"nl", "België", "MeTKi@"},
                 {"nl", "'t", "@T"},
                 {"nl", "bijzonder", "MiSoTT@T"},
                 {"fr", "beaucoup", "MoKu"},
                 {"fr", "aujourd’hui", "oXuKTWi"},
                 {"fr", "l’eau", "To"},
                 {"fr", "garçon", "KaKSo"},
                 {"fr", "maman", "MaMa"},
                 {"fr", "ÊTRE", "eTK@"},
                 {"de", "Straße", "XTKaS@"},
                 {"de", "schön", "XuT"},
                 {"es", "mañana", "MaTaTa"},
                 {"es", "guerra", "KeTa"},
                 {"it", "perché", "MeTKe"},
                 {"it", "bacio", "MaXo"},
                 {"pt", "não", "T@u"},
                 {"pt", "filho", "FiTu"},
                 {"pl", "żółw", "XuWF"},
                 {"pl", "chłopiec", "KWoMieTS"},
                 {"en", "money", "M@Ti"},
                 {"en", "café", "KaFei"}};
    for (const auto& k : known)
        if (lips(k.word, k.language) != k.lips)
        {
            printf("%s %s: %s, not %s\n", k.language, k.word, lips(k.word, k.language).c_str(), k.lips);
            assert(false);
        }
    assert(lips("nl-dummy", "nl").size() && lips("mama", "nl-BE") == "MaMa" && lips("mama", "NL") == "MaMa");
    // An accent may be part of the letter or follow it, and capitals have them too.
    assert(lips("e\u0301te\u0301", "fr") == lips("été", "fr") && lips("ÉTÉ", "fr") == lips("été", "fr"));
    // {M AH M} means the same everywhere.
    assert(lips("{M AH M}", "fr") == "M@M");
    const auto bonjour = script({{Lip::Rest, .30f},
                                 {Lip::Closed, .08f},
                                 {Lip::Oh, .10f},
                                 {Lip::Hush, .10f},
                                 {Lip::Oo, .10f},
                                 {Lip::Back, .07f},
                                 {Lip::Rest, .40f},
                                 {Lip::Eh, .10f},
                                 {Lip::Ridge, .06f},
                                 {Lip::Eh, .12f},
                                 {Lip::Rest, .30f}});
    assert(line.align("« Bonjour… été ! » 😀", bonjour, "fr") && line.words.size() == 2 && line.words[1] == "été");
    assert(std::fabs(starts(line, 0) - .30f) < .03f && std::fabs(starts(line, 1) - 1.15f) < .03f);
    // What it cannot read it does not guess at, so that the sound is used instead.
    for (const char* text :
         {"Привет", "こんにちは", "你好", "नमस्ते", "مرحبا", "Γειά", "Bonjour Привет", "\xff\xfe", "caf\xe9"})
        assert(!line.align(text, bonjour, "fr") && line.sounds.empty() && line.words.empty());
    for (const char* language : {"", "ja", "e", "english", "xx-FR"})
        assert(!Line::knows(language) && !line.align("Bonjour", bonjour, language) && line.sounds.empty());
    // Any text at all, whole or cut in the middle of a letter, is safe.
    const std::string odd = "’ {} {M 3,5% €2 l’été œuf ÿ ß {AH} - ñ";
    for (const char* language : {"en", "nl", "fr", "de", "es", "it", "pt", "pl"})
        for (size_t i = 0; i <= odd.size(); ++i)
            line.align(odd.substr(i), bonjour, language), line.align(odd.substr(0, i), bonjour, language);

    // A minute of everything at once stays in range, and does not depend on the frame rate.
    for (float fps : {24.f, 60.f, 144.f})
    {
        Performer p(5);
        int blinks = 0;
        bool shut = false;
        for (int i = 0; i < int(60 * fps); ++i)
        {
            const float t = float(i) / fps;
            p.mood = {t > 40 ? 1.f : 0.f, 0, t < 20 ? 1.f : 0.f, 0, 0, 0};
            const Heard& h = heard[size_t(t * 100) % heard.size()];
            p.advance(h, 1 / fps);
            for (float x : p.out.shape)
                assert(std::isfinite(x) && x >= 0 && x <= 1);
            assert(std::fabs(p.out.headYaw) < 40 && std::fabs(p.out.eyeYaw) <= 32);
            const bool now = p.out[Shape::EyeBlinkL] > .8f;
            blinks += now && !shut;
            shut = now;
        }
        printf("%.0f fps: %d blinks in a minute\n", fps, blinks);
        assert(blinks > 8 && blinks < 36);
    }
    // A glance to the character's right turns eyes and head that way, then both come back.
    Performer g(5);
    g.attention = 1;
    const Heard quiet = heard[0];
    for (int i = 0; i < 60; ++i)
        g.advance(quiet, 1 / 60.f);
    g.glance({-30, 0}, .8f);
    for (int i = 0; i < 42; ++i)
        g.advance(quiet, 1 / 60.f);
    assert(g.out.headYaw < -8 && g.out[Shape::EyeLookOutR] > .1f && g.out[Shape::EyeLookOutL] == 0);
    // Told to pay attention, a speaker stays with the listener most of the time. Told not to, less so.
    auto stays = [&](float attention)
    {
        Performer p(9);
        p.attention = attention;
        int with = 0;
        for (int i = 0; i < 7200; ++i)
        {
            p.advance(heard[size_t(i / .6f) % heard.size()], 1 / 60.f);
            with += std::hypot(p.out.headYaw + p.out.eyeYaw, p.out.headPitch + p.out.eyePitch) < 6;
        }
        return float(with) / 7200;
    };
    printf("with the listener: %.0f%% attentive, %.0f%% absent\n", 100 * stays(1), 100 * stays(0));
    assert(stays(1) > .75f && stays(0) < stays(1) - .25f);
    // Whatever the game's animation does with the head, the eyes stay with the listener.
    for (float turned : {-25.f, 0.f, 20.f})
    {
        Performer p(5);
        p.carried = {turned, 6};
        float off = 0;
        int calm = 0;
        for (int i = 0; i < 1800; ++i)
        {
            p.advance(quiet, 1 / 60.f);
            const float yaw = turned + p.out.headYaw + p.out.eyeYaw;
            calm += std::fabs(yaw) < 4;
            off = std::max(off, std::fabs(p.out.eyeYaw));
        }
        assert(calm > 1000 && off <= 32);
    }
    // A MetaHuman's controls: every shape reaches one, and each side stays on its side.
    for (int i = 0; i < Shapes; ++i)
    {
        Expression one;
        one.shape[i] = 1;
        int moved = 0;
        for (const Control& c : metaHuman())
            moved += c.of(one) > .3f;
        assert(moved > 0);
    }
    auto control = [&](const char* name, const Expression& e)
    {
        for (const Control& c : metaHuman())
            if (!std::strcmp(c.name, name))
                return c.of(e);
        assert(!"no such control");
        return 0.f;
    };
    assert(control("eyeLookRightL", g.out) > .1f && control("eyeLookRightR", g.out) > .1f);
    assert(control("eyeLookLeftL", g.out) == 0 && control("eyeLookLeftR", g.out) == 0);
    // Moods move the parts they should.
    auto feel = [&](Mood m)
    {
        Performer p(5);
        p.mood = m;
        for (int i = 0; i < 90; ++i)
            p.advance(quiet, 1 / 60.f);
        return p.out;
    };
    const Expression joy = feel({1}), anger = feel({0, 1}), sad = feel({0, 0, 1}), surprise = feel({0, 0, 0, 0, 1});
    assert(joy[Shape::MouthSmileL] > .5f && joy[Shape::MouthSmileL] != joy[Shape::MouthSmileR]);
    assert(anger[Shape::BrowDownL] > .6f && sad[Shape::BrowInnerUp] > .6f && sad[Shape::MouthFrownL] > .3f);
    assert(surprise[Shape::BrowOuterUpL] > .5f && surprise[Shape::JawOpen] > .15f);
    printf("PASS ear, words in eight languages, face\n");
}
