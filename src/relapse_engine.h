// relapse_engine.h - Relapse DSP: a Tonal Recall-style analog bucket-brigade delay with modulation, in two models
// (BLUE: the first run, two chips; RED: the revision, four chips).
//
// SPDX-License-Identifier: MIT
//
// Header-only and free of the plugin framework, so tests/dsp_test.cpp can drive it directly.
//
// Signal flow (one mono wet path, as on the mono pedal; the dry stays stereo and never touches the wet circuit):
//
//   in (L+R)/2 --+--> + --> anti-alias LPF (4-pole) --> COMPRESS 2:1 --> bucket headroom --> BUCKET CHAIN -----+
//                |    ^                                                         (1, 2 or 4 chips at one clock)  |
//                |    |                                                                                        v
//                |    +--- REGEN (soft saturation) <-- TONE LPF + make-up <-- DC block <-- EXPAND 1:2 <-- recon LPF
//                |                                         |
//   dry (stereo) +-----------------------------------------+--> MIX --> LEVEL --> out L/R
//
//   * TIME sets the bucket clock, the way the pedal's brain does: each chip (4096 stages = 2048 buckets) gives
//     20..275 ms. S = one chip, L = the whole chain (2 chips = 40..550 ms on the first run, 4 chips = 80..1100 ms on the
//     red revision), B = both: the tap after the first chip and the end of the chain, a blurry two-head wash.
//     Moving TIME re-times what is already in the buckets, so the repeats glide in pitch (the clock is slewed).
//   * RATE / DEPTH: an LFO on the clock (triangle / sine / square). DEPTH sets the pitch swing; the delay swing that
//     needs is worked out from RATE and the delay, so S mode chorus and L mode vibrato both stay musical.
//   * TONE: a low-pass on the repeats inside the loop, from murky to "still dark", with make-up gain as it closes.
//   * REGEN: repeats; above about 90 % the loop gain passes 1 and the pedal runs away into self-oscillation, held
//     back only by the saturation in the loop. HOLD (the TAP footswitch held) forces the runaway.
//   * The compander's rectifiers, the chips' hiss and a little clock jitter make it breathe like the real thing.
//
// BENT (bend = true; with bend = false none of this code runs and the output is bit-identical to the stock model):
//   Clk Drop, Finger, Leak, Pump, Whine, Scream, Bias (tools/bent_spec.py says what each one does).

#pragma once

#include "bbd.h"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace relapse {

constexpr int kChipBuckets = 2048;                 // MN3005-type chip: 4096 stages, two-phase clock
constexpr int kMaxBuckets = 4 * kChipBuckets;      // red revision: four chips in series
constexpr float kChipMinSec = 0.020f, kChipMaxSec = 0.275f;
constexpr int kCtl = 16;                           // control-rate interval (samples)

enum Chips { kShort, kLong, kBoth };
enum Wave { kTriangle, kSine, kSquare };
enum Model { kBlue, kRed };

// Note divisions in quarter notes. Toggle left / centre / right; the Tap Division dip ("3") swaps in the second set.
// MIDI CC21 values: 0 quarter, 1 dotted eighth, 2 eighth triplet, 3 eighth, 4 eighth sextolet, 5 sixteenth.
constexpr float kDivQ[2][3] = { { 1.0f, 0.75f, 0.5f }, { 1.0f / 3.0f, 1.0f / 6.0f, 0.25f } };
constexpr const char* kDivName[2][3] = { { "1/4", "1/8.", "1/8" }, { "1/8T", "1/8S", "1/16" } };

