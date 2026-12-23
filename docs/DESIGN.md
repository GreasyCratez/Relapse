# Relapse design notes

## 3D face (0.2.0, 2026-12-22)

Skin only; `skins/Q-Links.json` is byte-identical to 0.1.4's. The PEDAL page is one baked picture: `tools/face3d.py` holds the
artwork and the flat positions, `tools/stomp3d/` is the family kit (its README has the loop), `tools/chassis/` the checked-in
results. Re-bake with `python tools/stomp3d/bake.py` (Blender 5.1); `build_all.py` never needs Blender.

- The letters of RELAPSE and ANALOG DELAY are spaced so that every Q-Link frame edge falls between two letters. Move the word
  and `tools/stomp3d/check.py` will report cuts.
- HOLD's lamp sits over the TAP footswitch (first column) while the HOLD key is in the fourth: `face_qcol()` leaves the lamp
  out of the fourth column's frame.
- The toggles open no menu overlay: their printed legends select the positions.
