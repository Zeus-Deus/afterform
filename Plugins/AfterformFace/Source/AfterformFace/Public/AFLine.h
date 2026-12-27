#pragma once
#include <algorithm>
#include <cctype>
#include <cmath>
#include <map>
#include <string>
#include <vector>
#include "AFSpell.h"
namespace af
{
// Speech weights in the terms every face understands. 0 is a relaxed, closed mouth.
struct Mouth
{
    float jaw = 0, close = 0, funnel = 0, pucker = 0, stretch = 0, lower = 0, upper = 0, tuck = 0, press = 0;
    void add(const Mouth& m, float k)
    {
        jaw += m.jaw * k;
        close += m.close * k;
        funnel += m.funnel * k;
        pucker += m.pucker * k;
        stretch += m.stretch * k;
        lower += m.lower * k;
        upper += m.upper * k;
        tuck += m.tuck * k;
        press += m.press * k;
    }
};
inline const Mouth& mouth(Lip l)
{
    static const Mouth table[Lips] = {
        {},
        {.10f, .10f, 0, .04f, 0, 0, 0, .10f, .42f},
        {.07f, 0, 0, 0, .05f, 0, .16f, .50f, 0},
        {.13f, 0, 0, 0, .06f, .20f, .08f, 0, 0},
        {.12f, 0, 0, 0, .08f, .18f, .03f, 0, 0},
        {.045f, 0, .05f, 0, .22f, .30f, .12f, 0, 0},
        {.07f, 0, .42f, .12f, 0, .10f, .06f, 0, 0},
        {.15f, 0, 0, 0, .05f, .12f, .03f, 0, 0},
        {.06f, 0, .08f, .62f, 0, 0, 0, 0, 0},
        {.09f, 0, .20f, .26f, 0, .06f, .03f, 0, 0},
        {.34f, 0, 0, 0, .06f, .18f, .06f, 0, 0},
        {.22f, 0, 0, 0, .16f, .20f, .05f, 0, 0},
        {.09f, 0, 0, 0, .34f, .20f, .05f, 0, 0},
        {.21f, 0, .34f, .20f, 0, .04f, 0, 0, 0},
        {.08f, 0, .14f, .60f, 0, 0, 0, 0, 0},
        {.18f, 0, 0, 0, .05f, .12f, .02f, 0, 0},
    };
    return table[int(l)];
}
// The mouth for what was heard, without knowing the words.
inline Mouth mouth(const Heard& h)
{
    Mouth m;
    for (int i = 0; i < Lips; ++i)
        m.add(mouth(Lip(i)), h.chance[i]);
    return m;
}
struct Sounded
{
    Lip lip = Lip::Rest;
    float start = 0, end = 0;
    int word = -1;
};
// A line whose words are known. The text says which sounds come, the recording says when. This is
// what makes m, b, p, f and v close at the right moment; sound alone can only guess at those.
// Numbers may stay written as digits: they get their time from the words around them and their shapes from the
// sound.
struct Line
{
    std::vector<Sounded> sounds;
    std::vector<std::string> words;

    // Languages whose spelling is known: en, nl, fr, de, es, it, pt and pl. A region behind it, as in nl-BE, is
    // allowed and changes nothing.
    static bool knows(const std::string& language) { return english(language) || Spelling::of(language); }

    // Spelling to mouth shapes. It only has to be right about the lips, not the accent.
    // Write a word in braces to say it yourself with ARPAbet symbols: {S AH M}.
    static std::vector<Lip> spell(const std::string& word, const std::string& language = "en")
    {
        std::vector<Lip> out;
        for (const Said& s : say(word, language, false))
            out.push_back(s.lip);
        return out;
    }