// TIME knob (0..127) -> delay of one chip, exponential like the pedal's taper.
inline float chipSec(float time) { return kChipMinSec * std::pow(kChipMaxSec / kChipMinSec, std::clamp(time, 0.0f, 127.0f) / 127.0f); }
inline int chainChips(int chips, int model) { return chips == kShort ? 1 : (model == kRed ? 4 : 2); }
// Delay the pedal shows for a TIME value (the long end of the chain in B).
inline float delaySec(float time, int chips, int model) { return chipSec(time) * (float)chainChips(chips, model); }
// RATE knob -> LFO Hz (0.1 .. 12 Hz).
inline float rateHz(float rate) { return 0.1f * std::pow(120.0f, std::clamp(rate, 0.0f, 127.0f) / 127.0f); }
// TONE knob -> repeat filter cutoff.
inline float toneHz(float tone, int model) { return (model == kRed ? 520.0f : 420.0f) * std::pow(10.0f, std::clamp(tone, 0.0f, 127.0f) / 127.0f); }
// RAMP knob -> seconds for one sweep (0.25 .. 25 s).
inline double rampSec(float ramp) { return 0.25 * std::pow(100.0, std::clamp(ramp, 0.0f, 127.0f) / 127.0); }

struct Settings
{
    float tone = 70.0f, mix = 64.0f, rate = 40.0f, time = 64.0f, regen = 50.0f, depth = 0.0f;   // pedal values 0..127
    float levelDb = 0.0f;
    int chips = kLong, wave = kSine, model = kRed;
    bool on = true, hold = false, trails = false;
    double delaySec = 0.0;      // > 0: tap tempo or MPC tempo sets the delay of the chain (clamped to its range)
    bool vibOn = false;         // expression with no ramp targets: hand-played vibrato
    float vib = 0.5f;           // 0..1, 0.5 = no offset
    // BENT
    bool bend = false;
    float bClkDrop = 0.0f, bFinger = 0.0f, bLeak = 0.0f, bPump = 0.0f, bWhine = 0.0f, bScream = 0.0f;   // 0..127
    int bBias = 1;              // 0 low, 1 trim (factory), 2 high
};

class Engine
{
public:
    void prepare(float fs)
    {
        fs_ = fs > 1000.0f ? fs : 48000.0f;
        comp_.prepare(fs_);
        dc_.set(18.0f, fs_);
        slew_.setTime(0.090f, fs_ / kCtl);           // clock glide (the brain slews the clock)
        gSlew_.setTime(0.020f, fs_ / kCtl);          // gains
        vibSlew_.setTime(0.030f, fs_ / kCtl);
        envIn_.setTime(0.030f, fs_);
        setFilters(kRed, true);
        reset();
    }

    void reset()
    {
        line_.reset();
        aa1_.reset(); aa2_.reset(); rc1_.reset(); rc2_.reset(); tone_.reset(); dc_.reset();
        comp_.reset();
        lfo_.reset();
        fb_ = 0.0f;
        lfc_ = -1.0f;   // first control tick jumps to the target clock
        ratio_ = ratioTarget_ = 0.0f;
        vibSlew_.reset(0.5f);
        envIn_.reset();
        gDry_.reset(1.0f); gWet_.reset(0.0f); gIn_.reset(0.0f); gRegen_.reset(0.0f); gTone_.reset(1.0f); gLevel_.reset(1.0f);
        ctl_ = 0;
        rng_ = Rng{};
        brng_ = Rng{ 0x7F4A7C15u };
        jit_ = 0.0f;
        walk_ = 0.0f; humPh_ = 0.0f;
        first_ = true;
    }

    void set(const Settings& s) { s_ = s; }
    const Settings& settings() const { return s_; }

