// Build via Tools/Training/bench_neural.sh. Keep the unmodified reference in a separate
// namespace but use the same Vec, Params, weights and compiler options for both solvers.
#include "AfterformNeural.h"
namespace baseline
{
namespace afterform
{
using ::afterform::Params;
using ::afterform::Region;
using ::afterform::Vec;
namespace weights = ::afterform::weights;
} // namespace afterform
#include "ReferenceNeural.h"
} // namespace baseline
#include <array>
#include <chrono>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <limits>
#include <string_view>
#include <vector>

using namespace afterform;
using Reference = baseline::afterform::NeuralModel;

namespace
{
constexpr int Instances = 20, Frames = 256, Trials = 12;
enum class Work
{
    Fixed,
    Jitter,
    Damping,
    Material,
    Mixed
};
struct Sample
{
    double dt;
    Vec input;
    Params p;
};
using Trace = std::vector<std::array<Sample, Instances>>;

Trace makeTrace(Work work, double hz)
{
    Trace trace(Frames);
    for (int i = 0; i < Frames; ++i)
    {
        double dt = 1. / hz;
        if (work == Work::Jitter || (work == Work::Mixed && i % 16 == 0))
            dt *= 1. + .15 * std::sin(i * .83);
        for (int j = 0; j < Instances; ++j)
        {
            double t = i * .11 + j;
            Vec a{800. * std::cos(t), 1200. * std::sin(t * .6), i % 61 == 0 ? 6000. : -250. * std::sin(t * 3.)};
            Params p{.1 + .04 * j, .8 - .03 * j, .05 * j, .025 * j, Region(j % 5)};
            if (work == Work::Damping)
                p.damping = .5 + .49 * std::sin(t);
            if (work == Work::Material)
                p = {.5 + .4 * std::sin(t), .5 + .4 * std::cos(t), .5 + .5 * std::sin(2. * t),
                     .5 + .5 * std::cos(2. * t), p.region};
            if (work == Work::Mixed)
            {
                p.region = Region((j + i / 97) % 5);
                p.firmness += .02 * (i / 41);
                p.damping += .01 * (i / 19);
                p.support += .0001 * ((i / 9) % 3); // Below prediction threshold, but changes live damping.
                p.size += .00001 * (i % 31);
            }
            trace[i][j] = {dt, a, p};
        }
    }
    return trace;
}

int steps = 0;
double worst = 0.;
void compare(double expected, double actual)
{
    const double error = std::abs(expected - actual);
    if (!std::isfinite(error) || error > 1.e-12 * (1. + std::abs(expected)))
    {
        std::cerr << std::setprecision(17) << "Mismatch at step " << steps << ": expected " << expected << ", got "
                  << actual << '\n';
        std::exit(1);
    }
    worst = std::max(worst, error);
}

void check(Reference& ref, NeuralModel& model, const Sample& s)
{
    ++steps;
    Vec a = ref.step(s.dt, s.input, s.p), b = model.step(s.dt, s.input, s.p);
    compare(a.x, b.x);
    compare(a.y, b.y);
    compare(a.z, b.z);
    compare(ref.surface.x, model.surface.x);
    compare(ref.surface.y, model.surface.y);
    compare(ref.surface.z, model.surface.z);
    compare(ref.loaded, model.loaded);
    compare(ref.last.size, model.last.size);
    compare(ref.last.firmness, model.last.firmness);
    compare(ref.last.support, model.last.support);
    compare(ref.last.damping, model.last.damping);
    compare(int(ref.last.region), int(model.last.region));
    for (int i = 0; i < 9; ++i)
    {
        compare(ref.state[i].x, model.state[i].x);
        compare(ref.state[i].v, model.state[i].v);
        compare(ref.coef.omega[i], model.coef.omega[i]);
        compare(ref.coef.compliance[i], model.coef.compliance[i]);
    }
}

void parity(const Trace& trace)
{
    Reference refs[Instances];
    NeuralModel models[Instances];
    for (const auto& frame : trace)
        for (int j = 0; j < Instances; ++j)
            check(refs[j], models[j], frame[j]);
}

void boundaries()
{
    Reference ref;
    NeuralModel model;
    const double dt = 1. / 60, nan = std::numeric_limits<double>::quiet_NaN();
    Sample s{dt, {3000., -3000., 800.}, {}};
    auto step = [&](Sample x) { check(ref, model, x); };
    step(s);
    step(s);
    // Each change is isolated at constant dt. In particular a fresh prediction with
    // unchanged damping must replace the old transition before the very next step.
    s.p.firmness += .1;
    step(s);
    s.p.region = Region::Arm;
    step(s);
    s.p.support += .0001;
    step(s);
    s.p.damping = -1.;
    step(s);
    s.p.support = -1.;
    step(s);
    s.p.damping = 2.;
    step(s);
    s.p.support = 2.;
    step(s);
    step({0., {}, {}});
    for (double delta : {0., -dt, 1.e-9, .125, .126, nan})
    {
        step({delta, {}, s.p});
        step(s);
    }
    step({dt, {nan, 0., 0.}, s.p});
    step(s);
    step({dt, {}, {.5, .5, nan, .5}});
    step(s);
    ref.reset();
    model.reset();
    step({0., {}, {}});
    step(s);
}

// Precompute inputs and prime every instance outside the timed interval. Consume every
// returned axis, not just the final state. The same trace repeats for both implementations.
struct Result
{
    double ns, checksum;
};
template <class Solver, bool PredictOnly> Result measure(const Trace& trace, int repeats)
{
    Solver models[Instances];
    for (int j = 0; j < Instances; ++j)
    {
        const auto& s = trace.front()[j];
        models[j].step(s.dt, s.input, s.p);
    }
    double sum = 0.;
    auto start = std::chrono::steady_clock::now();
    for (int k = 0; k < repeats; ++k)
        for (const auto& frame : trace)
            for (int j = 0; j < Instances; ++j)
            {
                const auto& s = frame[j];
                if constexpr (PredictOnly)
                {
                    const auto c = decltype(models[j].coef)::predict(s.p);
                    for (int i = 0; i < 9; ++i)
                        sum += c.omega[i] + c.compliance[i];
                }
                else
                {
                    Vec v = models[j].step(s.dt, s.input, s.p);
                    sum += v.x + v.y + v.z;
                }
            }
    auto elapsed = std::chrono::steady_clock::now() - start;
    return {std::chrono::duration<double, std::nano>(elapsed).count() / (repeats * Frames * Instances), sum};
}

double median(std::array<double, Trials> values)
{
    std::sort(values.begin(), values.end());
    return .5 * (values[Trials / 2 - 1] + values[Trials / 2]);
}

template <bool PredictOnly = false> void bench(const char* name, Work work, int repeats)
{
    const auto trace = makeTrace(work, 60.);
    std::array<double, Trials> before, after;
    double checksum = 0.;
    for (int i = -2; i < Trials; ++i) // Discard two warm-up pairs, then AB / BA.
    {
        Result a, b;
        if (i % 2 == 0)
        {
            a = measure<Reference, PredictOnly>(trace, repeats);
            b = measure<NeuralModel, PredictOnly>(trace, repeats);
        }
        else
        {
            b = measure<NeuralModel, PredictOnly>(trace, repeats);
            a = measure<Reference, PredictOnly>(trace, repeats);
        }
        compare(a.checksum, b.checksum);
        checksum += a.checksum + b.checksum;
        if (i >= 0)
        {
            before[i] = a.ns;
            after[i] = b.ns;
        }
    }
    const double a = median(before), b = median(after);
    std::cout << name << ": " << a << " -> " << b << " ns/call, " << a / b << "x, " << 100. * (1. - b / a)
              << "% less time; checksum " << checksum << '\n';
}
} // namespace

int main(int argc, char** argv)
{
    if (argc > 2 || (argc == 2 && std::string_view(argv[1]) != "--check"))
    {
        std::cerr << "Usage: NeuralPerf [--check]\n";
        return 2;
    }
    boundaries();
    for (double hz : {8., 24., 30., 59.94, 60., 90., 120., 144., 240., 1000.})
        parity(makeTrace(Work::Fixed, hz));
    for (Work work : {Work::Jitter, Work::Damping, Work::Material, Work::Mixed})
        parity(makeTrace(work, 60.));
    std::cout << "PASS: " << steps << " steps; max absolute error: " << worst
              << "\nsizeof(NeuralModel): " << sizeof(Reference) << " -> " << sizeof(NeuralModel) << " bytes\n";
    if (argc == 2)
        return 0;
    std::cout << std::fixed << std::setprecision(3) << Trials << " pairs, medians (reference -> current)\n";
    bench("Fixed 60 Hz", Work::Fixed, 48);
    bench("Jitter", Work::Jitter, 24);
    bench("Damping", Work::Damping, 24);
    bench("Material", Work::Material, 2);
    bench("Mixed", Work::Mixed, 24);
    bench<true>("Predict only", Work::Material, 2);
}