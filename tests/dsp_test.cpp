// DSP tests for src/relapse_engine.h (no plugin framework). Build and run: python tools/run_tests.py
#include "relapse_engine.h"
#include "relapse_params.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <memory>
#include <vector>

using namespace relapse;
static int fails = 0, checks = 0;
#define CHECK(c, ...) do { ++checks; if (!(c)) { ++fails; std::printf("FAIL line %d: ", __LINE__); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static const float FS = 48000.0f;

struct Run
{
    std::unique_ptr<Engine> e{ new Engine };   // a fresh engine per render
    std::vector<float> L, R;
    explicit Run(const Settings& s) { e->prepare(FS); e->set(s); }
    template <class F> void feed(int n, F f, const Settings& s, int block = 128)
    {
        L.assign((size_t)n, 0.0f); R.assign((size_t)n, 0.0f);
        std::vector<float> a(512), b(512);
        int i = 0, k = 0;
        while (i < n)
        {
            int m = std::min(block, n - i);
            if (block < 0) m = std::min(n - i, 32 + (k * 97) % 481);   // varying block sizes 32..512
            ++k;
            a.resize((size_t)m); b.resize((size_t)m);
            for (int j = 0; j < m; ++j) { a[(size_t)j] = f(i + j); b[(size_t)j] = a[(size_t)j]; }
            e->set(s);
            e->process(a.data(), b.data(), a.data(), b.data(), m);
            for (int j = 0; j < m; ++j) { L[(size_t)(i + j)] = a[(size_t)j]; R[(size_t)(i + j)] = b[(size_t)j]; }
            i += m;
        }
    }
    float rms(int from, int to) const
    {
        double s = 0; for (int i = from; i < to; ++i) s += (double)L[(size_t)i] * L[(size_t)i];
        return (float)std::sqrt(s / std::max(1, to - from));
    }
    bool finite() const { for (size_t i = 0; i < L.size(); ++i) if (!std::isfinite(L[i]) || !std::isfinite(R[i])) return false; return true; }
    float peak() const { float p = 0; for (float x : L) p = std::max(p, std::fabs(x)); return p; }
    int argmaxAbs(int from, int to) const
    {
        int best = from; float bv = -1.0f;
        for (int i = from; i < to; ++i) if (std::fabs(L[(size_t)i]) > bv) { bv = std::fabs(L[(size_t)i]); best = i; }
        return best;
    }
};

static Settings wetOnly(int chips, int model, float time)
{
    Settings s;
    s.chips = chips; s.model = model; s.time = time;
    s.mix = 127.0f; s.regen = 0.0f; s.depth = 0.0f; s.tone = 127.0f;
    return s;
}

// A short burst (a 1 kHz tone, 5 ms) at t = 0.1 s; returns where the first echo peaks, in seconds after the burst.
static float echoAt(const Settings& s, float searchSec)
{
    Run r(s);
    const int start = (int)(0.1f * FS), len = (int)(0.005f * FS);
    const int n = start + (int)((searchSec + 0.2f) * FS);
    // settle the clock first (it is slewed), then the burst
    r.feed(n, [&](int t) { return (t >= start && t < start + len) ? 0.5f * std::sin(2.0f * kPi * 1000.0f * (float)(t - start) / FS) : 0.0f; }, s);
    // envelope peak of the echo region
    const int from = start + len + (int)(0.005f * FS);
    const int i = r.argmaxAbs(from, n);
    return (float)(i - start - len / 2) / FS;
}