    // The delay the chain is running at right now (seconds), after slewing; for tests and the screen.
    float currentDelay() const { return lfc_ < 0.0f ? 0.0f : (float)line_.buckets() / exp2f_fast(lfc_); }
    float clockHz() const { return ratio_ * fs_; }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        for (int i = 0; i < n; ++i)
        {
            if (ctl_ == 0) control();
            ctl_ = (ctl_ + 1) % kCtl;
            ratio_ += dRatio_;
            gDry_.z += dDry_; gWet_.z += dWet_; gIn_.z += dIn_; gRegen_.z += dRegen_; gTone_.z += dTone_; gLevel_.z += dLevel_;

            const float l = inL[i], r = inR[i];
            const float x = 0.5f * (l + r);
            float v = x * gIn_.z + fb_;
            v = aa2_.run(aa1_.run(v));
            float c = comp_.compress(v);
            c = s_.bend ? biasClip(c) : softClip(c);   // the buckets' headroom
            float tapV = 0.0f;
            float y = line_.run(c, ratio_, s_.chips == kBoth ? &tapV : nullptr, s_.bend ? leak_ : 0.0f);
            y += hiss_ * rng_.next();
            if (s_.chips == kBoth) y = 0.62f * (y + tapV);
            y = rc2_.run(rc1_.run(y));
            y = comp_.expand(y);
            y = dc_.run(y);
            const float w = tone_.run(y) * gTone_.z;
            float fb = sat(w);
            if (s_.bend && scream_ > 0.0f)
            {
                const float raw = std::clamp(y * (1.0f + 3.0f * scream_), -0.7f, 0.7f);
                fb = (1.0f - scream_) * fb + scream_ * raw * (1.0f + 0.2f * scream_);
            }
            fb_ = fb * gRegen_.z;
            if (s_.bend) envIn_.run(std::fabs(x));
            float wet = w * gWet_.z;
            if (s_.bend && whine_ > 0.0f)
            {
                // clock whine: the clock's triangle leaks into the wet output after the compander and tone filter
                // (before 0.1.4 it went in ahead of them and was buried at about -73 dBFS)
                const float ph = line_.clockPhase();
                wet += whine_ * gWet_.z * (4.0f * std::fabs(ph - 0.5f) - 1.0f);
            }
            outL[i] = (l * gDry_.z + wet) * gLevel_.z;
            outR[i] = (r * gDry_.z + wet) * gLevel_.z;
        }
    }

