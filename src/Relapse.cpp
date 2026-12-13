// Relapse.cpp - Relapse: a Tonal Recall-style analog bucket-brigade delay for standalone MPCs, with two models
// (BLUE: two chips, 550 ms; RED: four chips, 1100 ms).
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/relapse_engine.h (+ src/bbd.h), the parameter list in src/relapse_params.h. This file feeds
// the engine and does what the pedal's "digital brain" does around the analog path: ramping and expression on the
// knobs picked by the dip switches, tap tempo with note divisions (or the MPC's tempo), the runaway HOLD, bypass
// with or without trails, and the two preset slots of the bottom toggle.
//
// Threads: Relapse never calls the host and never writes its own
// parameters. TAP and SAVE L/R act on any change of their parameter (each touch flips it), so nothing has to reset
// them. prepare()/reset() only raise flags; the engine is prepared / reset at the start of the next block, on the
// audio thread. The MPC gives effects no MIDI, so the pedal's MIDI is not modelled; the knob values are its CCs.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "relapse_engine.h"
#include "relapse_params.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>   // std::this_thread::yield only: Relapse starts no threads
#include <vector>

using namespace relp;

class Relapse : public mpc::Plugin
{
public:
    Relapse() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, float def) { addParam(floatParam(id, name, 0.0f, 127.0f, def, "", 0)); };
        auto ch = [&](const char* id, const char* name, std::vector<std::string> c, int def) { addParam(choiceParam(id, name, std::move(c), def)); };
        auto momentary = [&](const char* id, const char* name) { Param p = boolParam(id, name, false); p.automatable = false; addParam(p); };
        addParam(floatParam("level", "Level", -24.0f, 6.0f, 0.0f, "dB", 1));
        // pedal face
        knob("tone", "Tone", 72);           // CC14: repeat filter (murky .. still dark)
        knob("mix", "Mix", 54);             // CC15: dry .. wet (50/50 a little past noon on the red run)
        knob("rate", "Rate", 40);           // CC16: modulation speed
        knob("ramp", "Ramp", 64);           // CC20: ramp time (TONE's second job on the pedal)
        knob("time", "Time", 70);           // CC17: delay (20..275 ms per chip)
        knob("regen", "Regen", 52);         // CC18: repeats; self-oscillation at the top
        knob("depth", "Depth", 18);         // CC19: modulation amount
        knob("expr", "Expression", 0);      // CC100: the expression pedal
        ch("division", "Division", { "1/4", "1/8.", "1/8" }, 0);       // TAP/MIDI toggle (dip "3": 1/8T 1/8S 1/16)
        ch("chips", "Chips", { "S", "L", "B" }, 1);                    // S L B toggle
        ch("wave", "Wave", { "Triangle", "Sine", "Square" }, 1);       // modulation shape toggle
        ch("sync", "Sync", { "Free", "MPC" }, 0);                       // follow the MPC's tempo (the pedal's MIDI clock)
        momentary("tap", "Tap");                                         // TAP footswitch: each touch is a tap
        ch("preset", "Preset", { "Left", "Live", "Right" }, 1);        // bottom toggle
        addParam(boolParam("on", "On", true));                           // BYPASS footswitch
        addParam(boolParam("hold", "Hold", false));                      // TAP held: runaway
        ch("control", "Control", { "Ramp", "Exp" }, 0);                // what moves the dip-picked knobs
        ch("model", "Model", { "Blue", "Red" }, 1);                     // first run (2 chips) or red revision (4 chips)
        // dip switches, ON/OFF bank
        addParam(boolParam("dip_mix", "Dip Mix", false));
        addParam(boolParam("dip_rate", "Dip Rate", false));
        addParam(boolParam("dip_time", "Dip Time", false));
        addParam(boolParam("dip_regen", "Dip Regen", false));
        addParam(boolParam("dip_depth", "Dip Depth", false));
        addParam(boolParam("dip_bounce", "Bounce", false));
        addParam(boolParam("dip_trails", "Trails", false));
        addParam(boolParam("dip_motobyp", "MoToByp", false));
        // dip switches, RISE/FALL bank
        ch("dir_mix", "Dir Mix", { "Rise", "Fall" }, 0);
        ch("dir_rate", "Dir Rate", { "Rise", "Fall" }, 0);
        ch("dir_time", "Dir Time", { "Rise", "Fall" }, 0);
        ch("dir_regen", "Dir Regen", { "Rise", "Fall" }, 0);
        ch("dir_depth", "Dir Depth", { "Rise", "Fall" }, 0);
        ch("dip_tapctl", "Tap Ctl", { "Delay", "Ramp" }, 0);
        ch("dip_tapdiv", "Tap Div", { "1", "3" }, 0);
        ch("dip_sweep", "Sweep", { "Bottom", "Top" }, 0);
        // preset slots
        momentary("savel", "Save Left");
        momentary("saver", "Save Right");
        // BENT page: circuit bends, plugin only; every one is inert while Bend is down
        knob("b_clkdrop", "Clk Drop", 0);
        knob("b_finger", "Finger", 0);
        knob("b_leak", "Leak", 0);
        knob("b_pump", "Pump", 0);
        knob("b_whine", "Whine", 0);
        knob("b_scream", "Scream", 0);
        ch("b_bias", "Bias", { "Low", "Trim", "High" }, 1);
        addParam(boolParam("b_bend", "Bend", false));
        if (numParams() != kNumParams) mpc::log("Relapse: parameter count mismatch");

        addPrograms();
        engine_.prepare(48000.0f);
        for (int i = 0; i < kNumParams; ++i) { eff_[i].store(getNormalised(i)); held_[i].store(false); }
        for (auto& sl : slots_) { sl.valid.store(false); for (auto& v : sl.v) v.store(0.0f); }
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { fs_ = newFs; engine_.prepare((float)fs_); resetPending_.store(true); }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) audioReset();
        int ready = kStageReady;
        if (stage_.compare_exchange_strong(ready, kStageReading, std::memory_order_acq_rel))
        {
            applyStaged();
            stage_.store(kStageIdle, std::memory_order_release);
        }
        updatePresetHold();

        const int n = ctx.numFrames;
        const double dt = (double)n / fs_;
        relapse::Settings s;
        s.levelDb = eff(kLevel);
        s.chips = effInt(kChips); s.wave = effInt(kWave); s.model = effInt(kModel);
        s.on = getBool(kOn); s.hold = getBool(kHold); s.trails = effBool(kDipTrails);
        s.bend = effBool(kBend);
        s.bClkDrop = eff(kBClkDrop); s.bFinger = eff(kBFinger); s.bLeak = eff(kBLeak); s.bPump = eff(kBPump);
        s.bWhine = eff(kBWhine); s.bScream = eff(kBScream); s.bBias = effInt(kBBias);
        s.tone = eff(kTone);

        // --- tap tempo (each touch of TAP flips the parameter) and note division ---
        const int divSet = effInt(kDipTapDiv) == 1 ? 1 : 0;
        const float divQ = relapse::kDivQ[divSet][std::clamp(effInt(kDivision), 0, 2)];
        const bool tapRamp = effInt(kDipTapCtl) == 1;
        const float tapN = getNormalised(kTap);
        if (tapN != lastTapN_)
        {
            lastTapN_ = tapN;
            if (lastTapSample_ >= 0)
            {
                const double sec = (double)(sampleCount_ - lastTapSample_) / fs_;
                if (sec > 0.03 && sec < 10.0)
                {
                    if (tapRamp) tapRampQ_ = sec;
                    else { tapQ_ = sec; tapTime_ = eff(kTime); }
                }
            }
            lastTapSample_ = sampleCount_;
        }
        if (tapQ_ > 0.0 && std::fabs(eff(kTime) - tapTime_) > 2.0f) tapQ_ = 0.0;   // moving TIME leaves tap tempo
        sampleCount_ += n;
        double delay = tapQ_ > 0.0 ? tapQ_ * divQ : 0.0;
        const mpc::Transport& tr = ctx.transport;
        if (effInt(kSync) == 1 && tr.valid && tr.tempoValid && tr.bpm > 20.0 && tr.bpm < 1000.0) delay = 60.0 / tr.bpm * divQ;
        s.delaySec = delay;

        // --- ramping / expression on the knobs whose ON/OFF dips are on ---
        float v[5] = { eff(kMix), eff(kRate), eff(kTime), eff(kRegen), eff(kDepth) };
        bool any = false;
        for (int k = 0; k < 5; ++k) any = any || effBool(kDipMix + k);
        const bool expMode = effInt(kControl) == 1;
        if (s.on && !prevOn_) ramper_.trigger();          // a ramp starts each time the pedal is engaged
        if (!s.on) ramper_.reset();                        // ... and resets while it is bypassed
        prevOn_ = s.on;
        if (any)
        {
            float w;
            if (expMode) w = eff(kExpression) / 127.0f;
            else
            {
                // TAP sets the ramp when the Tap Control dip says R; divisions run twice as slow for ramps
                const double sweep = (tapRamp && tapRampQ_ > 0.0) ? tapRampQ_ * divQ * 2.0 : relapse::rampSec(eff(kRamp));
                w = ramper_.advance(dt, sweep, effBool(kDipBounce));
            }
            const bool top = effInt(kDipSweep) == 1;
            for (int k = 0; k < 5; ++k)
                if (effBool(kDipMix + k)) v[k] = relapse::Ramper::apply(v[k], w, top, effInt(kDirMix + k) == 0);
        }
        s.mix = v[0]; s.rate = v[1]; s.time = v[2]; s.regen = v[3]; s.depth = v[4];
        // expression with no dips on: a hand-played vibrato inside DEPTH's range
        s.vibOn = expMode && !any;
        s.vib = eff(kExpression) / 127.0f;

        engine_.set(s);
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        engine_.process(inL, inR, outL, outR, n);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[32];
        const int iv = (int)std::lround(v);
        switch (index)
        {
            case kLevel: std::snprintf(buf, sizeof buf, "%+.1f dB", (double)v); out = buf; return true;
            case kTime:
            {
                if (getInt(kSync) == 1)
                {
                    out = std::string(relapse::kDivName[getInt(kDipTapDiv) == 1 ? 1 : 0][std::clamp(getInt(kDivision), 0, 2)]) + " sync";
                    return true;
                }
                const float ms = 1000.0f * relapse::delaySec(v, getInt(kChips), getInt(kModel));
                std::snprintf(buf, sizeof buf, ms < 1000.0f ? "%.0f ms" : "%.2f s", ms < 1000.0f ? (double)ms : (double)ms * 0.001);
                out = buf; return true;
            }
            case kTone:
            {
                const float hz = relapse::toneHz(v, getInt(kModel));
                std::snprintf(buf, sizeof buf, hz < 1000.0f ? "%.0f Hz" : "%.1f kHz", hz < 1000.0f ? (double)hz : (double)hz * 0.001);
                out = buf; return true;
            }
            case kRate:
            {
                const float hz = relapse::rateHz(v);
                std::snprintf(buf, sizeof buf, hz < 1.0f ? "%.2f Hz" : "%.1f Hz", (double)hz);
                out = buf; return true;
            }
            case kRamp:
            {
                const double sec = relapse::rampSec(v);
                std::snprintf(buf, sizeof buf, sec < 10.0 ? "%.1f s" : "%.0f s", sec);
                out = buf; return true;
            }
            case kRegen:
                if (iv >= 116) { out = "Runaway"; return true; }
                std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(v / 1.27f));
                out = buf; return true;
            case kMix:
                if (iv <= 0) { out = "Dry"; return true; }
                if (iv >= 127) { out = "Wet"; return true; }
                std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(v / 1.27f));
                out = buf; return true;
            case kDepth: case kExpression:
                std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(v / 1.27f));
                out = buf; return true;
            case kTap: case kSaveL: case kSaveR: out = ""; return true;
            case kBClkDrop:
                if (iv <= 0) { out = "Stock"; return true; }
                std::snprintf(buf, sizeof buf, "/%.2f", (double)std::exp2(3.0f * v / 127.0f));
                out = buf; return true;
            case kBFinger: case kBLeak: case kBPump: case kBWhine: case kBScream:
                if (iv <= 0) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(v / 1.27f));
                out = buf; return true;
            default: break;
        }
        if (index < kNumParams && param(index).kind == mpc::Param::Kind::Float)
        {
            std::snprintf(buf, sizeof buf, "%d", iv);
            out = buf; return true;
        }
        return false;
    }

    // ----- preset slots: saved with the project ---------------------------------------------------------------
    // "RLP1" | u32 nParams | slot L {u8 valid, f32 x n} | slot R {...} | held {u8 x n} | held values {f32 x n}
    void saveExtraState(std::vector<uint8_t>& out) override
    {
        out.clear();
        auto put = [&](const void* p, size_t n) { const uint8_t* b = (const uint8_t*)p; out.insert(out.end(), b, b + n); };
        const uint32_t magic = kMagic, np = kNumParams;
        put(&magic, 4); put(&np, 4);
        for (const SlotA& sl : slots_)
        {
            const uint8_t valid = sl.valid.load() ? 1 : 0;
            put(&valid, 1);
            for (const auto& x : sl.v) { const float f = x.load(); put(&f, 4); }
        }
        for (const auto& h : held_) { const uint8_t b = h.load() ? 1 : 0; put(&b, 1); }
        for (const auto& e : eff_) { const float f = e.load(); put(&f, 4); }
    }

    void loadExtraState(const uint8_t* data, size_t size) override
    {
        uint32_t magic = 0, np = 0;
        if (data == nullptr || size < 8) return;
        std::memcpy(&magic, data, 4); std::memcpy(&np, data + 4, 4);
        // a state from a version with fewer parameters holds fewer; the rest keep their current values
        if (magic != kMagic || np == 0 || np > (uint32_t)kNumParams) return;
        const size_t slotBytes = 1 + sizeof(float) * np;
        if (size < 8 + 2 * slotBytes + np * (1 + sizeof(float))) return;
        for (;;)   // take the staging buffer (UI thread, microseconds) while the audio thread is not reading it
        {
            int st = stage_.load(std::memory_order_acquire);
            if (st != kStageReading && stage_.compare_exchange_weak(st, kStageWriting, std::memory_order_acq_rel)) break;
            std::this_thread::yield();
        }
        size_t pos = 8;
        for (int k = 0; k < 2; ++k)
        {
            staged_.valid[k] = data[pos] != 0; pos += 1;
            for (int i = (int)np; i < kNumParams; ++i) staged_.v[k][i] = getNormalised(i);
            std::memcpy(staged_.v[k], data + pos, sizeof(float) * np); pos += sizeof(float) * np;
        }
        for (int i = 0; i < kNumParams; ++i) staged_.held[i] = i < (int)np && data[pos + i] != 0;
        pos += np;
        for (int i = (int)np; i < kNumParams; ++i) staged_.heldV[i] = getNormalised(i);
        std::memcpy(staged_.heldV, data + pos, sizeof(float) * np);
        stage_.store(kStageReady, std::memory_order_release);   // taken over by the audio thread (applyStaged)
    }