    // `heard` is what a Listener made of the whole recording. False if the language or its script is not known
    // here, or if there are more words than sound: use what was heard on its own then.
    bool align(const std::string& text, const std::vector<Heard>& heard, const std::string& language = "en")
    {
        sounds.clear();
        words.clear();
        struct Slot
        {
            Lip lip = Lip::Rest;
            int word = -1;
            bool optional = true;
            float open = 0; // a number: this long or so, and it may sound like anything
        };
        std::vector<Token> token;
        if (!knows(language) || !split(text, token))
            return false;
        std::vector<Slot> slot(1);
        for (int i = 0; i < int(token.size()); ++i)
        {
            words.push_back(token[i].text);
            if (token[i].digits)
                slot.push_back({Lip::Uh, i, false, .28f * float(token[i].digits)});
            else
                for (const Said& s : say(token[i].text, language, i + 1 < int(token.size()) && token[i + 1].vowel))
                    slot.push_back({s.lip, i, s.maybe});
            slot.push_back({}); // people may pause between any two words
        }
        constexpr float step = float(Listener::Hop) / Listener::Rate;
        const int late = int(Listener::Delay / step + .5f), T = int(heard.size()) - late, N = int(slot.size());
        if (T < 2 || N < 3)
            return false;
        // Cheapest way to lay the sounds over the recording, each with a believable length.
        std::vector<std::vector<float>> sum(N, std::vector<float>(T + 1));
        for (int n = 0; n < N; ++n)
            for (int t = 0; t < T; ++t)
            {
                const Heard& h = heard[size_t(t + late)];
                sum[n][t + 1] = sum[n][t] + (slot[n].open > 0 ? 2 * h.chance[0] - .5f : miss(slot[n].lip, h));
            }
        constexpr float Far = 1.e9f;
        std::vector<std::vector<float>> best(N + 1, std::vector<float>(T + 1, Far));
        std::vector<std::vector<int>> from(N + 1, std::vector<int>(T + 1, -1));
        best[0][0] = 0;
        for (int n = 0; n < N; ++n)
        {
            const bool rest = slot[n].lip == Lip::Rest, open = slot[n].open > 0;
            const float usual = open ? slot[n].open : usually(slot[n].lip);
            // A pause costs the same however long it is, so only its cheapest beginning matters.
            const int settled = int(.08f / step + .5f);
            const int most = rest   ? settled - 1
                             : open ? int((slot[n].open * 3 + .4f) / step)
                                    : std::max(2, int(.42f / step)),
                      least = std::max(1, int((open ? .12f : .025f) / step));
            float lowest = Far;
            int began = -1;
            for (int t = 0; t <= T; ++t)
            {
                if (const int s = t - settled; rest && s >= 0)
                {
                    if (best[n][s] < Far && best[n][s] - sum[n][s] * .5f < lowest)
                    {
                        lowest = best[n][s] - sum[n][s] * .5f;
                        began = s;
                    }
                    if (const float cost = lowest + sum[n][t] * .5f + .15f; began >= 0 && cost < best[n + 1][t])
                    {
                        best[n + 1][t] = cost;
                        from[n + 1][t] = began;
                    }
                }
                if (best[n][t] >= Far)
                    continue;
                if (slot[n].optional && best[n][t] < best[n + 1][t])
                {
                    best[n + 1][t] = best[n][t];
                    from[n + 1][t] = t;
                }
                for (int e = t + least; e <= std::min(T, t + most); ++e)
                {
                    const float length = (e - t) * step, r = std::log(length / usual);
                    const float cost = best[n][t] + (sum[n][e] - sum[n][t]) * .5f + (rest ? .8f : .32f * r * r);
                    if (cost < best[n + 1][e])
                    {
                        best[n + 1][e] = cost;
                        from[n + 1][e] = t;
                    }
                }
            }
        }
        if (best[N][T] >= Far)
            return false;
        for (int n = N, t = T; n > 0; --n)
        {
            const int s = from[n][t];
            if (s < t && slot[n - 1].open > 0)
                listen(heard, late, s, t, slot[n - 1].word);
            else if (s < t)
                sounds.push_back({slot[n - 1].lip, s * step, t * step, slot[n - 1].word});
            t = s;
        }
        std::reverse(sounds.begin(), sounds.end());
        return true;
    }
    // The mouth at a moment. Neighbouring sounds overlap, because lips start moving for the next one early.
    Mouth at(float t) const
    {
        Mouth m;
        float total = 0;
        for (const Sounded& s : sounds)
        {
            const bool lips = s.lip == Lip::Closed || s.lip == Lip::Tuck;
            const bool round = s.lip == Lip::Oo || s.lip == Lip::Glide || s.lip == Lip::Oh;
            const float lead = lips ? .055f : round ? .11f : .075f, tail = lips ? .05f : .07f;
            if (t < s.start - lead || t > s.end + tail)
                continue;
            const float in = std::clamp((t - s.start + lead) / (2 * lead), 0.f, 1.f),
                        out = std::clamp((s.end + tail - t) / (2 * tail), 0.f, 1.f);
            // Lips that must meet win over whatever stands next to them.
            const float k = in * in * (3 - 2 * in) * out * out * (3 - 2 * out)
                            * (lips                  ? 3.2f
                               : s.lip == Lip::Ridge ? .7f
                                                     : 1.f);
            m.add(mouth(s.lip), k);
            total += k;
        }
        Mouth r;
        if (total > 1.e-4f)
            r.add(m, 1 / std::max(total, .35f));
        return r;
    }
    // Seconds until the next word after a pause, or a large number. For the breath before speaking.
    float untilSpeech(float t) const
    {
        for (size_t i = 0; i < sounds.size(); ++i)
            if (sounds[i].word >= 0 && sounds[i].start >= t
                && (i == 0 || (sounds[i - 1].word < 0 && sounds[i - 1].end - sounds[i - 1].start > .25f)))
                return sounds[i].start - t;
        return 1.e6f;
    }

private:
    static bool english(const std::string& l)
    {
        return l.size() >= 2 && (l[0] | 32) == 'e' && (l[1] | 32) == 'n'
               && (l.size() == 2 || l[2] == '-' || l[2] == '_');
    }
    static std::vector<Said> say(const std::string& word, const std::string& language, bool vowelNext)
    {
        std::vector<Said> out;
        std::u32string w;
        if (word.empty() || !Spelling::read(word, w))
            return out;
        if (const Spelling* rules = word[0] == '{' ? nullptr : Spelling::of(language))
            return rules->say(w, vowelNext);
        std::string plain;
        for (char32_t c : w)
            if (c == 0xe9) // é keeps its sound at the end of a word, as in café
                plain += "ay";
            else if (const char32_t b = Spelling::bare(c); b < 128)
                plain += char(b);
        for (Lip l : word[0] == '{' || english(language) ? spellEnglish(plain) : std::vector<Lip>())
            out.push_back({l, false});
        return out;
    }
    static std::vector<Lip> spellEnglish(const std::string& word)
    {
        std::vector<Lip> out;
        if (!word.empty() && word[0] == '{')
        {
            std::string sym;
            for (char c : word)
                if (std::isalpha((unsigned char)c))
                    sym += char(std::toupper((unsigned char)c));
                else if (!sym.empty())
                {
                    sound(sym, out);
                    sym.clear();
                }
            return out;
        }
        std::string w;
        for (char c : word)
            if (std::isalpha((unsigned char)c))
                w += char(std::tolower((unsigned char)c));
        // Everyday words that English spells against its own rules.
        static const std::map<std::string, const char*> odd = {{"i", "AY"},
                                                               {"im", "AY M"},
                                                               {"ill", "AY L"},
                                                               {"ive", "AY V"},
                                                               {"id", "AY D"},
                                                               {"a", "AH"},
                                                               {"the", "DH AH"},
                                                               {"to", "T UW"},
                                                               {"do", "D UW"},
                                                               {"you", "Y UW"},
                                                               {"your", "Y AO R"},
                                                               {"youre", "Y AO R"},
                                                               {"who", "HH UW"},
                                                               {"two", "T UW"},
                                                               {"know", "N OW"},
                                                               {"no", "N OW"},
                                                               {"so", "S OW"},
                                                               {"go", "G OW"},
                                                               {"dont", "D OW N T"},
                                                               {"wont", "W OW N T"},
                                                               {"what", "W AH T"},
                                                               {"was", "W AH Z"},
                                                               {"of", "AH V"},
                                                               {"some", "S AH M"},
                                                               {"come", "K AH M"},
                                                               {"one", "W AH N"},
                                                               {"done", "D AH N"},
                                                               {"money", "M AH N IY"},
                                                               {"give", "G IH V"},
                                                               {"have", "HH AE V"},
                                                               {"are", "AA R"},
                                                               {"were", "W ER"},
                                                               {"there", "DH EH R"},
                                                               {"their", "DH EH R"},
                                                               {"they", "DH EY"},
                                                               {"said", "S EH D"},
                                                               {"gonna", "G AH N AH"},
                                                               {"wanna", "W AA N AH"},
                                                               {"going", "G OW IH NG"},
                                                               {"right", "R AY T"},
                                                               {"my", "M AY"},
                                                               {"by", "B AY"},
                                                               {"why", "W AY"},
                                                               {"me", "M IY"},
                                                               {"be", "B IY"},
                                                               {"he", "HH IY"},
                                                               {"she", "SH IY"},
                                                               {"we", "W IY"},
                                                               {"people", "P IY P AH L"},
                                                               {"could", "K UH D"},
                                                               {"would", "W UH D"},
                                                               {"should", "SH UH D"},
                                                               {"love", "L AH V"},
                                                               {"move", "M UW V"},
                                                               {"put", "P UH T"},
                                                               {"hello", "HH AH L OW"},
                                                               {"eyes", "AY Z"},
                                                               {"any", "EH N IY"},
                                                               {"over", "OW V ER"},
                                                               {"only", "OW N L IY"},
                                                               {"hour", "AW ER"},
                                                               {"world", "W ER L D"}};
        if (const auto it = odd.find(w); it != odd.end())
        {
            std::string sym;
            for (const char* c = it->second;; ++c)
                if (*c && *c != ' ')
                    sym += *c;
                else
                {
                    sound(sym, out);
                    sym.clear();
                    if (!*c)
                        break;
                }
            return out;
        }
        struct Rule
        {
            const char *letters, *say;
        };
        // Longest first.
        static const Rule rules[] = {
            {"ough", "AO"},  {"augh", "AO"},  {"eigh", "EY"}, {"tion", "SH AH N"}, {"sion", "SH AH N"},
            {"igh", "AY"},   {"tch", "CH"},   {"sch", "S K"}, {"air", "EH R"},     {"ear", "IH R"},
            {"oor", "AO R"}, {"our", "AW R"}, {"ch", "CH"},   {"sh", "SH"},        {"th", "TH"},
            {"ph", "F"},     {"wh", "W"},     {"wr", "R"},    {"kn", "N"},         {"gh", ""},
            {"ck", "K"},     {"ng", "NG"},    {"qu", "K W"},  {"ee", "IY"},        {"ea", "IY"},
            {"oo", "UW"},    {"ou", "AW"},    {"ow", "OW"},   {"oa", "OW"},        {"oi", "OY"},
            {"oy", "OY"},    {"ai", "EY"},    {"ay", "EY"},   {"ey", "IY"},        {"au", "AO"},
            {"aw", "AO"},    {"ew", "UW"},    {"ie", "IY"},   {"ar", "AA R"},      {"er", "ER"},
            {"ir", "ER"},    {"ur", "ER"},    {"or", "AO R"}, {"b", "B"},          {"c", "K"},
            {"d", "D"},      {"f", "F"},      {"g", "G"},     {"h", "HH"},         {"j", "JH"},
            {"k", "K"},      {"l", "L"},      {"m", "M"},     {"n", "N"},          {"p", "P"},
            {"q", "K"},      {"r", "R"},      {"s", "S"},     {"t", "T"},          {"v", "V"},
            {"w", "W"},      {"x", "K S"},    {"z", "Z"}};
        auto vowel = [](char c) { return c == 'a' || c == 'e' || c == 'i' || c == 'o' || c == 'u' || c == 'y'; };
        for (size_t i = 0; i < w.size();)
        {
            const char* say = nullptr;
            size_t n = 1;
            for (const Rule& r : rules)
                if (const size_t len = std::char_traits<char>::length(r.letters); w.compare(i, len, r.letters) == 0)
                {
                    say = r.say;
                    n = len;
                    break;
                }
            const bool last = i + 1 == w.size();
            if (!say)
            {
                // A vowel before one consonant and a final e says its own name.
                const bool longer = i + 2 < w.size() && !vowel(w[i + 1]) && w[i + 2] == 'e' && w[i + 1] != 'x';
                switch (w[i])
                {
                case 'a':
                    say = longer ? "EY" : last ? "AH" : "AE";
                    break;
                case 'e':
                    say = last && out.size() > 1 ? "" : longer ? "IY" : last ? "IY" : "EH";
                    break;
                case 'i':
                    say = longer ? "AY" : last ? "IY" : "IH";
                    break;
                case 'o':
                    say = longer || last ? "OW" : "AA";
                    break;
                case 'u':
                    say = longer || last ? "UW" : "AH";
                    break;
                case 'y':
                    say = i == 0 ? "Y" : last && out.size() < 3 ? "AY" : "IY";
                    break;
                default:
                    say = "";
                }
            }
            else if (n == 1 && w[i] == 'c' && !last && (w[i + 1] == 'e' || w[i + 1] == 'i' || w[i + 1] == 'y'))
                say = "S";
            else if (n == 1 && !last && w[i] == w[i + 1])
                n = 2; // a doubled letter is one sound
            std::string sym;
            for (const char* c = say;; ++c)
                if (*c && *c != ' ')
                    sym += *c;
                else
                {
                    sound(sym, out);
                    sym.clear();
                    if (!*c)
                        break;
                }
            i += n;
        }
        return out;
    }
    struct Token
    {
        std::string text;
        int digits = 0;     // more than none: a number, whose words are not written out
        bool vowel = false; // starts with one
    };
    // False if some of it is in letters this cannot read, or is not UTF-8.
    static bool split(const std::string& text, std::vector<Token>& out)
    {
        Token now;
        bool brace = false;
        auto done = [&]
        {
            if (std::u32string w; !now.text.empty() && Spelling::read(now.text, w))
            {
                size_t i = 0;
                while (i < w.size() && Spelling::quote(w[i]))
                    ++i;
                now.vowel = i < w.size() && (Spelling::vowel(w[i]) || w[i] == 'h');
                if (i < w.size())
                    out.push_back(now);
            }
            now = {};
        };
        for (size_t i = 0; i < text.size();)
        {
            size_t n = 1;
            while (i + n < text.size() && (uint8_t(text[i + n]) & 0xc0) == 0x80)
                ++n;
            const std::string letter = text.substr(i, n);
            std::u32string read;
            if (!Spelling::read(letter, read))
                return false;
            const char32_t c = read.empty() ? U'\'' : read[0];
            i += n;
            if (c == '{')
                done();
            brace = c == '{' || (brace && c != '}');
            const bool digit = c >= '0' && c <= '9';
            const bool within = now.digits && i < text.size() && text[i] >= '0' && text[i] <= '9'
                                && (c == '.' || c == ',' || c == ':' || c == '/');
            if (brace || c == '}' || Spelling::latin(c) || Spelling::quote(c) || digit || within)
            {
                now.text += letter;
                now.digits += digit && !brace;
            }
            else if (c == '%' || c == 0x20ac || c == '$' || c == 0xa3)
            {
                // Said after the number, wherever it is written.
                now.text += letter;
                now.digits += 2;
            }
            else if (Spelling::silent(c))
                done();
            else
                return false;
            if (c == '}')
                done();
        }
        done();
        return true;
    }
    // What a stretch sounds like when nobody wrote down its words. Last sound first.
    void listen(const std::vector<Heard>& heard, int late, int from, int to, int word)
    {
        constexpr float step = float(Listener::Hop) / Listener::Rate;
        auto lip = [&](int t)
        {
            const auto& c = heard[size_t(t + late)].chance;
            return Lip(std::max_element(c.begin(), c.end()) - c.begin());
        };
        for (int e = to; e > from;)
        {
            const Lip l = lip(e - 1);
            int s = e - 1;
            while (s > from && (lip(s - 1) == l || e - s < 3))
                --s;
            sounds.push_back({l, s * step, e * step, word});
            e = s;
        }
    }
    static void sound(const std::string& s, std::vector<Lip>& out)
    {
        static const std::map<std::string, std::vector<Lip>> say = {
            {"M", {Lip::Closed}},       {"B", {Lip::Closed}},       {"P", {Lip::Closed}},
            {"F", {Lip::Tuck}},         {"V", {Lip::Tuck}},         {"TH", {Lip::Tongue}},
            {"DH", {Lip::Tongue}},      {"T", {Lip::Ridge}},        {"D", {Lip::Ridge}},
            {"N", {Lip::Ridge}},        {"L", {Lip::Ridge}},        {"S", {Lip::Hiss}},
            {"Z", {Lip::Hiss}},         {"SH", {Lip::Hush}},        {"ZH", {Lip::Hush}},
            {"CH", {Lip::Hush}},        {"JH", {Lip::Hush}},        {"K", {Lip::Back}},
            {"G", {Lip::Back}},         {"NG", {Lip::Back}},        {"HH", {Lip::Back}},
            {"W", {Lip::Glide}},        {"Y", {Lip::Ee}},           {"R", {Lip::Curl}},
            {"ER", {Lip::Curl}},        {"AA", {Lip::Ah}},          {"AE", {Lip::Ah}},
            {"AH", {Lip::Uh}},          {"EH", {Lip::Eh}},          {"IH", {Lip::Eh}},
            {"IY", {Lip::Ee}},          {"AO", {Lip::Oh}},          {"UW", {Lip::Oo}},
            {"UH", {Lip::Oo}},          {"AY", {Lip::Ah, Lip::Ee}}, {"EY", {Lip::Eh, Lip::Ee}},
            {"OW", {Lip::Oh, Lip::Oo}}, {"AW", {Lip::Ah, Lip::Oo}}, {"OY", {Lip::Oh, Lip::Ee}}};
        if (const auto it = say.find(s); it != say.end())
            out.insert(out.end(), it->second.begin(), it->second.end());
    }
    static float usually(Lip l)
    {
        switch (l)
        {
        case Lip::Closed:
            return .07f;
        case Lip::Tuck:
        case Lip::Tongue:
        case Lip::Ridge:
            return .06f;
        case Lip::Hiss:
        case Lip::Hush:
            return .10f;
        case Lip::Back:
        case Lip::Curl:
        case Lip::Glide:
            return .07f;
        default:
            return .10f;
        }
    }
    // How badly a moment of sound fits a mouth shape. Common shapes are not favoured over rare ones.
    static float miss(Lip l, const Heard& h)
    {
        static constexpr float Usual[Lips] = {.18f, .05f, .03f, .02f, .16f, .08f, .02f, .06f,
                                              .02f, .06f, .06f, .08f, .07f, .02f, .03f, .06f};
        return std::log(Usual[int(l)] / std::max(h.chance[size_t(l)], 1.e-3f));
    }
};
} // namespace af
