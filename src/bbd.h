// bbd.h - Relapse: the analog parts of a bucket-brigade delay, modelled one by one.
//
// SPDX-License-Identifier: MIT
//
// Header-only, no plugin framework (tests/dsp_test.cpp drives it directly). Everything runs per sample at the host
// rate except the bucket line itself, which runs at its own clock.
//
//   Bbd        the bucket chain. A ring of "buckets" that moves one step per clock tick: the input is sampled at the
//              tick (linear interpolation between host samples, no other anti-alias filtering: that is the job of
//              the analog filters around it), the oldest bucket is read out and held (zero-order hold) until the next
//              tick. The host-rate output is the hold integrated over each host sample (an exact box filter), so a
//              clock between host samples does not jitter. Delay = buckets / clock. Changing the clock re-times what
//              is already in the line, so time changes glide in pitch, as on the real chip; low clocks alias.
//   Compander  NE570-style 2:1 compressor before the line and 1:2 expander after it, each with its own rectifier.
//              The line's hiss is expanded with the signal: quiet in silence, breathing around notes.
//   Lpf2       a 2-pole low-pass (TPT state-variable), for the anti-alias, reconstruction and tone filters.
//   Lfo        triangle / sine / square (and the bent "random"), phase-continuous across waveform changes.

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>

namespace relapse {

constexpr float kPi = 3.14159265358979f;

struct Rng
{
    uint32_t s = 0x2545F491u;
    float next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return (float)(s >> 8) * (1.0f / 8388608.0f) - 1.0f; }   // -1..1
    float uni() { return 0.5f * next() + 0.5f; }
};

// Op-amp style soft clip: transparent below ~0.3, never above 1.
inline float softClip(float x)
{
    if (x > -0.25f && x < 0.25f) return x * (1.0f - 0.2963f * x * x);
    x = std::clamp(x, -3.0f, 3.0f);
    return x * (27.0f + x * x) / (27.0f + 9.0f * x * x);
}

// Fast 2^x for control-rate maths (|err| < 0.3 %), x in about -20..20.
inline float exp2f_fast(float x)
{
    x = std::clamp(x, -24.0f, 24.0f);
    const float fl = std::floor(x);
    const float f = x - fl;
    const float p = 1.0f + f * (0.6951786f + f * (0.2261868f + f * 0.0782371f));
    return std::ldexp(p, (int)fl);
}

struct OnePole
{
    float a = 1.0f, z = 0.0f;
    void setHz(float hz, float fs) { a = 1.0f - std::exp(-2.0f * kPi * std::min(hz, 0.45f * fs) / fs); }
    void setTime(float sec, float fs) { a = sec <= 0.0f ? 1.0f : 1.0f - std::exp(-1.0f / (sec * fs)); }
    float run(float x) { z += a * (x - z); return z; }
    void reset(float v = 0.0f) { z = v; }
};

// 2-pole low-pass, topology-preserving SVF (stable under fast cutoff changes). Q 0.707 = Butterworth.
struct Lpf2
{
    float g = 0.0f, k = 1.414f, a1 = 0.0f, a2 = 0.0f, a3 = 0.0f, ic1 = 0.0f, ic2 = 0.0f;
    void set(float hz, float q, float fs)
    {
        hz = std::clamp(hz, 10.0f, 0.45f * fs);
        g = std::tan(kPi * hz / fs);
        k = 1.0f / std::max(0.3f, q);
        a1 = 1.0f / (1.0f + g * (g + k)); a2 = g * a1; a3 = g * a2;
    }
    float run(float x)
    {
        const float v3 = x - ic2;
        const float v1 = a1 * ic1 + a2 * v3;
        const float v2 = ic2 + a2 * ic1 + a3 * v3;
        ic1 = 2.0f * v1 - ic1;
        ic2 = 2.0f * v2 - ic2;
        return v2;
    }
    void reset() { ic1 = ic2 = 0.0f; }
};

// 1-pole high-pass (DC blocking, coupling caps).
struct Hpf1
{
    float a = 0.0f, x1 = 0.0f, y1 = 0.0f;
    void set(float hz, float fs) { a = std::exp(-2.0f * kPi * hz / fs); }
    float run(float x) { const float y = a * (y1 + x - x1); x1 = x; y1 = y; return y; }
    void reset() { x1 = y1 = 0.0f; }
};

// ----------------------------------------------------------------------------------------------------------------
// The bucket chain
// ----------------------------------------------------------------------------------------------------------------
template <int MAXB>
class Bbd
{
public:
    static_assert((MAXB & (MAXB - 1)) == 0, "MAXB must be a power of two");

    void reset()
    {
        std::memset(buf_, 0, sizeof buf_);
        w_ = 0; phase_ = 0.0f; hold_ = 0.0f; holdT_ = 0.0f; prevIn_ = 0.0f; ticks_ = 0;
    }
    // How many buckets are in the chain (two-phase chips: half the stage count). Shorter chains read newer buckets.
    void setBuckets(int n) { n_ = std::clamp(n, 16, MAXB); }
    int buckets() const { return n_; }
    uint32_t ticks() const { return ticks_; }

    // A second output after the first chip of a chain (tap = buckets per chip); 0 = none.
    void setTap(int n) { tap_ = std::clamp(n, 0, n_); }

