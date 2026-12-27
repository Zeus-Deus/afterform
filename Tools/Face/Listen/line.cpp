// What AFLine.h makes of words and recordings, for measure.py and for looking at spelling.
//   clang++ -std=c++20 -O2 -I Plugins/AfterformFace/Source/AfterformFace/Public Tools/Face/Listen/line.cpp -o line
//   line spell LANGUAGE < one word per line
//   line align LANGUAGE Lips.aff < lines of: mono 16 kHz float file, tab, text
//   line hear Lips.aff < one such file per line      writes FILE.lips, 16 chances per 10 ms
#include <chrono>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <iterator>
#include "AFLine.h"
using namespace af;
template <class T> static std::vector<T> file(const std::string& name)
{
    std::ifstream in(name, std::ios::binary);
    const std::vector<char> b{std::istreambuf_iterator<char>(in), {}};
    std::vector<T> v(b.size() / sizeof(T));
    std::memcpy(v.data(), b.data(), v.size() * sizeof(T));
    return v;
}
int main(int n, char** a)
{
    const std::string job = n > 2 ? a[1] : "";
    std::string row;
    if (job == "spell")
    {
        while (std::getline(std::cin, row))
        {
            std::string s;
            for (Lip l : Line::spell(row, a[2]))
                s += Spelling::Letters[int(l)];
            std::cout << row << '\t' << s << '\n';
        }
        return 0;
    }
    Ear ear;
    const std::vector<char> net = file<char>(a[n - 1]);
    if (!ear.load(net.data(), net.size()))
        return 1;
    double spent = 0, length = 0;
    while (std::getline(std::cin, row))
    {
        const size_t tab = row.find('\t');
        const std::string name = row.substr(0, tab);
        const std::vector<float> x = file<float>(name);
        Listener l(ear);
        const auto start = std::chrono::steady_clock::now();
        l.feed(x.data(), int(x.size()));
        const std::vector<float> after(size_t(Listener::Rate * (Listener::Delay + .02f)));
        l.feed(after.data(), int(after.size()));
        spent += std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
        length += double(x.size()) / Listener::Rate;
        if (job == "hear")
        {
            std::ofstream out(name + ".lips", std::ios::binary);
            for (const Heard& h : l.heard)
                out.write(reinterpret_cast<const char*>(h.chance.data()), sizeof(h.chance));
            continue;
        }
        Line line;
        std::cout << name << '\t' << line.align(row.substr(tab + 1), l.heard, a[2]);
        for (size_t w = 0; w < line.words.size(); ++w)
        {
            float from = -1, to = -1;
            std::string s;
            for (const Sounded& k : line.sounds)
                if (k.word == int(w))
                {
                    from = from < 0 ? k.start : from;
                    to = k.end;
                    s += Spelling::Letters[int(k.lip)];
                }
            char t[64];
            std::snprintf(t, sizeof t, "|%.2f|%.2f|", from, to);
            std::cout << '\t' << line.words[w] << t << s;
        }
        std::cout << '\n';
    }
    std::fprintf(stderr, "%.3f ms of listening per second of sound\n", 1000 * spent / length);
}
