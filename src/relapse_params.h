// relapse_params.h - Relapse parameter list.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, Q-Links and the MPC Sample knob mapping depend
// on it). Only ever append.
//
// The six knobs and RAMP hold the pedal's own MIDI value (0..127): CC14 Tone, CC15 Mix, CC16 Rate, CC17 Time,
// CC18 Regen, CC19 Depth, CC20 Ramp, CC100 Expression (pedal MIDI manual). kCC is that map, drawn on the skin.

#pragma once

namespace relp {

enum P
{
    kLevel,                                        // output level (plugin only); parameter 0, nudged by the host
    // --- pedal face and side panel ----------------------------------------------------------------------------------
    kTone, kMix, kRate, kRamp,
    kTime, kRegen, kDepth, kExpression,
    kDivision, kChips, kWave, kSync,
    kTap, kPreset, kOn, kHold,
    // --- side panel (touch) --------------------------------------------------------------------------------------
    kControl, kModel,
    // --- dip switches: ON/OFF bank (expression or ramp targets + options), RISE/FALL bank -----------------------
    kDipMix, kDipRate, kDipTime, kDipRegen, kDipDepth, kDipBounce, kDipTrails, kDipMoToByp,
    kDirMix, kDirRate, kDirTime, kDirRegen, kDirDepth, kDipTapCtl, kDipTapDiv, kDipSweep,
    // --- preset slots ------------------------------------------------------------------------------------------
    kSaveL, kSaveR,
    // --- BENT page: circuit bends, all inert while Bend is down -------------------------------------------------
    kBClkDrop, kBFinger, kBLeak, kBPump, kBWhine, kBScream, kBBias, kBend,
    kNumParams
};

// Pedal CC per parameter (-1 = plugin only).
constexpr int kCC[kNumParams] = {
    -1,
    14, 15, 16, 20,
    17, 18, 19, 100,
    21, -1, -1, 51,
    93, -1, 102, -1,
    -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
};

}  // namespace relp