    // One host sample. ratio = clock / host rate (> 0). Returns the end of the chain; *tapOut gets the tap.
    // leak (bends only, 0 = none) is the charge each bucket loses on its way through.
    float run(float x, float ratio, float* tapOut = nullptr, float leak = 0.0f)
    {
        float acc = 0.0f, accT = 0.0f, left = 1.0f;
        for (int guard = 0; guard < 64; ++guard)
        {
            const float toTick = (1.0f - phase_) / ratio;       // host samples until the next tick
            if (toTick >= left) { acc += hold_ * left; accT += holdT_ * left; phase_ += ratio * left; break; }
            acc += hold_ * toTick;
            accT += holdT_ * toTick;
            left -= toTick;
            phase_ = 0.0f;
            const float u = 1.0f - left;                         // where in this host sample the tick falls
            const float in = prevIn_ + (x - prevIn_) * u;
            float out = buf_[(w_ - n_) & (MAXB - 1)];
            float outT = tap_ > 0 ? buf_[(w_ - tap_) & (MAXB - 1)] : 0.0f;
            if (leak > 0.0f)
            {
                // charge lost on the way: more for full buckets, more for the far end (a lopsided, withering echo)
                out *= 1.0f - leak * (0.6f + 0.4f * std::min(1.0f, std::fabs(out)));
                outT *= 1.0f - 0.5f * leak;
            }
            buf_[w_] = in;
            w_ = (w_ + 1) & (MAXB - 1);
            hold_ = out;
            holdT_ = outT;
            ++ticks_;
        }
        if (phase_ >= 1.0f) phase_ = 0.0f;   // only after the guard (clock far above the host rate)
        prevIn_ = x;
        if (tapOut) *tapOut = accT;
        return acc;
    }
    // Where the clock is between two ticks (0..1): the bends' clock bleed is drawn from it.
    float clockPhase() const { return phase_; }

    // Read access for the bends (address faults): bucket written k ticks ago.
    float peek(int k) const { return buf_[(w_ - 1 - k) & (MAXB - 1)]; }
    void poke(int k, float v) { buf_[(w_ - 1 - k) & (MAXB - 1)] = v; }

private:
    float buf_[MAXB] = {};
    int w_ = 0, n_ = MAXB, tap_ = 0;
    float phase_ = 0.0f, hold_ = 0.0f, holdT_ = 0.0f, prevIn_ = 0.0f;
    uint32_t ticks_ = 0;
};

// ----------------------------------------------------------------------------------------------------------------
// NE570-style compander around the line
// ----------------------------------------------------------------------------------------------------------------
struct Compander
{
    float ref = 0.2f;            // level that passes at unity gain (average rectified)
    float floorLvl = 2e-5f;      // the compressor's gain stops rising below this (about +40 dB at most)
    float aC = 0.0f, aE = 0.0f;  // rectifier smoothing (the chip's 1 uF x 10 k: about 10 ms)
    float envC = 0.0f, envE = 0.0f;
    float mismatch = 1.0f;       // expander gain trim (1 = matched); the bends detune it

    void prepare(float fs, float tauSec = 0.010f) { aC = aE = 1.0f - std::exp(-1.0f / (tauSec * fs)); }
    void setExpanderTime(float tauSec, float fs) { aE = 1.0f - std::exp(-1.0f / (tauSec * fs)); }
    void reset() { envC = envE = 0.0f; }

    // 2:1 compressor: out level = sqrt(ref * in level).
    float compress(float x)
    {
        envC += aC * (std::fabs(x) - envC);
        return x * std::sqrt(ref / std::max(envC, floorLvl));
    }
    // 1:2 expander: undoes compress() for whatever comes out of the line, hiss included.
    float expand(float y)
    {
        envE += aE * (std::fabs(y) - envE);
        return y * std::min(envE * mismatch / ref, 8.0f);
    }
};

// ----------------------------------------------------------------------------------------------------------------
// Modulation LFO. Shapes: 0 triangle, 1 sine, 2 square (softened, about 2 ms edges), 3 random (smooth).
// ----------------------------------------------------------------------------------------------------------------
struct Lfo
{
    double phase = 0.0;
    float rA = 0.0f, rB = 0.0f, sq = 0.0f;
    Rng rng;
    void reset(double ph = 0.0) { phase = ph; rA = 0.0f; rB = rng.next(); sq = 0.0f; }
    // Advances by n samples at hz and returns -1..1.
    float advance(float hz, int shape, int n, float fs)
    {
        phase += (double)hz * n / fs;
        while (phase >= 1.0) { phase -= 1.0; rA = rB; rB = rng.next(); }
        const float p = (float)phase;
        switch (shape)
        {
            case 0: return p < 0.5f ? 4.0f * p - 1.0f : 3.0f - 4.0f * p;
            case 1: return std::sin(2.0f * kPi * p);
            case 2:
            {
                const float target = p < 0.5f ? 1.0f : -1.0f;
                const float k = std::min(1.0f, (float)n / (0.002f * fs));
                sq += (target - sq) * k;
                return sq;
            }
            default: return rA + (rB - rA) * (0.5f - 0.5f * std::cos(kPi * p));
        }
    }
};

}  // namespace relapse
