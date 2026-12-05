# Relapse manual

Relapse is a stereo-in, stereo-out analog delay effect for Akai MPC standalones. It models a bucket-brigade
delay (BBD) line, in the style of the Tonal Recall pedal. Not affiliated with or endorsed by the makers of the
original hardware.

## Signal flow

```
in (L+R)/2 -> anti-alias filter -> compressor 2:1 -> BUCKET CHAIN (1, 2 or 4 chips, one clock)
           -> reconstruction filter -> expander 1:2 -> TONE -> wet
wet -> REGEN (with saturation) -> back into the bucket chain
dry (stereo, not changed) + wet -> MIX -> LEVEL -> out
```

The wet path is mono. The dry path stays stereo and does not go through the delay circuit.

## Models

| Model | Chips | Longest delay | Sound |
|---|---|---|---|
| BLUE | 2 | 550 ms | Darker, quieter |
| RED (default) | 4 | 1.1 s | Brighter, a little more noise, stronger runaway |

## PEDAL page

The left part of the page is the pedal face. The right part is the side panel.

### Pedal face

| Control | Range | What it does |
|---|---|---|
| TONE (RAMP) | 0 to 127; BLUE 420 Hz to 4.2 kHz, RED 520 Hz to 5.2 kHz | Low-pass filter on the repeats, inside the loop. Make-up gain is added as the filter closes. |
| TIME | 0 to 127; 20 to 275 ms for each chip | Sets the bucket clock. A change of TIME re-times the echoes in the chain, so they glide in pitch. Long delays get darker and alias. |
| MIX | 0 to 127; Dry to Wet | Dry to wet balance. On BLUE, 50/50 is at about three quarters. On RED, 50/50 is a little past the centre. At full, the wet level is boosted. |
| REGEN | 0 to 127; 0 % to Runaway | Amount of repeats. Above about 90 %, the loop gain is more than 1 and the delay self-oscillates. Saturation in the loop limits the level. |
| RATE | 0 to 127; 0.1 to 12 Hz | Speed of the clock modulation (LFO). |
| DEPTH | 0 to 127; 0 to 100 % | Pitch swing of the clock modulation. |
| Division toggle (TAP/MIDI) | 1/4, dotted 1/8, 1/8 | Note value for TAP and SYNC. With the DIVISION dip down: 1/8 triplet, 1/8 sextolet, 1/16. |
| Chips toggle (S / L / B) | S, L, B | S: one chip (20 to 275 ms). L: the full chain (BLUE 40 to 550 ms, RED 80 to 1100 ms). B: both, the tap after chip 1 and the end of the chain. |
| Wave toggle | Triangle, Sine, Square | Shape of the clock modulation. |
| TAP/HOLD footswitch | Push | Tap two times in time to set the delay. |
| Preset toggle | L, LIVE, R | L and R play the sound in that preset slot. LIVE plays the controls as they are. |
| BYPASS footswitch | On, Off | Turns the effect on or off. With the TRAILS dip on, the repeats continue after bypass. |

The TIME value shows the delay of the full chain. In SYNC MPC mode it shows the note value.

### Side panel

| Control | Range | What it does |
|---|---|---|
| RAMP | 0 to 127; 0.25 to 25 s | Time of one ramp sweep. On the pedal, TONE does this when a dip is on. Here RAMP has its own knob, so TONE always sets the tone. |
| EXP | 0 to 127; 0 to 100 % | The expression input. With CONTROL set to EXP, it moves the knobs that have their ON/OFF dip on. With no dips on, it adds vibrato inside the DEPTH range. |
| SYNC | Free, MPC | MPC: the MPC tempo and the division set the delay. |
| HOLD | Off, On | The TAP footswitch held down. The repeats run away into self-oscillation. On the MPC, HOLD latches: touch it again to release it. |
| LEVEL | -24 to +6 dB | Output level. |
| MODEL | BLUE, RED | Selects the model (see "Models"). |
| CONTROL (dip-picked knobs follow) | RAMP, EXP | RAMP: the dip-picked knobs ramp. EXP: they follow EXP. |
| SAVE L, SAVE R | Push | Stores the sound that plays now in preset slot L or R. |

### Preset slots

1. Set the controls to a sound.
2. Touch SAVE L (or SAVE R) to store it.
3. Set the preset toggle to L (or R) to play that slot. The controls on the screen do not move.
4. Touch a control to make it active again. That control leaves the slot value.
5. Set the preset toggle to LIVE to release all slot values.

The slots and the held values are saved with the project. The footswitch states are not part of a slot.

## DIPS page