static void testTimes()
{
    struct T { int chips, model; float time, expect; } cases[] = {
        { kShort, kRed, 0.0f, 0.020f }, { kShort, kRed, 127.0f, 0.275f }, { kLong, kBlue, 127.0f, 0.550f },
        { kLong, kRed, 127.0f, 1.100f }, { kLong, kRed, 0.0f, 0.080f }, { kLong, kBlue, 64.0f, 2 * chipSec(64.0f) },
    };
    for (const T& c : cases)
    {
        const float got = echoAt(wetOnly(c.chips, c.model, c.time), c.expect * 1.3f);
        CHECK(std::fabs(got - c.expect) < 0.04f * c.expect + 0.003f, "echo chips %d model %d time %.0f: %.4f s, want %.4f s",
              c.chips, c.model, (double)c.time, (double)got, (double)c.expect);
    }
    // B: an echo after the first chip and one at the end of the chain
    {
        Settings s = wetOnly(kBoth, kRed, 100.0f);
        Run r(s);
        const int start = (int)(0.1f * FS);
        const float t1 = chipSec(100.0f), t4 = 4 * t1;
        r.feed(start + (int)((t4 + 0.3f) * FS), [&](int t) { return (t >= start && t < start + 240) ? 0.5f * std::sin(2.0f * kPi * 1000.0f * (float)(t - start) / FS) : 0.0f; }, s);
        const float a = r.rms(start + (int)(t1 * FS) - 200, start + (int)(t1 * FS) + 600);
        const float b = r.rms(start + (int)(t4 * FS) - 200, start + (int)(t4 * FS) + 600);
        const float gap = r.rms(start + (int)(2.5f * t1 * FS), start + (int)(2.5f * t1 * FS) + 800);
        CHECK(a > 0.02f && b > 0.02f && gap < 0.2f * std::min(a, b), "B taps: chip-1 %.4f, end %.4f, between %.4f", (double)a, (double)b, (double)gap);
    }
}

static void testRegen()
{
    auto tailAfter = [](float regen, bool hold) {
        Settings s = wetOnly(kLong, kRed, 40.0f);
        s.regen = regen; s.hold = hold; s.mix = 127.0f; s.tone = 90.0f;
        Run r(s);
        const int n = (int)(4.0f * FS);
        r.feed(n, [&](int t) { return t < (int)(0.2f * FS) ? 0.4f * std::sin(2.0f * kPi * 330.0f * (float)t / FS) : 0.0f; }, s);
        CHECK(r.finite(), "regen %.0f hold %d not finite", (double)regen, (int)hold);
        CHECK(r.peak() < 4.0f, "regen %.0f hold %d peak %.2f", (double)regen, (int)hold, (double)r.peak());
        return r.rms((int)(3.0f * FS), n);
    };
    const float low = tailAfter(30.0f, false), mid = tailAfter(90.0f, false), top = tailAfter(127.0f, false), held = tailAfter(20.0f, true);
    CHECK(low < 1e-3f, "regen 30 still ringing after 3 s: %.5f", (double)low);
    CHECK(mid > low, "regen 90 should ring longer than 30 (%.5f vs %.5f)", (double)mid, (double)low);
    CHECK(top > 0.03f, "regen 127 should self-oscillate: tail rms %.4f", (double)top);
    CHECK(held > 0.03f, "HOLD should run away: tail rms %.4f", (double)held);
    std::printf("  regen tails (rms 3-4 s): 30 -> %.5f, 90 -> %.5f, 127 -> %.4f, hold -> %.4f\n", (double)low, (double)mid, (double)top, (double)held);
}

