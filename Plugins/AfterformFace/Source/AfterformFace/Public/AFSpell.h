#pragma once
#include <cstdint>
#include <cstring>
#include <map>
#include <string>
#include <utility>
#include <vector>
#include "AFHear.h"
// Spelling to mouth shapes for languages other than English. The rules only have to be right about the lips:
// whether a mouth closes, opens or rounds, not which accent is speaking.
namespace af
{
struct Said
{
    Lip lip = Lip::Rest;
    bool maybe = false; // some speakers leave it out
};
struct Spelling
{
    // One letter per mouth shape, in the order of Lip. A ? behind it means that it may be left out.
    static constexpr const char* Letters = "_MFDTSXKWRaeiou@";

    // Text to letters without capitals. Accents that arrive as separate marks join their letter.
    // False if this is not proper UTF-8.
    static bool read(const std::string& text, std::u32string& out)
    {
        out.clear();
        for (size_t i = 0; i < text.size();)
        {
            const uint8_t c = uint8_t(text[i]);
            const int more = c < 0x80 ? 0 : c >> 5 == 6 ? 1 : c >> 4 == 14 ? 2 : c >> 3 == 30 ? 3 : -1;
            if (more < 0 || i + size_t(more) >= text.size())
                return false;
            char32_t u = more ? c & (0x3f >> more) : c;
            for (int k = 1; k <= more; ++k)
            {
                const uint8_t d = uint8_t(text[i + size_t(k)]);
                if (d >> 6 != 2)
                    return false;
                u = u << 6 | (d & 0x3f);
            }
            i += size_t(more) + 1;
            if (u == 0xad || (u >= 0x200b && u <= 0x200d) || u == 0x2060 || u == 0xfeff)
                continue; // invisible, and allowed inside a word
            if (u >= 0x300 && u < 0x370)
            {
                if (!out.empty())
                    out.back() = join(out.back(), u);
                continue;
            }
            out += lower(u);
        }
        return true;
    }
    static bool latin(char32_t c)
    {
        return (c >= 'a' && c <= 'z') || (c >= 0xc0 && c < 0x250 && c != 0xd7 && c != 0xf7)
               || (c >= 0x1e00 && c < 0x1f00);
    }
    // Punctuation, symbols and small pictures: nothing anyone says.
    static bool silent(char32_t c)
    {
        return c < 0xc0 || c == 0xd7 || c == 0xf7 || (c >= 0x2b0 && c < 0x300) || (c >= 0x2000 && c < 0x2c00)
               || (c >= 0x3000 && c < 0x3004) || (c >= 0x3008 && c < 0x3021) || (c >= 0xfe00 && c < 0xfe10)
               || (c >= 0x1f000 && c < 0x20000);
    }
    static bool quote(char32_t c) { return c == '\'' || c == 0x2019 || c == 0x2bc; }
    // The letter without its accent.
    static char32_t bare(char32_t c)
    {
        static const std::map<char32_t, char32_t> table = []
        {
            std::map<char32_t, char32_t> t;
            for (const char32_t* p = Joined; *p; p += 3)
                t[p[2]] = p[0];
            for (const char32_t* p = U"øoæeœeßsłlđdðdþtıiŋnħh"; *p; p += 2)
                t[p[0]] = p[1];
            return t;
        }();
        const auto it = table.find(c);
        return it == table.end() ? c : it->second;
    }

    // Rules for a language, or null. Only the first two letters count, so nl-BE is Dutch.
    static const Spelling* of(const std::string& language)
    {
        if (language.size() < 2 || (language.size() > 2 && language[2] != '-' && language[2] != '_'))
            return nullptr;
        const std::string code{char(language[0] | 32), char(language[1] | 32)};
        static const std::map<std::string, Spelling> all = build();
        const auto it = all.find(code);
        return it == all.end() ? nullptr : &it->second;
    }

