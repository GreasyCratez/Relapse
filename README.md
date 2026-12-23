# Relapse

Relapse is an analog bucket-brigade delay effect for Akai MPC standalones. It is a Tonal Recall-style delay with
two models: BLUE (two chips, up to 550 ms) and RED (four chips, up to 1.1 s).
Not affiliated with or endorsed by the makers of the original hardware.

![Relapse PEDAL page](docs/screenshots/relapse.png)

## Requirements

- An MPC with MPC OS 3.10.1 or later.
- Plugin support on. Go to **Preferences > Enhancements (Beta)**. Turn on **Enable Enhancements** and
  **External Plugin Support**.

## Install

**With the OpenMPC Plugin Manager:** find Relapse (id `relapse`) in the
[OpenMPC catalog](https://open-mpc.github.io/). Select it, push **Apply**, and let the MPC restart.

**By hand:**

1. Download `Relapse-<version>-mpc-sdk.zip` from the [Releases](../../releases) page.
2. Unzip it.
3. Copy the folder `GreasyCratez - VST - Relapse` into a folder named `VST2 Plugins` at the top of an MPC drive.
4. Restart the MPC.
5. Add Relapse as an insert effect: **External VST Plugins > GreasyCratez > Relapse**.

## MPC Sample (Knob FX)

Relapse also runs on the MPC Sample as Knob FX. It needs firmware 1.4.0 or later. Turn on
**MIDI Config > Dev Enhancements (Beta) > Custom Plug-In Support**. Install it through the microSD card in
SD Card Access mode. On the MPC Sample, these six parameters are the full interface:

| Knob | Parameter | SHIFT + knob | Parameter |
|---|---|---|---|
| 1 | Time | 1 | Tone |
| 2 | Regen | 2 | Depth |
| 3 | Mix | 3 | Rate |

## Pages and Q-Links

On the PEDAL page, each Q-Link bank is one column of the screen. Read each column from top to bottom: the top
Q-Link turns the top control. Touch a control to put its bank on the Q-Links.

**PEDAL** (the pedal face and a side panel):

| Column | Q-Links, top to bottom |
|---|---|
| 1 (left) | Tone, Time, Division, Tap |
| 2 (centre) | Mix, Regen, Chips (S / L / B), Preset |
| 3 (right) | Rate, Depth, Wave, Bypass |
| 4 (side panel) | Ramp, Exp, Sync, Hold |

Level, Model, Control and SAVE L / SAVE R are touch controls on the side panel. Program Mode Q-Links use the
same four columns.

**DIPS** (the 16 dip switches of the pedal's top edge). This page keeps rows. The switches sit in one horizontal
row on the pedal, so each Q-Link bank is four adjacent switches, from left to right:

| Bank | Q-Links, left to right |
|---|---|
| 1 | Sweep, Division, Control, Depth (rise / fall) |
| 2 | Regen, Time, Rate, Mix (rise / fall) |
| 3 | MoToByp, Trails, Bounce, Depth (on / off) |
| 4 | Regen, Time, Rate, Mix (on / off) |

**BENT** (the circuit-bent board; all bends have no effect while BEND is down). This page uses rows, as on
every GreasyCratez BENT board: each Q-Link bank is one row of four panels, from left to right.

| Row | Q-Links, left to right |
|---|---|
| 1 (top) | Clk Drop, Finger, Leak, Pump |
| 2 (bottom) | Whine, Scream, Bias, Bend |

The full description of every control is in [docs/MANUAL.md](docs/MANUAL.md).

| PEDAL with Q-Link columns | DIPS | BENT |
|---|---|---|
| ![PEDAL](<docs/skin-preview/Relapse - PEDAL q-links.png>) | ![DIPS](<docs/skin-preview/Relapse - DIPS.png>) | ![BENT](<docs/skin-preview/Relapse - BENT.png>) |

## Tested on

From [tested.json](tested.json):

| Version | Device | MPC OS | Date |
|---|---|---|---|
| 0.1.1 | MPC Key 61 | 3.10.1.12 | 2026-12-05 |
| 0.1.2 | MPC Key 61 | 3.10.1.12 | 2026-12-06 |
| 0.1.3 | MPC Key 61 | 3.10.1.12 | 2026-12-12 |
| 0.1.4 | MPC Key 61 | 3.11.0.12 | 2026-12-17 |
| 0.2.0 | MPC Key 61 | 3.11.0.12 | 2026-12-22 |

Version 0.1.1 is also checked on a computer: 39 DSP checks, the SDK validator (0 errors, 0 warnings) and the
host simulator (20 of 20 checks pass).

## Build from source

Put this folder in the `plugins/` folder of Akai's
[MPC Plugin SDK](https://github.com/inmusic-software/mpc-plugin-builder-sdk), then run
`python tools/build_all.py` (needs Python with Pillow and numpy).
Release steps: [docs/RELEASING.md](docs/RELEASING.md).

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez).

## Licence

MIT ([LICENSE](LICENSE)), Copyright (c) 2026 GreasyCratez. All DSP is original. Skin fonts: Barlow Semi Condensed
and Sedgwick Ave, SIL Open Font License ([tools/fonts/OFL.txt](tools/fonts/OFL.txt),
[tools/fonts/OFL-SedgwickAve.txt](tools/fonts/OFL-SedgwickAve.txt)). Built with Akai's MPC Plugin SDK.

## Changes

- **0.2.0 (2026-12-22)** the PEDAL page in 3D: the silver-white pedal and its navy side panel on a wooden desk, bigger print, glass value windows, real push keys. Sound, parameters and Q-Links unchanged. Tested on the MPC Key 61 (MPC OS 3.11.0.12) on 2026-12-22.
- **0.1.4 (2026-12-16)** BENT Whine is now clearly audible at full: the clock whine is added to the wet output after the compander and tone filter instead of before them (it was about -73 dBFS). Off and Bend Off paths unchanged. Tested on the MPC Key 61 (MPC OS 3.11.0.12) on 2026-12-17.
- **0.1.3 (2026-12-12)** picking a preset in the MPC's PRESET menu now moves the knobs on the screen to the preset's values. Before, the sound changed but the knobs kept showing the old settings. Sound and parameters unchanged.
- **0.1.2 (2026-12-06)** Level-matched: switching it on no longer jumps in volume against the dry signal (Both Wash LEVEL -5.5 dB). Runaway and Bent: Scream Loop are self-oscillating, exempt.
- **0.1.1** PEDAL page and Program Mode: Q-Links changed from rows to columns. Sound, parameters and programs do
  not change.
- **0.1.0** First version.