private:
    // ---- control rate -------------------------------------------------------------------------------------------
    void setFilters(int model, bool force)
    {
        if (!force && model == filterModel_) return;
        filterModel_ = model;
        // 4-pole Butterworth around the line (the first run is a little darker than the revision)
        const float fc = model == kRed ? 5600.0f : 4600.0f;
        aa1_.set(fc, 0.541f, fs_); aa2_.set(fc, 1.307f, fs_);
        rc1_.set(fc, 0.541f, fs_); rc2_.set(fc, 1.307f, fs_);
        hiss_ = model == kRed ? 3.2e-4f : 2.2e-4f;
    }

    void control()
    {
        setFilters(s_.model, false);
        const int nChips = chainChips(s_.chips, s_.model);
        line_.setBuckets(nChips * kChipBuckets);
        line_.setTap(s_.chips == kBoth ? kChipBuckets : 0);

        // --- the clock ---
        float tChip = s_.delaySec > 0.0 ? (float)s_.delaySec / (float)nChips : chipSec(s_.time);
        tChip = std::clamp(tChip, kChipMinSec, kChipMaxSec);
        const float target = std::log2((float)kChipBuckets / tChip);
        if (lfc_ < 0.0f) lfc_ = target;
        lfc_ = slew_.a * (target - lfc_) + lfc_;
        float lfc = lfc_;
        const float delayNow = (float)(nChips * kChipBuckets) / exp2f_fast(lfc);
        // modulation: DEPTH = pitch swing, converted to a delay swing for this RATE and delay
        const float hz = rateHz(s_.rate);
        const float lv = lfo_.advance(hz, s_.wave, kCtl, fs_);
        const float d = std::clamp(s_.depth, 0.0f, 127.0f) / 127.0f;
        const float pitchSwing = 0.035f * d * d;                       // up to about +-0.6 semitone
        float m = std::min(pitchSwing / (2.0f * kPi * hz) / std::max(delayNow, 1e-3f), 0.45f);
        float mod = 1.0f + m * lv;
        // hand-played vibrato (expression with no ramp targets): offset within DEPTH's range
        const float vib = vibSlew_.run(s_.vibOn ? s_.vib : 0.5f);
        mod *= 1.0f + (vib - 0.5f) * 0.5f * std::max(d, 0.05f);
        // clock jitter: a slow random walk of a few hundredths of a percent
        jit_ += 0.02f * (rng_.next() - jit_ * 0.05f);
        mod *= 1.0f + 0.00025f * std::clamp(jit_, -3.0f, 3.0f);
        lfc -= std::log2(std::max(mod, 0.05f));
        if (s_.bend) lfc += bendClock(nChips);
        float fc = exp2f_fast(lfc);
        fc = std::clamp(fc, 200.0f, 140000.0f);
        ratioTarget_ = fc / fs_;
        if (first_) ratio_ = ratioTarget_;
        dRatio_ = (ratioTarget_ - ratio_) / (float)kCtl;

        // --- gains ---
        const float tn = std::clamp(s_.tone, 0.0f, 127.0f) / 127.0f;
        tone_.set(toneHz(s_.tone, s_.model), 0.62f, fs_);
        const float gTone = 1.0f + 0.9f * (1.0f - tn) * (1.0f - tn);
        const float rg = std::clamp(s_.regen, 0.0f, 127.0f) / 127.0f;
        float gRegen = rg * (s_.model == kRed ? 1.16f : 1.10f);
        if (s_.hold) gRegen = 1.22f;
        // mix: 50/50 at 3/4 of the way on the first run, a little past noon on the revision; wet boosted at the top
        const float mx = std::clamp(s_.mix, 0.0f, 127.0f) / 127.0f;
        const float u = std::pow(mx, s_.model == kRed ? 1.16f : 2.41f);
        float gDry = std::cos(0.5f * kPi * u);
        float gWet = std::sin(0.5f * kPi * u) * (1.0f + 0.35f * u * u * u * u);
        // bypass: true bypass cuts the circuit's input and output; TRAILS keeps the repeats (and any runaway) going
        float gIn = s_.on ? 1.0f : 0.0f;
        if (!s_.on) { gDry = 1.0f; if (!s_.trails) gWet = 0.0f; }
        const float gLevel = std::pow(10.0f, std::clamp(s_.levelDb, -60.0f, 12.0f) / 20.0f);
        if (first_)
        {
            gDry_.z = gDry; gWet_.z = gWet; gIn_.z = gIn; gRegen_.z = gRegen; gTone_.z = gTone; gLevel_.z = gLevel;
            first_ = false;
        }
        auto ramp = [&](const OnePole& g, float t, float& dv) { dv = gSlew_.a * (t - g.z) / (float)kCtl; };
        ramp(gDry_, gDry, dDry_); ramp(gWet_, gWet, dWet_); ramp(gIn_, gIn, dIn_); ramp(gRegen_, gRegen, dRegen_);
        ramp(gTone_, gTone, dTone_); ramp(gLevel_, gLevel, dLevel_);

        // --- bends (control-rate parts) ---
        if (s_.bend)
        {
            const float lk = std::clamp(s_.bLeak, 0.0f, 127.0f) / 127.0f;
            leak_ = std::min(0.35f, 0.09f * lk * lk * (float)nChips);   // charge lost per pass, more with more chips
            const float pp = std::clamp(s_.bPump, 0.0f, 127.0f) / 127.0f;
            comp_.setExpanderTime(0.010f * (1.0f + 40.0f * pp * pp), fs_);
            comp_.mismatch = 1.0f + 0.7f * pp;
            const float wh = std::clamp(s_.bWhine, 0.0f, 127.0f) / 127.0f;
            whine_ = 0.04f * wh * wh;
            scream_ = std::clamp(s_.bScream, 0.0f, 127.0f) / 127.0f;
        }
        else if (bentState_)
        {
            comp_.setExpanderTime(0.010f, fs_);
            comp_.mismatch = 1.0f;
            leak_ = whine_ = scream_ = 0.0f;
        }
        bentState_ = s_.bend;
    }

    // Clk Drop and Finger, in octaves of clock.
    float bendClock(int nChips)
    {
        (void)nChips;
        const float cd = std::clamp(s_.bClkDrop, 0.0f, 127.0f) / 127.0f;
        float oct = -3.0f * cd;                                        // down to 1/8 of the stock clock
        const float fg = std::clamp(s_.bFinger, 0.0f, 127.0f) / 127.0f;
        if (fg > 0.0f)
        {
            humPh_ += 50.0f * kCtl / fs_;
            if (humPh_ >= 1.0f) humPh_ -= 1.0f;
            walk_ += 0.08f * brng_.next() - 0.004f * walk_;
            walk_ = std::clamp(walk_, -2.0f, 2.0f);
            const float hum = std::sin(2.0f * kPi * humPh_);
            oct += fg * (0.04f * hum + 0.10f * walk_ - 1.2f * envIn_.z);
        }
        return oct;
    }

    // Bucket headroom with the bias trimmer off its factory point (bends): lopsided clipping.
    float biasClip(float c) const
    {
        if (s_.bBias == 1) return softClip(c);
        const float b = s_.bBias == 0 ? -0.32f : 0.32f;
        const float k = 1.7f;
        return (softClip(k * (c + b)) - softClip(k * b)) / k;
    }

    static float sat(float x) { return softClip(1.5f * x) * (1.0f / 1.5f); }   // the loop's op-amp / bucket saturation

    Settings s_;
    float fs_ = 48000.0f;
    Bbd<kMaxBuckets> line_;
    Lpf2 aa1_, aa2_, rc1_, rc2_, tone_;
    Hpf1 dc_;
    Compander comp_;
    Lfo lfo_;
    Rng rng_, brng_{ 0x7F4A7C15u };
    OnePole slew_, gSlew_, vibSlew_, envIn_;
    OnePole gDry_, gWet_, gIn_, gRegen_, gTone_, gLevel_;
    float dDry_ = 0, dWet_ = 0, dIn_ = 0, dRegen_ = 0, dTone_ = 0, dLevel_ = 0;
    float fb_ = 0.0f, lfc_ = -1.0f, ratio_ = 0.0f, ratioTarget_ = 0.0f, dRatio_ = 0.0f, jit_ = 0.0f, hiss_ = 3e-4f;
    float leak_ = 0.0f, whine_ = 0.0f, scream_ = 0.0f, walk_ = 0.0f, humPh_ = 0.0f;
    int ctl_ = 0, filterModel_ = -1;
    bool first_ = true, bentState_ = false;
};