    // `word` as read() returns it. A vowel at the start of the next word can wake a silent last letter.
    std::vector<Said> say(const std::u32string& word, bool vowelNext) const
    {
        std::vector<Said> out;
        std::u32string w;
        for (char32_t c : word)
            if (!quote(c))
                w += c;
        if (const auto it = odd.find(w); it != odd.end())
            return it->second;
        if (!splits)
        {
            spell(w, vowelNext, out);
            return out;
        }
        for (size_t i = 0; i < word.size();)
        {
            size_t e = i;
            while (e < word.size() && !quote(word[e]))
                ++e;
            const std::u32string part = word.substr(i, e - i);
            const bool elided = e < word.size();
            if (const auto it = odd.find(elided ? part + U'\'' : part); it != odd.end())
                out.insert(out.end(), it->second.begin(), it->second.end());
            else if (!part.empty())
                spell(part, elided || vowelNext, out);
            i = e + 1;
        }
        return out;
    }
    static bool vowel(char32_t c)
    {
        c = bare(c);
        return c == 'a' || c == 'e' || c == 'i' || c == 'o' || c == 'u' || c == 'y';
    }

private:
    // before(letters)after=lips. In before and after: _ edge of the word, ~ edge with a vowel to follow,
    // V vowel, C consonant, E e or i or y, L l or r, * anything after an earlier vowel. The first that fits wins.
    struct Rule
    {
        std::u32string before, letters, after;
        std::vector<Said> say;
    };
    std::map<char32_t, std::vector<Rule>> rules;
    std::map<std::u32string, std::vector<Said>> odd;
    bool splits = false; // l'amour is two words said as one

    // Pairs of letter, mark, result.
    static constexpr const char32_t* Joined =
        U"a\u0300àa\u0301áa\u0302âa\u0303ãa\u0308äa\u030aåa\u0328ąa\u0306ăa\u0304āc\u0327çc\u0301ćc\u030cčd\u030cď"
        U"e\u0300èe\u0301ée\u0302êe\u0308ëe\u0328ęe\u030cěe\u0304ēe\u0307ėe\u0303ẽg\u0306ği\u0300ìi\u0301íi\u0302îi"
        U"\u0308ïi"
        U"\u0304īi\u0303ĩl\u0301ĺl\u030cľn\u0303ñn\u0301ńn\u030cňo\u0300òo\u0301óo\u0302ôo\u0303õo\u0308öo\u030bőo"
        U"\u0304ōr\u030cřs\u0301śs\u030cšs\u0327şt\u030cťu\u0300ùu\u0301úu\u0302ûu\u0308üu\u030aůu\u030bűu\u0304ūu"
        U"\u0303ũy"
        U"\u0301ýy\u0308ÿz\u0301źz\u030cžz\u0307ż";