private:
    static constexpr uint32_t kMagic = 0x31504C52;   // "RLP1"
    struct SlotA { std::atomic<bool> valid; std::atomic<float> v[kNumParams]; };
    struct Staged { bool valid[2]; float v[2][kNumParams]; bool held[kNumParams]; float heldV[kNumParams]; };

    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Relapse";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('R', 'l', 'p', 's');   // == "uid" in plugin.json
        i.version = 1030;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;
        i.wantsMidi = false;
        i.tailSamples = 0;     // repeats and runaway ring on
        return i;
    }

    // What a preset slot stores: everything that shapes the sound, not the footswitches, the toggle itself, the
    // momentary buttons or the output level.
    static bool inPreset(int i)
    {
        return i != kLevel && i != kTap && i != kPreset && i != kOn && i != kHold && i != kSaveL && i != kSaveR;
    }

    float eff(int i) const { return param(i).toPlain(eff_[i].load(std::memory_order_relaxed)); }
    int effInt(int i) const { return (int)std::lround(eff(i)); }
    bool effBool(int i) const { return eff(i) >= 0.5f; }

    // Audio thread only. The preset toggle, the pedal's way: moving it to L or R plays that slot without moving any
    // control; each held value lets go as soon as its own control is touched (the pedal dims its LED). LIVE releases
    // them all. SAVE L / SAVE R store what is playing now.
    void updatePresetHold()
    {
        for (int k = 0; k < 2; ++k)
        {
            const int p = k == 0 ? kSaveL : kSaveR;
            const float sv = getNormalised(p);
            if (sv == lastSave_[k]) continue;
            lastSave_[k] = sv;
            for (int i = 0; i < kNumParams; ++i) slots_[k].v[i].store(inPreset(i) ? eff_[i].load() : 0.0f);
            slots_[k].valid.store(true);
        }
        const int pr = getInt(kPreset);
        if (pr != lastPreset_)
        {
            lastPreset_ = pr;
            const bool recall = pr != 1 && slots_[pr == 0 ? 0 : 1].valid.load();
            for (int i = 0; i < kNumParams; ++i)
            {
                const bool hold = recall && inPreset(i);
                held_[i].store(hold);
                if (hold) { eff_[i].store(slots_[pr == 0 ? 0 : 1].v[i].load()); heldAt_[i] = getNormalised(i); }
            }
        }
        for (int i = 0; i < kNumParams; ++i)
        {
            const float cur = getNormalised(i);
            if (held_[i].load(std::memory_order_relaxed))
            {
                if (cur == heldAt_[i]) continue;
                held_[i].store(false, std::memory_order_relaxed);
            }
            eff_[i].store(cur, std::memory_order_relaxed);
        }
    }

    void audioReset()
    {
        engine_.reset();
        ramper_.reset();
        prevOn_ = false;
        tapQ_ = 0.0; tapRampQ_ = 0.0; lastTapSample_ = -1; lastTapN_ = getNormalised(kTap);
        lastSave_[0] = getNormalised(kSaveL); lastSave_[1] = getNormalised(kSaveR);
        lastPreset_ = getInt(kPreset);
        for (int i = 0; i < kNumParams; ++i) { held_[i].store(false); eff_[i].store(getNormalised(i)); }
    }

    void applyStaged()
    {
        for (int k = 0; k < 2; ++k)
        {
            for (int i = 0; i < kNumParams; ++i) slots_[k].v[i].store(staged_.v[k][i]);
            slots_[k].valid.store(staged_.valid[k]);
        }
        for (int i = 0; i < kNumParams; ++i)
        {
            const bool hold = staged_.held[i] && inPreset(i);
            held_[i].store(hold);
            if (hold) { eff_[i].store(staged_.heldV[i]); heldAt_[i] = getNormalised(i); }
        }
    }

    // ----- factory programs ------------------------------------------------------------------------------------
    void addPrograms()
    {
        std::vector<float> def((size_t)numParams());
        for (int i = 0; i < numParams(); ++i) def[(size_t)i] = param(i).def;
        struct KV { int p; float v; };
        auto prog = [&](const char* name, std::initializer_list<KV> kv) {
            std::vector<float> v = def;
            for (const KV& x : kv) v[(size_t)x.p] = x.v;
            addProgram(name, v);
        };
        prog("Init", {});
        prog("Slapback", { { kChips, 0 }, { kTime, 72 }, { kRegen, 18 }, { kTone, 100 }, { kMix, 48 }, { kDepth, 0 } });
        prog("Dark Repeats", { { kTime, 84 }, { kRegen, 74 }, { kTone, 28 }, { kMix, 56 }, { kDepth, 14 } });
        prog("Velvet Chorus", { { kChips, 0 }, { kTime, 4 }, { kRegen, 0 }, { kMix, 127 }, { kRate, 52 }, { kDepth, 92 }, { kWave, 1 }, { kTone, 127 } });
        prog("Seasick Vibrato", { { kChips, 0 }, { kTime, 10 }, { kRegen, 0 }, { kMix, 127 }, { kRate, 86 }, { kDepth, 127 }, { kWave, 0 }, { kTone, 120 } });
        prog("Both Wash", { { kChips, 2 }, { kTime, 92 }, { kRegen, 84 }, { kTone, 46 }, { kMix, 60 }, { kDepth, 40 }, { kRate, 30 }, { kLevel, -5.5f } });
        prog("Runaway", { { kTime, 70 }, { kRegen, 120 }, { kTone, 62 }, { kMix, 64 }, { kDepth, 30 } });
        prog("Swell In", { { kTime, 90 }, { kRegen, 60 }, { kMix, 70 }, { kDipMix, 1 }, { kDipSweep, 0 }, { kRamp, 70 } });
        prog("Bounce Time", { { kTime, 60 }, { kRegen, 70 }, { kMix, 60 }, { kDipTime, 1 }, { kDipBounce, 1 }, { kDipSweep, 1 }, { kRamp, 58 } });
        prog("Bent: Leaky Buckets", { { kTime, 96 }, { kRegen, 90 }, { kTone, 60 }, { kMix, 64 }, { kBend, 1 }, { kBLeak, 92 }, { kBClkDrop, 30 } });
        prog("Bent: Scream Loop", { { kTime, 60 }, { kRegen, 104 }, { kTone, 80 }, { kMix, 62 }, { kBend, 1 }, { kBScream, 84 }, { kBBias, 2 } });
        prog("Bent: Dying Clock", { { kTime, 80 }, { kRegen, 70 }, { kMix, 62 }, { kBend, 1 }, { kBClkDrop, 80 }, { kBFinger, 60 }, { kBWhine, 46 }, { kBPump, 50 } });
    }

    relapse::Engine engine_;
    relapse::Ramper ramper_;
    double fs_ = 48000.0;
    bool prevOn_ = false;
    int64_t sampleCount_ = 0, lastTapSample_ = -1;
    double tapQ_ = 0.0, tapRampQ_ = 0.0;
    float tapTime_ = 0.0f, lastTapN_ = 0.0f;
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
    SlotA slots_[2];
    std::atomic<float> eff_[kNumParams];
    std::atomic<bool> held_[kNumParams];
    float heldAt_[kNumParams] = {};
    float lastSave_[2] = { 0.0f, 0.0f };
    int lastPreset_ = 1;
    enum { kStageIdle, kStageWriting, kStageReady, kStageReading };
    Staged staged_{};
    std::atomic<int> stage_{ kStageIdle };
};

GC_PLUGIN_ENTRY(Relapse)