// ----------------------------------------------------------------------------------------------------------------
// Ramping and expression: moves the knobs whose ON/OFF dips are on (Mix, Rate, Time, Regen, Depth).
// ----------------------------------------------------------------------------------------------------------------
class Ramper
{
public:
    void trigger() { pos_ = 0.0; dir_ = 1; }     // a ramp starts each time the pedal is engaged
    void reset() { pos_ = 0.0; dir_ = 1; }

    // Advances by dt seconds; one sweep takes sweepSec. BOUNCE: back and forth; otherwise one sweep, then park.
    float advance(double dt, double sweepSec, bool bounce)
    {
        const double step = dt / std::max(0.01, sweepSec);
        if (!bounce)
        {
            pos_ = std::min(1.0, pos_ + step);
            return (float)pos_;
        }
        pos_ += dir_ * step;
        if (pos_ >= 1.0) { pos_ = 2.0 - pos_; dir_ = -1; }
        if (pos_ <= 0.0) { pos_ = -pos_; dir_ = 1; }
        pos_ = std::clamp(pos_, 0.0, 1.0);
        return (float)pos_;
    }

    // Where a knob sits at ramp position w (0..1). SWEEP T: between the knob and the top; B: between the bottom and
    // the knob. RISE moves clockwise as w grows, FALL counter-clockwise.
    static float apply(float knob, float w, bool sweepTop, bool rise)
    {
        const float lo = sweepTop ? knob : 0.0f, hi = sweepTop ? 127.0f : knob;
        return rise ? lo + (hi - lo) * w : hi - (hi - lo) * w;
    }

private:
    double pos_ = 0.0;
    int dir_ = 1;
};

}  // namespace relapse