The 16 dip switches of the pedal's top edge. They are saved with each preset slot.

### ON / OFF bank (right)

| Switch | What it does |
|---|---|
| MIX, RATE, TIME, REGEN, DEPTH | On: that knob ramps, or follows EXP when CONTROL is EXP. |
| BOUNCE | On: the ramp goes up and down all the time. Off: one sweep each time you engage the effect. |
| TRAILS | On: the repeats (and a runaway) continue after BYPASS. |
| MOTOBYP | Momentary bypass on the pedal. Relapse saves it, but it has no effect: MPC buttons latch. |

### RISE / FALL bank (left)

| Switch | What it does |
|---|---|
| MIX, RATE, TIME, REGEN, DEPTH | Down: that knob falls (turns back) while it ramps. Up: it rises. |
| SWEEP | B: the ramp goes between the bottom and the knob. T: between the knob and the top. |
| DIVISION | 1: 1/4, dotted 1/8, 1/8. 3: 1/8 triplet, 1/8 sextolet, 1/16. |
| CONTROL | P: TAP sets the delay. R: TAP sets the ramp time (divisions are two times slower). |

## BENT page

The BENT page is the circuit board of the delay with eight bends added. While BEND is down, the bends have no
effect and the output is the same as the stock model, sample for sample.

| Control | Range | What it does |
|---|---|---|
| Clk Drop | Stock, /1.00 to /8.00 | Divides the bucket clock. Delays get up to 8 times longer, darker, with more aliasing. |
| Finger | Off, 1 to 100 % | Body contact on the clock timing cap. The clock wanders, hums and follows the input. |
| Leak | Off, 1 to 100 % | Charge leaks from the buckets. Long echoes decay and become asymmetric. |
| Pump | Off, 1 to 100 % | The compressor and the expander do not agree. The repeats pump and breathe. |
| Whine | Off, 1 to 100 % | Clock bleed. A tone that follows the delay time. |
| Scream | Off, 1 to 100 % | Regen goes around the tone filter, into the supply rails. |
| Bias | LOW, TRIM, HIGH | Bucket bias trimmer. TRIM is the factory setting. LOW and HIGH clip asymmetrically. |
| BEND | Down, Up | Down: stock. Up: the bends are active. |

## Programs

| # | Name |
|---|---|
| 1 | Init |
| 2 | Slapback |
| 3 | Dark Repeats |
| 4 | Velvet Chorus |
| 5 | Seasick Vibrato |
| 6 | Both Wash |
| 7 | Runaway |
| 8 | Swell In |
| 9 | Bounce Time |
| 10 | Bent: Leaky Buckets |
| 11 | Bent: Scream Loop |
| 12 | Bent: Dying Clock |

## Procedures

### Set the delay to the song tempo

1. Set SYNC to MPC.
2. Set the Division toggle to the note value.
3. Start the MPC sequencer. TIME shows the note value.

### Set the delay with TAP

1. Set SYNC to Free.
2. Set the Division toggle to the note value.
3. Touch TAP two times, in time with the music.

### Make a chorus or a vibrato

1. Set the Chips toggle to S.
2. Set TIME low and REGEN to 0.
3. Set MIX to Wet for vibrato, or to the centre for chorus.
4. Turn RATE and DEPTH to set the speed and the amount.

### Make a swell

1. On the DIPS page, set the MIX ON/OFF dip to on.
2. Set SWEEP to B.
3. Set RAMP to the swell time.
4. Push BYPASS to engage the effect. MIX rises from the bottom to the knob value.

### Make a controlled runaway

1. Set REGEN above 90 %, or touch HOLD.
2. Turn TIME to bend the pitch of the oscillation.
3. Turn REGEN down, or touch HOLD again, to stop it.

## Limits

- The LFO rate range, the tone filter range and the B routing are taken from the pedal's manual, not measured
  from a pedal. B is the tap after the first chip plus the end of the chain.
- The pedal's MIDI is not modelled: MPC effects get no MIDI. The knob values are the pedal's MIDI CC values
  (CC14 Tone, CC15 Mix, CC16 Rate, CC17 Time, CC18 Regen, CC19 Depth, CC20 Ramp, CC100 Expression).
- MOTOBYP is saved but has no effect.
- The wet path is mono.

## CPU

On a desktop PC, the engine runs at about 220 times real time. The host simulator shows about 0.3 % of a
128-frame block on a desktop CPU. CPU use on an MPC is not measured. Expect a few percent of one core.

## Credits and licence

MIT, Copyright (c) 2026 GreasyCratez. All DSP is original. No code is copied from the pedal's firmware or from
GPL code.