static void testBypassAndMix()
{
    auto noise = [](int t) { uint32_t x = (uint32_t)t * 2654435761u; x ^= x >> 13; return ((float)(x & 0xFFFF) / 65535.0f - 0.5f) * 0.6f; };
    {   // bypassed, no trails: dry passes exactly
        Settings s; s.on = false; s.mix = 90.0f; s.regen = 80.0f;
        Run r(s);
        r.feed(48000, noise, s);
        float err = 0.0f;
        for (int i = 4800; i < 48000; ++i) err = std::max(err, std::fabs(r.L[(size_t)i] - noise(i)));
        CHECK(err < 1e-6f, "bypass is not clean: max error %.3g", (double)err);
    }
    {   // mix fully dry
        Settings s; s.mix = 0.0f; s.regen = 60.0f;
        Run r(s);
        r.feed(48000, noise, s);
        float err = 0.0f;
        for (int i = 4800; i < 48000; ++i) err = std::max(err, std::fabs(r.L[(size_t)i] - noise(i)));
        CHECK(err < 1e-5f, "mix 0 is not dry: max error %.3g", (double)err);
    }
    {   // trails: repeats keep going after bypass
        Settings s = wetOnly(kLong, kRed, 40.0f); s.mix = 64.0f; s.regen = 70.0f; s.trails = true;
        Run r(s);
        const int n = (int)(1.5f * FS), cut = (int)(0.5f * FS);
        std::vector<float> a(128), b(128);
        r.L.assign((size_t)n, 0.0f);
        for (int i = 0; i < n; i += 128)
        {
            const int m = std::min(128, n - i);
            Settings t = s; t.on = i < cut;
            for (int j = 0; j < m; ++j) a[(size_t)j] = b[(size_t)j] = (i + j < (int)(0.3f * FS)) ? noise(i + j) : 0.0f;
            r.e->set(t);
            r.e->process(a.data(), b.data(), a.data(), b.data(), m);
            for (int j = 0; j < m; ++j) r.L[(size_t)(i + j)] = a[(size_t)j];
        }
        CHECK(r.rms(cut + 4800, cut + 24000) > 1e-3f, "trails: no repeats after bypass (%.5f)", (double)r.rms(cut + 4800, cut + 24000));
    }
}

static void testBendIdentity()
{
    Settings stock; stock.time = 77.0f; stock.regen = 85.0f; stock.depth = 60.0f; stock.rate = 70.0f; stock.chips = kBoth;
    Settings off = stock;
    off.bClkDrop = 127; off.bFinger = 90; off.bLeak = 100; off.bPump = 80; off.bWhine = 127; off.bScream = 127; off.bBias = 2;
    auto in = [](int t) { return 0.4f * std::sin(2.0f * kPi * 220.0f * (float)t / FS) * (t % 24000 < 6000 ? 1.0f : 0.0f); };
    Run a(stock), b(off);
    a.feed(96000, in, stock, -1);
    b.feed(96000, in, off, -1);
    bool same = true;
    for (size_t i = 0; i < a.L.size(); ++i) if (a.L[i] != b.L[i] || a.R[i] != b.R[i]) { same = false; break; }
    CHECK(same, "Bend down is not bit-identical to stock");
    Settings on = off; on.bend = true;
    Run c(on);
    c.feed(96000, in, on, -1);
    CHECK(c.finite() && c.peak() < 6.0f, "bent output not finite / too loud (%.2f)", (double)c.peak());
    double diff = 0; for (size_t i = 0; i < a.L.size(); ++i) diff += std::fabs(a.L[i] - c.L[i]);
    CHECK(diff > 1.0, "Bend up changes nothing");
    // each bend on its own
    const char* names[] = { "Clk Drop", "Finger", "Leak", "Pump", "Whine", "Scream", "Bias" };
    for (int k = 0; k < 7; ++k)
    {
        Settings s = stock; s.bend = true;
        float* knobs[] = { &s.bClkDrop, &s.bFinger, &s.bLeak, &s.bPump, &s.bWhine, &s.bScream };
        if (k < 6) *knobs[k] = 127.0f; else s.bBias = 0;
        Run r(s);
        r.feed(96000, in, s, -1);
        double dd = 0; for (size_t i = 0; i < a.L.size(); ++i) dd += std::fabs(a.L[i] - r.L[i]);
        CHECK(r.finite() && r.peak() < 6.0f && dd > 0.5, "bend %s: finite %d peak %.2f diff %.2f", names[k], (int)r.finite(), (double)r.peak(), dd);
    }
}