    static char32_t join(char32_t c, char32_t mark)
    {
        for (const char32_t* p = Joined; *p; p += 3)
            if (p[0] == c && p[1] == mark)
                return p[2];
        return c;
    }
    static char32_t lower(char32_t c)
    {
        if (c < 0x80)
            return c >= 'A' && c <= 'Z' ? c + 32 : c;
        if (c >= 0xc0 && c <= 0xde && c != 0xd7)
            return c + 32;
        if (c == 0x130)
            return 'i';
        if (c == 0x178)
            return 0xff;
        if (c == 0x1e9e)
            return 0xdf;
        const bool low = (c >= 0x139 && c <= 0x148) || (c >= 0x179 && c <= 0x17e);
        const bool high = (c >= 0x100 && c <= 0x137) || (c >= 0x14a && c <= 0x177) || (c >= 0x1e00 && c < 0x1f00);
        return (low && c % 2 == 1) || (high && c % 2 == 0) ? c + 1 : c;
    }
    static bool soft(char32_t c)
    {
        c = bare(c);
        return c == 'e' || c == 'i' || c == 'y';
    }
    static bool fits(char32_t want, const std::u32string& w, std::ptrdiff_t i, bool vowelNext)
    {
        const bool edge = i < 0 || i >= std::ptrdiff_t(w.size());
        if (want == '_')
            return edge;
        if (want == '~')
            return edge && vowelNext;
        if (edge)
            return false;
        const char32_t c = w[size_t(i)];
        switch (want)
        {
        case 'V':
            return vowel(c);
        case 'C':
            return !vowel(c);
        case 'E':
            return soft(c);
        case 'L':
            return c == 'l' || c == 'r';
        default:
            return c == want;
        }
    }
    void spell(const std::u32string& w, bool vowelNext, std::vector<Said>& out) const
    {
        for (size_t i = 0; i < w.size();)
        {
            if (rule(w, i, w[i], vowelNext, out))
                continue;
            // A letter this language does not use sounds like the plain one.
            if (const char32_t plain = bare(w[i]); plain != w[i] && rule(w, i, plain, vowelNext, out))
                continue;
            ++i;
        }
    }
    bool rule(const std::u32string& w, size_t& i, char32_t key, bool vowelNext, std::vector<Said>& out) const
    {
        const auto it = rules.find(key);
        if (it == rules.end())
            return false;
        for (const Rule& r : it->second)
        {
            const size_t n = r.letters.size();
            if (n > 1 && w.compare(i, n, r.letters) != 0)
                continue;
            bool ok = true;
            std::ptrdiff_t at = std::ptrdiff_t(i) - 1;
            for (size_t k = r.before.size(); ok && k-- > 0; --at)
                if (r.before[k] == '*')
                {
                    ok = false;
                    for (std::ptrdiff_t j = at; j >= 0; --j)
                        ok = ok || vowel(w[size_t(j)]);
                }
                else
                    ok = fits(r.before[k], w, at, vowelNext);
            for (size_t k = 0; ok && k < r.after.size(); ++k)
                ok = fits(r.after[k], w, std::ptrdiff_t(i + n + k), vowelNext);
            if (!ok)
                continue;
            out.insert(out.end(), r.say.begin(), r.say.end());
            // A doubled consonant is one sound.
            const bool twice = n == 1 && !vowel(key) && i + 1 < w.size() && w[i + 1] == w[i];
            i += twice ? 2 : n;
            return true;
        }
        return false;
    }
    static std::vector<Said> lips(const std::u32string& s)
    {
        std::vector<Said> out;
        for (char32_t c : s)
            if (c == '?')
                out.back().maybe = true;
            else if (const char* p = c < 128 ? std::strchr(Letters, int(c)) : nullptr; p && *p)
                out.push_back({Lip(p - Letters), false});
        return out;
    }
    static Spelling make(const char* rulesText, const char* oddText, bool splitsWords = false)
    {
        Spelling s;
        s.splits = splitsWords;
        auto each = [](const char* text, auto&& f)
        {
            const char32_t* p = nullptr;
            std::u32string all;
            // Not read(): capitals mean something here.
            for (const char* c = text; *c;)
            {
                const uint8_t b = uint8_t(*c);
                const int more = b < 0x80 ? 0 : b >> 5 == 6 ? 1 : 2;
                char32_t u = more ? b & (0x3f >> more) : b;
                for (int k = 1; k <= more; ++k)
                    u = u << 6 | (uint8_t(c[k]) & 0x3f);
                all += u;
                c += more + 1;
            }
            all += U' ';
            std::u32string one;
            for (p = all.c_str(); *p; ++p)
                if (*p != ' ' && *p != '\n')
                    one += *p;
                else if (!one.empty())
                {
                    const size_t eq = one.find(U'=');
                    f(one.substr(0, eq), one.substr(eq + 1));
                    one.clear();
                }
        };
        each(rulesText,
             [&](const std::u32string& left, const std::u32string& say)
             {
                 const size_t a = left.find(U'('), b = left.find(U')');
                 if (a == std::u32string::npos)
                     s.rules[left[0]].push_back({{}, left, {}, lips(say)});
                 else
                     s.rules[left[a + 1]].push_back(
                         {left.substr(0, a), left.substr(a + 1, b - a - 1), left.substr(b + 1), lips(say)});
             });
        each(oddText, [&](const std::u32string& word, const std::u32string& say) { s.odd[word] = lips(say); });
        return s;
    }
    static std::map<std::string, Spelling> build()
    {
        std::map<std::string, Spelling> m;
        m["nl"] = make(
            // a and e before the letters that join them
            R"(aai=ai aa=a auw=au au=au (age)_=aX@ (ages)_=aX@S ai=e a=a ä=e
            eeuw=eu eeu=eu (eeë)=e@ (eau)=o (eur)_=uT (eurs)_=uTS eu=u ee=e ei=ei ey=ei
            _g(e)V=@ _b(e)V=@ _g(e)C=@ _b(e)CV=@ _b(e)CL=@ _v(er)C=@T? _v(er)V=@T _t(e)_=@ *(e)_=@ (e)_=@
            *(en)_=@T? *(ens)_=@TS *(end)_=@TT *(ende)_=@TT@ *(enden)_=@TT@T? *(er)_=@T? *(ers)_=@T?S *(ere)_=@T@ *(eren)_=eT@T?
            *(el)_=@T *(els)_=@TS *(em)_=@M *(es)_=@S *(et)_=@T *(eld)_=@TT *(erd)_=@TT *(elen)_=@T@T?
            *(elijk)=@T@K *(e)Cen_=@ e=e é=e è=e ê=e ë=@
            ieuw=iu ieu=iu (i)ë=i ie=i (ige)_=@K@ *(ig)_=@K *(igd)_=@KT *(igen)_=@K@T? (isch)=iS *(ing)=eK
            l(ijk)=@K (ij)=ei ĳ=ei (i)CV=i i=e ï=i
            ooi=oi oei=ui oeë=u@ oe=u oo=o ouw=au ou=au (oi)=Wa o=o ö=o ó=o ô=o
            uw_=u uw=uF uu=u ui=au (u)CV=u (u)_=u u=@ ü=u û=u y=i
            sch_=S (sche)_=S@ (schen)_=S@T? (schr)=SKT sch=SK (sj)=X (stje)=X@ (tion)=SXoT (tieel)=SXeT (tiële)=SXeT@ (tie)=TSi
            (tj)=X (dj)=X dt=T th=T t=T d=T ch=K ck=K c(c)E=S (c)E=S c=K ç=S
            ng=K (n)k= n=T ñ=T g=K V(h)_= h=K j=i k=K l=T m=M b=M ph=F p=M qu=KW q=K r=T s=S ß=S v=F wr=FT w=F x=KS z=S f=F)",
            R"(een=@T één=eT 't=@T t=@T 'n=@T n=@T de=T@ het=K?@T er=eT m'n=M@T mn=M@T zn=S@T dr=@T ze=S@ uh=@ uhm=@M k=K r=@T ns=@TS me=M@ we=F@
            je=i@ te=T@ ge=K@ ene=eT@ die=Ti bent=MeTT ben=MeT den=TeT hem=KeM hen=KeT hel=KeT men=MeT met=MeT
            zes=SeS weg=FeK en=eT es=eS stem=STeM pen=MeT bed=MeT vet=FeT wet=FeT net=TeT hebt=KeMT heb=KeM ver=FeT
            ster=STeT ben=MeT bel=MeT snel=STeT geld=KeTT veld=FeTT held=KeTT wel=FeT hoewel=KuFeT zowel=SoFeT wens=FeTS mens=MeTS
            meneer=M@TeT mevrouw=M@FTau alsjeblieft=aTS@MTiFT alstublieft=aTSTuMTiFT natuurlijk=TaTuT@K
            tv=TeFe gsm=KeeSeM pc=MeSe euro=uTo euros=uToS computer=KoMMiuT@T computers=KoMMiuT@TS baby=MeMi team=TiM
            cool=KuT job=XoM jobs=XoMS weekend=FiKeTT station=STaXoT restaurant=TeSTooTaT museum=MuSei@M
            chef=XeF chocolade=XoKoTaT@ machine=MaXiT@ douche=TuX politie=MoTiTSi dossier=ToSie premier=MT@Mie
            ministers=MiTeST@TS eigenlijk=eiK@T@K logisch=ToKiS regie=TeXi genre=XaTT@ journalist=XuTTaTeST
            journalisten=XuTTaTeST@T? manager=MeT@X@T online=oTTaiT okay=oKe oké=oKe sorry=SoTi thuis=TauS
            bureau=MuTo niveau=TiFo cadeau=KaTo cadeaus=KaToS bijzonder=MiSoTT@T bijzondere=MiSoTT@T@ dezelfde=T@SeTFT@
            hetzelfde=@TSeTFT@ enige=eT@K@ mogelijk=MoK@T@K)");
        m["fr"] = make(
            R"((aient)_=e? (ain)C=e (ain)_=e (aim)_=e (ains)_=e (aint)_=e aî=e (aill)=ai (ail)_=ai (ails)_=ai
            aï=ai (ay)V=ei ay=e ai=e (aux)_=o (aux)~=oS? (aud)_=o (aut)_=o (auts)_=o au=o (an)nV=a (amm)V=aM (an)V=aT
            (am)V=aM (ann)=aT (amps)_=a (amp)_=a (ant)~=aT? (ants)_=a (ant)_=a (and)~=aT? (and)_=a (ands)_=a (ang)_=a
            (anc)_=a (ancs)_=a an=a (am)M=a (am)b=a (am)p=a (as)~=aS? (as)_=a (at)_=a (ats)_=a a=a à=a â=a æ=e
            (eaux)~=oS? (eaux)_=o eau=o (ein)C=e (ein)_=e (eint)_=e (eill)=ei (eil)_=ei (eils)_=ei ei=e
            (euill)=oi (euil)_=oi (euils)_=oi (eur)=oK (eux)~=uS? (eux)_=u (eux)i=uS (eus)V=uS (eut)_=u (eu)_=u eû=u (eu)C=o eu=u
            m(ent)_=a m(ents)_=a *(ent)~=a?T? *(ent)_=a? euv(ent)_= rouv(ent)_= (ent)_=a (ents)_=a (emps)_=a (end)_=a (ends)_=a (enn)V=eT
            _(emm)V=aM (emm)V=eM (en)V=@?T (em)V=@?M _(enn)=eT i(en)_=e i(ens)_=e i(ent)_=e é(en)_=e (en)_=a en=a
            (em)M=a (em)b=a (em)p=a em=eM *(er)_=e *(ers)_=e *(ez)_=e (ez)~=eS? (ez)_=e *(et)_=e *(ets)_=e
            _C(es)_=e _C(es)~=eS? *(es)~=@?S? *(es)_=@? *(e)_=@? _C(e)_=@ _CC(e)_=@ (e)x=e (e)rr=e (e)ss=e (e)ll=e (e)tt=e
            (e)CLV=@? (e)ch=@? (e)gn=e (e)CV=@? e=e (ées)_=e (ée)_=e é=e è=e ê=e ë=e
            (ill)V=ii V(ill)=i _(ill)=iT V(il)_=i (in)n=i (im)m=i (in)V=iT (im)V=iM (ingt)_=e (ingts)_=e (int)_=e
            (ints)_=e (inct)_=eKT? (in)_=e (ins)_=e in=e (im)M=e (im)b=e (im)p=e (is)~=iS? (is)_=i (it)_=i (its)_=i
            (ix)_=i (ie)_=i (ies)_=i (ient)_=i i=i î=i ï=i
            (oint)_=We (oing)_=We oin=We (oient)_=Wa (ois)~=WaS? (ois)_=Wa (oit)_=Wa (oits)_=Wa (oix)_=Wa (oids)_=Wa
            (oi)=Wa oî=Wa (oy)V=Wai oy=Wa (ouill)=ui (ouil)_=ui (oux)_=u (ous)~=uS? (ous)_=u (out)_=u (oup)_=u
            (oups)_=u (ou)V=W oû=u où=u ou=u (on)h=oT (on)n=o (ompt)=oT (om)m=o (on)V=oT (om)V=oM (ont)~=oT? (ont)_=o (ond)_=o
            (onds)_=o (ong)_=o (ongs)_=o (omb)_=o (ombs)_=o (onc)_=oK? on=o (om)b=o (om)p=o (om)t=o (om)_=o (oms)_=o
            (ot)_=o (ots)_=o (os)_=o (op)_=o (oo)=u o=o ô=o ö=o œu=o œ=o
            (um)_=oM (un)V=uT (um)V=uM (un)n=u (um)m=u (unt)_=e (un)C=e (un)_=e (uns)_=e (um)b=e (um)p=e (uy)V=Wii uy=Wi
            (ui)=Wi (ut)_=u (uts)_=u (ue)_=u (ues)_=u (uent)_=u (u)a=W u=u ù=u û=u ü=u (yn)C=e (ym)M=e (ym)p=e (ym)b=e
            y=i ÿ=i
            (bs)_=M b=M (ch)r=K ch=X (cqu)=K (cc)E=KS (c)E=S (ct)_=K?T? (cts)_=K?T? (cs)_=K c=K ç=S
            (ds)_= (d)~=T? (d)_= d=T (fs)_=F f=F (ge)a=X (ge)o=X (gu)E=K (gu)a=KW (gg)E=KX (g)E=X gn=T *(g)_= g=K h=
            j=X k=K (lt)_= (ls)_=T l=T m=M (nt)_= (ns)_= n=T ph=F (pt)_= (ps)_= *(p)_= p=M qu=K q=K
            (rts)_=K (rds)_=K (rt)_=K (rd)_=K (rs)_=K (rps)_=K r=K (sch)=X (sc)E=S (s)~=S? (s)_= s=S
            (tion)V=SioT (tionn)=SioT (tion)=Sio (tient)=Sia (tiel)=SieT (tieu)=Siu (tia)=Sia s(ti)=Ti (ts)~=S? (ts)_= (t)~=T? (t)_= th=T t=T
            v=F w=W (x)~=S? (x)_= x=KS (z)_= z=S)",
            R"(le=T@ la=Ta les=TeS? des=TeS? mes=MeS? tes=TeS? ses=SeS? ces=SeS? est=eT? es=e et=e ai=e as=a a=a y=i ont=oT?
            eu=u eut=u eux=u ceux=Su on=oT? un=eT? en=aT? qui=Ki que=K@ quoi=KWa quel=KeT aujourdhui=oXuKTWi
            monsieur=M@Siu messieurs=MeSiu femme=FaM femmes=FaM fils=FiS plus=MTuS? tous=TuS? tout=TuT? pays=Mei
            hier=ieK mer=MeK cher=XeK fier=FieK hiver=iFeK peuvent=MoF veulent=FoT doivent=TWaF disent=TiS font=Fo super=SuMeK enfer=aFeK ver=FeK fer=FeK amer=aMeK ouvert=uFeK
            pied=Mie pieds=Mie clef=KTe chez=XeS? assez=aSe nez=Te second=S@Ko seconde=S@KoT secondes=S@KoT
            sept=SeT huit=WiT? neuf=ToF cinq=SeK? six=SiS? dix=TiS? vingt=FeT? août=uT? ville=FiT villes=FiT
            mille=MiT tranquille=TKaKiT village=FiTaX villages=FiTaX million=MiTio millions=MiTio illusion=iTuSio
            œil=oi oeil=oi yeux=iu cœur=KoK coeur=KoK sœur=SoK soeur=SoK œuvre=oFK œuf=oF bus=MuS os=oS mars=MaKS ours=uKS
            fait=FeT? temps=TaS? longtemps=ToTa corps=KoK gentil=XaTi outil=uTi club=KToM parce=MaKS puis=MWi suis=SWiS?
            examen=eKSaMe hélas=eTaS virus=FiKuS avec=aFeK bien=MieT? rien=KieT? aient=e aiment=eM vient=Fie tient=Tie
            viennent=FieT tiennent=TieT avaient=aFe étaient=eTe façon=FaSo tv=TeFe oui=Wi ouais=We football=FuTMoT
            week=WiK weekend=WiKeTT cool=KuT euh=u ah=a oh=o eh=e hein=e client=KTia clients=KTia patient=MaSia
            moment=MoMa orient=oKia science=SiaS sciences=SiaS conscience=KoSiaS expérience=eKSMeKiaS
            femmelette=FaMTeT solennel=SoTaTeT parking=MaKKiK jean=Xa fusil=FuSi sourcil=SuKSi sens=SaS? c'=S cet=SeT sud=SuT m=M@Siu mme=MaTaM mlle=MaTMWaSeT travers=TKaFeK univers=uTiFeK divers=TiFeK
            lorsqu'=ToKSK jusqu'=XuSK quelqu'=KeTK puisqu'=MWiSK)",
            true);
        m["de"] = make(
            R"(aa=a (ah)=a äu=oi au=au ai=ai ay=ai a=a (äh)=e ä=e á=a à=a
            (eh)=e (eu)=oi (ei)=ai _g(e)hV=@ _b(e)hV=@ _g(e)CV=@ _b(e)CV=@ _g(e)CL=@ _b(e)CL=@ _g(e)a=@ _b(e)a=@ _b(e)o=@ _v(er)=@K? _(er)CV=eK? _z(er)=eK? _(ent)C=eTT ee=e ey=ai
            *(er)_=@ *(ern)_=@T *(ers)_=@S *(ert)_=@T *(e)r_=@ *(en)_=@?T *(ens)_=@?TS *(end)_=@TT *(ende)_=@TT@
            *(enden)_=@TT@?T *(el)_=@?T *(eln)_=@?TT *(em)_=@M *(es)_=@S *(et)_=@T *(est)_=@ST *(e)_=@ (e)r=e e=e é=e è=e
            ê=e (ieh)=i (ie)_=i ie=i (ih)=i (ig)_=eK (i)CV=i i=e í=i
            oo=o (oh)=o (o)e_=o oe=u o=o (öh)=u (ö)CC=o ö=u ó=o ô=o
            uu=u (uh)=u u=u (üh)=u ü=u y=u ú=u
            (chs)=KS sch=X tsch=X ch=K ck=K (c)E=TS ç=S c=K (dt)=T d=T b=M f=F ng=K nk=KK n=T g=K V(h)V= V(h)=
            h=K j=i k=K l=T m=M pf=MF ph=F p=M qu=KF q=K V(r)C=K? V(r)_=K? rh=K r=K _(s)p=X _(s)t=X _ver(s)t=X _ver(s)p=X _ent(s)t=X _ent(s)p=X _be(s)p=X _ge(s)p=X _bei(s)p=X _vor(s)t=X _auf(s)t=X s=S ß=S
            (tion)=TSioT (tient)=TSieT (tiell)=TSieT (tzt)=TST tz=TS th=T t=T v=F w=F x=KS zw=TSF z=TS)",
            R"(der=TeK? die=Ti das=TaS den=TeT dem=TeM des=TeS er=eK? es=eS wer=FeK? her=KeK? mehr=MeK? sehr=SeK? wenn=FeT
            denn=TeT hier=KiK? mir=MiK? dir=TiK? wir=FiK? ihr=iK? weg=FeK jetzt=ieTST gern=KeKT nicht=TeKT vom=FoM
            vater=FaT@ vor=FoK? von=FoT viel=FiT vielleicht=FiTaiKT museum=MuSeuM familie=FaMiTi@ orange=oKaX@ chef=XeF
            chance=XaS@ restaurant=KeSToKaT computer=KoMMiuT@ team=TiM baby=MeMi okay=oKe jeans=XiTS job=XoM show=Xo gegen=KeK@T geben=KeM@T gehen=KeT geht=KeT besteht=M@XTeT bestehen=M@XTeT gegenüber=KeK@TuM@
            interview=eTT@Fiu wochenende=FoK@?TeTT@ zusammen=TSuSaM@?T doch=ToK herr=KeK? herrn=KeKT euro=oiKo
            stadt=XTaT städte=XTeT@ tv=TeFau pc=MeTSe entschuldigung=eTTXuTTeKuK system=SuSTeM typ=TuM handy=KeTTi)");
        m["es"] = make(
            R"(á=a a=a é=e e=e (ie)=ie (i)V=i í=i i=i ó=o o=o (u)y=u (u)V=W ú=u ü=W u=u y=i
            b=M (cc)E=KS ch=X (c)E=S c=K V(d)V=D V(d)_=D? r(d)=D V(d)r=D d=T f=F (gu)E=K gü=KW (g)E=K g=K h= j=K k=K ll=i
            l=T m=M n=T ñ=T _(ps)=S p=M (qu)=K q=K r=T (sh)=X (sc)E=S s=S t=T v=M w=W _(x)=S x=KS z=S ç=S)",
            R"(méxico=MeKiKo mexicano=MeKiKaTo mexicana=MeKiKaTa texas=TeKaS tv=TeueMe hola=oTa web=WeM internet=eTTeTTeT
            y=i e=e u=u jazz=iaS hockey=XoKi software=SofTWeT show=Xo)");
        m["it"] = make(
            R"(á=a à=a a=a è=e é=e e=e (i)V=i ì=i í=i i=i ò=o ó=o o=o (u)V=W ù=u ú=u u=u y=i
            b=M (cch)=K (cci)V=X (cc)E=X (ch)=K (ci)V=X (c)E=X (cq)=K c=K d=T f=F (ggh)=K (ggi)V=X (gg)E=X (gh)=K
            (gli)V=Ti (gli)_=Ti (gl)i=T gn=T (gi)V=X (g)E=X g=K h= j=i k=K l=T m=M n=T p=M (qu)=KW q=K r=T (sch)=SK
            (sci)V=X (sc)E=X s=S t=T v=F w=W x=KS (zz)=TS z=TS)",
            R"(c'=X è=e e=e ha=a ho=o hai=ai hanno=aTTo farmacia=FaTMaXia bugia=MuXia energia=eTeTXia tecnologia=TeKToToXia
            scia=Xia computer=KoMMiuTeT euro=euTo tv=TiFu ok=oKei okay=oKei weekend=WiKeTT sport=SMoTT jeans=XiTS
            polizia=MoTiTSia compagnia=KoMMaTia geologia=XeoToXia mania=MaTia via=Fia zia=TSia mio=Mio dio=Tio)",
            true);
        m["pt"] = make(
            R"(ão=@u ãe=@i ã=@ (am)_=@u (am)C=@M? (an)C=@T? á=a à=a â=@ *(a)_=@ *(as)_=@S a=a õe=oi
            (em)_=ei (ens)_=eiS (em)C=eM? (en)C=eT? é=e ê=e (es)_=i?S *(e)_=i? (e)i=e e=e
            (im)_=i (im)C=iM? (in)C=iT? í=i i=i (om)_=o (ons)_=oS (om)C=oM? (on)C=oT? (ou)=o ó=o ô=o õ=o *(os)_=uS *(o)_=u o=o
            (um)_=u (uns)_=uS (um)C=uM? (un)C=uT? ú=u ü=W q(u)a=W g(u)a=W u=u y=i
            b=M ch=X (cç)=KS (cc)E=KS (c)E=S c=K ç=S (de)_=TX?i? (di)=TX?i (dí)=TX?i d=T f=F (gu)E=K (g)E=X g=K h= j=X k=K lh=T
            V(l)_=u V(l)C=u l=T m=M nh=T (n)_= n=T ph=F p=M (qu)E=K (qu)a=KW (qu)o=KW q=K rr=K _(r)=K V(r)_=K? r=T
            (sc)E=S (sç)=S ss=S sh=X s=S (te)_=TX?i? (ti)=TX?i (tí)=TX?i (tes)_=TX?i?S t=T v=F w=W _(x)=X (x)c= n(x)=X i(x)=X
            (xt)=ST (xp)=SM x=X z=S)",
            R"(e=i é=e o=u os=uS a=a as=aS de=TX?i? do=Tu dos=TuS da=Ta que=Ki? se=Si? me=Mi? te=TX?i? lhe=Ti? por=Mu?K? não=T@u
            muito=MuiTTu muita=MuiTTa muitos=MuiTTuS muitas=MuiTTaS eu=eu meu=Meu seu=Seu um=u uma=uMa com=Ko sem=Sei
            bem=Mei nem=Tei em=ei quem=Kei também=TaMMei têm=Tei taxi=TaKSi fixo=FiKSu sexo=SeKSu próximo=MToSiMu próxima=MToSiMa
            máximo=MaSiMu exemplo=eSeMMTu existe=eSiSTX?i? exame=eSaMi exército=eSeTSiTu exato=eSaTu tv=TeFe
            táxi=TaKSi hoje=oXi? show=Xo internet=iTTeTTeTi?)");
        m["pl"] = make(
            R"(ą)_=oT? (ą)M=oM (ą)b=oM (ą)p=oM (ą)C=oT? ą=o a=a (ę)_=e (ę)b=eM (ę)p=eM (ę)C=eT? ę=e e=e é=e
            (i)V=i i=i ó=u o=o u=u y=e
            b=M (ch)=K (cz)=X (ci)V=X (c)i=X ć=X c=TS (dzi)V=X (dz)i=X dź=X dż=X (dz)=TS d=T f=F g=K h=K j=i k=K ł=W l=T
            m=M (ni)V=T ń=T n=T p=M (rz)=X r=T (si)V=X (s)i=X (sz)=X ś=X s=S t=T v=F w=F x=KS (zi)V=X (z)i=X ź=X ż=X z=S)",
            R"(w=F z=S i=i o=o u=u się=Xe są=SoT? jest=ieST? jabłko=iaMKo jabłka=iaMKa weekend=WiKeTT tv=TeFau
            dżungla=XuKTa marznąć=MaTSToTX euro=euTo komputer=KoMMuTeT hobby=KoMMi okay=oKei)");
        return m;
    }
};
} // namespace af