static void testStress()
{
    // every mode, extreme settings, varying block sizes, jumps every block: finite and bounded
    uint32_t seed = 12345;
    auto rnd = [&]() { seed = seed * 1664525u + 1013904223u; return (float)(seed >> 8) / 16777216.0f; };
    Settings s;
    Run r(s);
    const int n = (int)(20.0f * FS);
    std::vector<float> a(512), b(512);
    float pk = 0.0f;
    bool fin = true;
    int i = 0, k = 0;
    while (i < n)
    {
        const int m = 32 + (k++ * 131) % 481;
        if (k % 7 == 0)
        {
            s.time = 127 * rnd(); s.regen = 127 * rnd(); s.depth = 127 * rnd(); s.rate = 127 * rnd(); s.tone = 127 * rnd(); s.mix = 127 * rnd();
            s.chips = (int)(3 * rnd()); s.wave = (int)(3 * rnd()); s.model = (int)(2 * rnd()); s.hold = rnd() < 0.1f; s.on = rnd() < 0.9f;
            s.bend = rnd() < 0.5f; s.bClkDrop = 127 * rnd(); s.bFinger = 127 * rnd(); s.bLeak = 127 * rnd(); s.bPump = 127 * rnd();
            s.bWhine = 127 * rnd(); s.bScream = 127 * rnd(); s.bBias = (int)(3 * rnd()); s.delaySec = rnd() < 0.3f ? 3.0 * rnd() : 0.0;
            s.vibOn = rnd() < 0.3f; s.vib = rnd();
        }
        for (int j = 0; j < m; ++j) a[(size_t)j] = b[(size_t)j] = (rnd() - 0.5f) * (k % 50 < 25 ? 1.8f : 0.0f);
        r.e->set(s);
        r.e->process(a.data(), b.data(), a.data(), b.data(), m);
        for (int j = 0; j < m; ++j) { fin = fin && std::isfinite(a[(size_t)j]) && std::isfinite(b[(size_t)j]); pk = std::max(pk, std::fabs(a[(size_t)j])); }
        i += m;
    }
    CHECK(fin, "stress: non-finite output");
    CHECK(pk < 8.0f, "stress: peak %.2f", (double)pk);
}

static void testRamper()
{
    CHECK(Ramper::apply(40, 0, true, true) == 40 && Ramper::apply(40, 1, true, true) == 127, "sweep T rise");
    CHECK(Ramper::apply(40, 0, false, true) == 0 && Ramper::apply(40, 1, false, true) == 40, "sweep B rise");
    CHECK(Ramper::apply(40, 0, false, false) == 40 && Ramper::apply(40, 1, false, false) == 0, "sweep B fall");
    Ramper r; r.trigger();
    float w = 0; for (int i = 0; i < 100; ++i) w = r.advance(0.01, 0.5, false);
    CHECK(w == 1.0f, "one-shot ramp should park at 1 (%.3f)", (double)w);
    Ramper b; b.trigger();
    float mn = 1, mx = 0; for (int i = 0; i < 300; ++i) { w = b.advance(0.01, 0.5, true); mn = std::min(mn, w); mx = std::max(mx, w); }
    CHECK(mn < 0.05f && mx > 0.95f, "bounce should go back and forth (%.2f..%.2f)", (double)mn, (double)mx);
}

static void testCpu()
{
    Settings s; s.chips = kBoth; s.depth = 60.0f; s.regen = 90.0f; s.bend = true; s.bFinger = 60; s.bLeak = 40; s.bWhine = 30; s.bScream = 20;
    Engine* e = new Engine;
    e->prepare(FS);
    e->set(s);
    std::vector<float> a(128), b(128);
    const int blocks = (int)(10.0f * FS / 128);
    const auto t0 = std::chrono::steady_clock::now();
    for (int k = 0; k < blocks; ++k)
    {
        for (int j = 0; j < 128; ++j) a[(size_t)j] = b[(size_t)j] = 0.3f * std::sin(0.01f * (float)(k * 128 + j));
        e->process(a.data(), b.data(), a.data(), b.data(), 128);
    }
    const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("  CPU: 10 s of audio in %.3f s (%.0fx real time on this PC)\n", sec, 10.0 / sec);
    delete e;
}

int main()
{
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    std::printf("Relapse DSP tests\n");
    testTimes();
    testRegen();
    testBypassAndMix();
    testBendIdentity();
    testRamper();
    testStress();
    testCpu();
    std::printf("%d checks, %d failed\n", checks, fails);
    return fails ? 1 : 0;
}
