#!/usr/bin/env python3
"""Relapse skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

Three tabs (function keys):
  PEDAL   the pedal face as on the real enclosure (brushed aluminium, red knurled knobs, the navy logo band with its
          red crescent and red stripes): TONE (RAMP) MIX RATE / TIME REGEN DEPTH / TAP-MIDI division, S L B,
          wave shape / TAP-HOLD and BYPASS footswitches with the preset toggle between them. Beside it the SIDE panel
          (what the pedal does with its jacks and hidden gestures): RAMP, EXP, SYNC, HOLD, plus LEVEL, MODEL, CONTROL
          and the preset SAVE buttons. Q-Links: four columns (Bank Direction "Column"), the Key 61's knob column laid on
          each vertical strip of the pedal, top to bottom: knob, knob, toggle, footswitch; the side panel's RAMP column
          is the fourth.
  DIPS    the pedal's top edge, as photographed: three red knobs peeking over, the two red banks of eight dip
          switches with their printed legends (RISE/FALL bank left, ON/OFF bank right). Q-Links: four groups of four
          adjacent switches, left to right (Bank Direction "RowTopDown").
  BENT    the circuit-bent board (tools/bent_board.py + tools/bent_spec.py), the GreasyCratez BENT series. Q-Links:
          two rows of four (Bank Direction "RowTopDown").

One layout table drives both TUI.json and the preview renders, so the previews show the geometry the MPC gets (text
is approximate: the MPC draws values in Titillium Web).

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>]
        --preview also writes the catalog screenshot to <dir>/../screenshots/relapse.png.
"""
import argparse
import json
import math
import os
import random
import shutil
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, overlay_component)
import bent_board  # noqa: E402
import bent_spec   # noqa: E402
import face3d      # noqa: E402  the PEDAL page as a 3D scene (tools/stomp3d)
import stomp3d     # noqa: E402
import skin        # noqa: E402  (tools/stomp3d/skin.py)

CHASSIS = os.path.join(HERE, "chassis")
CH = None           # stomp3d.Chassis, loaded in main()
FACE_W = []         # face_widgets() as they landed on the baked page, filled in main()

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")

# ------------------------------------------------------------------------------------------------------------------
# Parameters: a mirror of src/relapse_params.h (checked against build/params.json)
# ------------------------------------------------------------------------------------------------------------------
PARAMS = ["Level", "Tone", "Mix", "Rate", "Ramp", "Time", "Regen", "Depth", "Expression",
          "Division", "Chips", "Wave", "Sync", "Tap", "Preset", "On", "Hold", "Control", "Model",
          "Dip Mix", "Dip Rate", "Dip Time", "Dip Regen", "Dip Depth", "Bounce", "Trails", "MoToByp",
          "Dir Mix", "Dir Rate", "Dir Time", "Dir Regen", "Dir Depth", "Tap Ctl", "Tap Div", "Sweep",
          "Save Left", "Save Right",
          "Clk Drop", "Finger", "Leak", "Pump", "Whine", "Scream", "Bias", "Bend"]
P = {n: i for i, n in enumerate(PARAMS)}
CHOICES = {"Division": ["1/4", "1/8.", "1/8"], "Chips": ["S", "L", "B"], "Wave": ["Triangle", "Sine", "Square"],
           "Sync": ["Free", "MPC"], "Preset": ["Left", "Live", "Right"], "Control": ["Ramp", "Exp"],
           "Model": ["Blue", "Red"], "Dir Mix": ["Rise", "Fall"], "Dir Rate": ["Rise", "Fall"],
           "Dir Time": ["Rise", "Fall"], "Dir Regen": ["Rise", "Fall"], "Dir Depth": ["Rise", "Fall"],
           "Tap Ctl": ["Delay", "Ramp"], "Tap Div": ["1", "3"], "Sweep": ["Bottom", "Top"], "Bias": ["Low", "Trim", "High"]}
BOOLS = ["Tap", "On", "Hold", "Dip Mix", "Dip Rate", "Dip Time", "Dip Regen", "Dip Depth", "Bounce", "Trails", "MoToByp",
         "Save Left", "Save Right", "Bend"]


def H(name):
    return "Parameter %d" % P[name]


# ------------------------------------------------------------------------------------------------------------------
# Palette (from photos of the red-knob pedal)
# ------------------------------------------------------------------------------------------------------------------
ALU_HI, ALU_LO = (236, 237, 240), (196, 198, 204)       # brushed aluminium
INK = (28, 28, 34)                                      # black print
NAVY, NAVY_HI = (24, 31, 66), (36, 46, 92)              # logo band
RED = (214, 38, 46)                                     # print red, stripes, crescent
RED_KNOB, RED_KNOB_HI, RED_KNOB_LO = (204, 30, 40), (246, 104, 104), (112, 10, 20)
SILVER_TXT = (226, 229, 238)
DIP_RED, DIP_RED_HI, DIP_RED_LO = (206, 40, 44), (230, 74, 70), (146, 22, 26)
SIDE_TOP, SIDE_BOT = (30, 38, 76), (16, 20, 44)         # side panel: the logo band's navy
SIDE_LINE = (150, 160, 200)
SIDE_TXT = (226, 230, 244)
LED_RED = (255, 64, 56)
BG = (14, 15, 22)
W, HT = 1280, 628
SS = 4

COLS, TOG_Y, LEG_Y, SIDE_A, SIDE_B, SIDE_C = face3d.COLS, face3d.TOG_Y, face3d.LEG_Y, face3d.SIDE_A, face3d.SIDE_B, face3d.SIDE_C


def font(path, size):
    return ImageFont.truetype(path, size)


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm"):
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2 + desc * 0.35 if anchor[1] == "m" else xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += w_ + track
    return total


def rotated_text(text, fnt, fill, track=1.5, pad=4, angle=90):
    tmp = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    widths = [tmp.textlength(ch, font=fnt) for ch in text]
    total = int(sum(widths) + track * (len(text) - 1)) + 2 * pad
    asc, desc = fnt.getmetrics()
    im = Image.new("RGBA", (total, asc + desc + 2 * pad), (0, 0, 0, 0))
    tracked(ImageDraw.Draw(im), (pad, pad), text, fnt, fill, track, anchor="lt")
    return im.rotate(angle, expand=True, resample=Image.BICUBIC)


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def radial(size, inner, outer, centre=(0.5, 0.5), power=1.0):
    im = Image.new("RGB", (size, size))
    px = im.load()
    cx, cy = centre[0] * size, centre[1] * size
    r = size / 2
    for y in range(size):
        for x in range(size):
            t = min(1.0, math.hypot(x - cx, y - cy) / r) ** power
            px[x, y] = mix(inner, outer, t)
    return im


def linear(w, h, c1, c2, angle_deg=90):
    im = Image.new("RGB", (w, h))
    px = im.load()
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    proj = [x * dx + y * dy for x, y in ((0, 0), (w, 0), (0, h), (w, h))]
    lo, hi = min(proj), max(proj)
    for y in range(h):
        for x in range(w):
            px[x, y] = mix(c1, c2, (x * dx + y * dy - lo) / (hi - lo))
    return im


def circle_mask(size, r, cx=None, cy=None):
    m = Image.new("L", (size, size), 0)
    cx = size / 2 if cx is None else cx
    cy = size / 2 if cy is None else cy
    ImageDraw.Draw(m).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    return m


def brushed(w, h, top, bot, seed=3, strength=10):
    """Brushed aluminium: a soft vertical gradient and faint horizontal grain (kept quiet: no loud texture)."""
    im = linear(w, h, top, bot, 90).convert("RGBA")
    grain = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(grain)
    rnd = random.Random(seed)
    for y in range(h):
        if rnd.random() < 0.55:
            a = rnd.randint(3, strength)
            col = (255, 255, 255, a) if rnd.random() < 0.5 else (60, 64, 76, a)
            x0 = rnd.randint(-w // 2, w // 2)
            d.line([(x0, y), (x0 + rnd.randint(w // 2, w * 2), y)], fill=col, width=1)
    return Image.alpha_composite(im, grain)


# ------------------------------------------------------------------------------------------------------------------
# DIPS page hardware (the PEDAL page's is baked: tools/face3d.py)
# ------------------------------------------------------------------------------------------------------------------
def dip_switch(on, w, h):
    """One slot of a red dip switch bank: a dark recess and a white slider (ON = slider down)."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    bw, bh = w * SS, h * SS
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=SS * 4, fill=rgba(DIP_RED_LO))
    d.rounded_rectangle([SS * 2, SS * 2, bw - SS * 2, bh - SS * 2], radius=SS * 3, fill=(112, 16, 20, 255))
    sh = int(bh * 0.46)
    y0 = bh - SS * 3 - sh if on else SS * 3
    d.rounded_rectangle([SS * 4, y0 + SS * 2, bw - SS * 4, y0 + sh + SS * 2], radius=SS * 3, fill=(60, 8, 10, 160))
    d.rounded_rectangle([SS * 4, y0, bw - SS * 4, y0 + sh], radius=SS * 3, fill=(248, 246, 244, 255))
    for k in range(3):
        yy = y0 + sh * (0.35 + 0.15 * k)
        d.line([(SS * 8, yy), (bw - SS * 8, yy)], fill=(200, 196, 196, 255), width=SS)
    return downsample(big, w, h)


# ------------------------------------------------------------------------------------------------------------------
# Printed symbols that light up: notes (division), wave shapes
# ------------------------------------------------------------------------------------------------------------------
def note(d, x, y, s, fill, flags=0, dot=False, stem=True):
    """A note head at (x, y) (centre), stem up, `flags` flags; s = head width."""
    hw, hh = s * 0.55, s * 0.40
    d.ellipse([x - hw, y - hh, x + hw, y + hh], fill=fill)
    if stem:
        sx = x + hw - s * 0.08
        d.line([(sx, y), (sx, y - s * 2.1)], fill=fill, width=max(1, int(s * 0.16)))
        for k in range(flags):
            fy = y - s * 2.1 + k * s * 0.55
            d.line([(sx, fy), (sx + s * 0.7, fy + s * 0.75)], fill=fill, width=max(1, int(s * 0.18)))
    if dot:
        d.ellipse([x + hw + s * 0.35, y - s * 0.16, x + hw + s * 0.67, y + s * 0.16], fill=fill)


def beamed(d, x, y, s, fill, count, beams=1, label=None):
    """`count` beamed notes, with an optional tuplet number above."""
    gap = s * 1.25
    xs = [x - gap * (count - 1) / 2 + k * gap for k in range(count)]
    for xx in xs:
        note(d, xx, y, s * 0.8, fill, stem=True)
    top = y - s * 0.8 * 2.1
    sx0 = xs[0] + s * 0.8 * 0.55 - s * 0.8 * 0.08
    sx1 = xs[-1] + s * 0.8 * 0.55 - s * 0.8 * 0.08
    for b in range(beams):
        d.line([(sx0, top + b * s * 0.4), (sx1, top + b * s * 0.4)], fill=fill, width=max(1, int(s * 0.24)))
    if label:
        tracked(d, ((sx0 + sx1) / 2, top - s * 0.8), label, font(FONT_SEMI, int(s * 1.1)), fill, track=0)


def draw_wave_icon(d, kind, cx, cy, w, h, fill, width):
    if kind == 0:
        d.polygon([(cx - w / 2, cy + h / 2), (cx, cy - h / 2), (cx + w / 2, cy + h / 2)], fill=fill)
    elif kind == 1:
        pts = [(cx - w / 2 + w * t / 30, cy - h / 2 * math.sin(2 * math.pi * t / 30)) for t in range(31)]
        d.line(pts, fill=fill, width=width, joint="curve")
    else:
        d.rectangle([cx - h / 2, cy - h / 2, cx + h / 2, cy + h / 2], fill=fill)


# ------------------------------------------------------------------------------------------------------------------
# Backgrounds
# ------------------------------------------------------------------------------------------------------------------
def enclosure(im, x0, y0, w, h, surface, outline, radius=26):
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 3, y0 + 6, x0 + w + 3, y0 + h + 6], radius=radius, fill=(0, 0, 0, 140))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)))
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    im.paste(surface, (x0, y0), m)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x0, y0, x0 + w - 1, y0 + h - 1], radius=radius, outline=rgba(outline, 220), width=2)
    d.rounded_rectangle([x0 + 3, y0 + 3, x0 + w - 4, y0 + h - 4], radius=radius - 3, outline=(255, 255, 255, 60), width=1)


# --- DIPS ---------------------------------------------------------------------------------------------------------
DIP_W, DIP_H, DIP_PITCH = 48, 98, 58
DIP_Y = 300
# As photographed from the pedal's top edge: left block RISE/FALL, right block ON/OFF, switch 8 .. 1 left to right.
DIP_BANKS = [
    ("RISE / FALL", ["Sweep", "Tap Div", "Tap Ctl", "Dir Depth", "Dir Regen", "Dir Time", "Dir Rate", "Dir Mix"],
     ["SWEEP", "DIVISION", "CONTROL", "DEPTH", "REGEN", "TIME", "RATE", "MIX"]),
    ("ON / OFF", ["MoToByp", "Trails", "Bounce", "Dip Depth", "Dip Regen", "Dip Time", "Dip Rate", "Dip Mix"],
     ["MOTOBYP", "TRAILS", "BOUNCE", "DEPTH", "REGEN", "TIME", "RATE", "MIX"]),
]
BLOCK_W = 8 * DIP_PITCH + 20
BLOCK_X = [(W - 2 * BLOCK_W - 90) // 2, (W - 2 * BLOCK_W - 90) // 2 + BLOCK_W + 90]
EDGE = (40, 124, W - 80, 340)                            # the top edge of the enclosure (x, y, w, h)


def dip_x(bank, k):
    return BLOCK_X[bank] + 10 + k * DIP_PITCH + (DIP_PITCH - DIP_W) // 2


DIP_NOTES = [
    ("MIX ... DEPTH (ON/OFF)", "Knobs that ramp, or follow EXP when CONTROL is set to EXP"),
    ("MIX ... DEPTH (RISE/FALL)", "Down = that knob falls (turns back) while it ramps"),
    ("BOUNCE", "On: back and forth all the time.  Off: one sweep each time you engage"),
    ("TRAILS", "Repeats (and a runaway) ring on after BYPASS"),
    ("MOTOBYP", "Momentary bypass on the pedal; saved here, no effect (MPC buttons latch)"),
    ("SWEEP", "Up B: between the bottom and the knob.  Down T: between the knob and the top"),
    ("DIVISION", "Up 1: 1/4, dotted 1/8, 1/8.  Down 3: 1/8 triplet, 1/8 sextolet, 1/16"),
    ("CONTROL", "Up P: TAP sets the delay.  Down R: TAP sets the ramp (twice as slow)"),
]


def draw_dips_tab():
    im = Image.new("RGBA", (W, HT), rgba(BG))
    im.alpha_composite(linear(W, HT, (26, 28, 40), (10, 10, 16), 90).convert("RGBA"))
    # three red knobs peeking over the edge, seen from the side
    for k, cx in enumerate((W // 2 - 300, W // 2, W // 2 + 300)):
        body = linear(96, 140, RED_KNOB_HI, RED_KNOB_LO, 0).convert("RGBA")
        kn = Image.new("RGBA", (96, 140), (0, 0, 0, 0))
        mk = Image.new("L", (96, 140), 0)
        ImageDraw.Draw(mk).rounded_rectangle([0, 0, 95, 139], radius=12, fill=255)
        kn.paste(body, (0, 0), mk)
        dk = ImageDraw.Draw(kn, "RGBA")
        for x in range(4, 92, 6):
            dk.line([(x, 6), (x, 64)], fill=(90, 6, 14, 120), width=2)
            dk.line([(x + 2, 6), (x + 2, 64)], fill=(255, 170, 170, 70), width=1)
        dk.line([(48, 0), (48, 30)], fill=(16, 12, 14, 255), width=4)
        im.alpha_composite(kn, (cx - 48, 10))
    ex, ey, ew, eh = EDGE
    enclosure(im, ex, ey, ew, eh, brushed(ew, eh, ALU_HI, ALU_LO, seed=7), (130, 132, 140), radius=18)
    d = ImageDraw.Draw(im, "RGBA")
    lab = font(FONT_SEMI, 16)
    pr = (150, 26, 32)                                    # the edge's print is a dark red
    for b, (bank, params, legends) in enumerate(DIP_BANKS):
        bx = BLOCK_X[b]
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([bx + 3, DIP_Y - 14 + 6, bx + BLOCK_W + 3, DIP_Y + DIP_H + 14 + 6], radius=6, fill=(40, 0, 0, 120))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)))
        body = linear(BLOCK_W, DIP_H + 28, DIP_RED_HI, DIP_RED, 90).convert("RGBA")
        m = Image.new("L", body.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, body.size[0] - 1, body.size[1] - 1], radius=6, fill=255)
        im.paste(body, (bx, DIP_Y - 14), m)
        d = ImageDraw.Draw(im, "RGBA")
        d.rounded_rectangle([bx, DIP_Y - 14, bx + BLOCK_W - 1, DIP_Y + DIP_H + 13], radius=6, outline=rgba(DIP_RED_LO), width=2)
        for k in range(8):
            x = dip_x(b, k)
            t = rotated_text(legends[k], lab, rgba(pr), track=1.3)
            im.alpha_composite(t, (int(x + DIP_W / 2 - t.width / 2), DIP_Y - 22 - t.height))
            d.line([(x + DIP_W / 2, DIP_Y - 20), (x + DIP_W / 2, DIP_Y - 16)], fill=rgba(pr), width=2)
        # bracket under MIX .. DEPTH: "Expression "or" Ramp Parameters"
        x0, x1 = dip_x(b, 3), dip_x(b, 7) + DIP_W
        yy = DIP_Y + DIP_H + 26
        d.line([(x0, yy - 8), (x0, yy), (x1, yy), (x1, yy - 8)], fill=rgba(pr), width=2)
        tracked(d, ((x0 + x1) / 2, yy + 16), 'EXPRESSION "OR" RAMP PARAMETERS', font(FONT_SEMI, 14), rgba(pr), track=1.6)
        # the bank's side box
        side_x = bx - 42 if b == 0 else bx + BLOCK_W + 10
        d.rounded_rectangle([side_x, DIP_Y - 6, side_x + 32, DIP_Y + DIP_H + 6], radius=4, outline=rgba(pr), width=2)
        top_word, bot_word = ("rise", "fall") if b == 0 else ("off", "on")
        for word, cy_ in ((top_word, DIP_Y + 24), (bot_word, DIP_Y + DIP_H - 24)):
            t = rotated_text(word, font(FONT_SEMI, 15), rgba(pr), track=1.2)
            im.alpha_composite(t, (side_x + 16 - t.width // 2, int(cy_ - t.height / 2)))
        d = ImageDraw.Draw(im, "RGBA")
    # caption
    tracked(d, (W / 2, ey + 22), "TOP EDGE  -  DIP SWITCHES (SAVED WITH EACH PRESET)", font(FONT_SEMI, 15), rgba(INK, 200), track=3)
    # position letters for the three option switches, under the left block (up / down)
    for k, (up, dn) in enumerate((("B", "T"), ("1", "3"), ("P", "R"))):
        x = dip_x(0, k) + DIP_W / 2
        tracked(d, (x, DIP_Y + DIP_H + 22), "%s / %s" % (up, dn), font(FONT_SEMI, 13), rgba(pr), track=1)
    # notes
    nf, bf = font(FONT_MED, 15), font(FONT_SEMI, 15)
    y0 = ey + eh + 18
    for i, (k, txt) in enumerate(DIP_NOTES):
        col, row = i // 4, i % 4
        x = 52 + col * 610
        y = y0 + row * 34
        d.text((x, y), k, font=bf, fill=(236, 238, 246, 255))
        d.text((x, y + 16), txt, font=nf, fill=(200, 206, 226, 230))
    return im


# ------------------------------------------------------------------------------------------------------------------
# Layout table: every live control, shared by TUI.json and the previews
# ------------------------------------------------------------------------------------------------------------------
def draw_div(k):
    """1/4, dotted 1/8, 1/8 and, under each, what DIVISION's "3" side gives: 1/8 triplet, 1/8 sextolet, 1/16."""
    def f(d, w, h, col):
        s = h * 0.20
        note(d, w * 0.5 - s * (0.75 if k == 1 else 0.45), h * 0.47, s, col, flags=min(k, 1), dot=k == 1)
        s2 = h * 0.13
        if k == 2:
            beamed(d, w / 2 - s2 * .3, h * 0.88, s2, col, 2, 2)
        else:
            beamed(d, w / 2 - s2 * 1.1, h * 0.88, s2, col, 3, 1)
            d.text((w / 2 + s2 * 2.1, h * 0.80), "36"[k], font=font(FONT_SEMI, int(h * 0.29)), fill=col, anchor="mm")
    return f


def draw_wave(k):
    def f(d, w, h, col):
        draw_wave_icon(d, k, w / 2, h / 2, h * 0.58, h * 0.46, col, max(2, int(h * 0.09)))
    return f


def face_widgets():
    """The PEDAL tab in FLAT page positions: tools/face3d.py builds the 3D scene from this table and skin.place() moves
    every control to where it landed on the baked page."""
    F, wg = face3d, []

    def knob(param, x, y, size=F.KNOB, dy=F.WIN_DY):
        wg.append(dict(kind="knob", param=param, cx=x, cy=y, wy=y + dy, size=size, style="red", ww=F.WIN_W, wh=F.WIN_H))

    def toggle(param, x, y, pos=(-1, 0, 1), s=1.0):
        wg.append(dict(kind="lever", param=param, cx=x, cy=y, pos=pos, s=s, frames=len(pos)))

    def legend(param, k, img, x, y, w, h, **kw):
        wg.append(dict(kind="legend", param=param, idx=k, n=3, x=int(x), y=int(y), w=w, h=h, img=img, fg=F.INK, hi=RED, **kw))

    def key(param, k, n, img, text, x, y, w, h, lit=(255, 52, 48), **kw):
        wg.append(dict(kind="button", param=param, id="%s %d" % (param, k), idx=k, n=n, cx=x, cy=y, w=w, h=h, text=text, lit=lit,
                       sizes=[18.5 if w < 80 else 20], glow=.55, pad=10, ink=F.STXT, ink_on=(255, 255, 255), on=img + "_on.png", off=img + "_off.png", **kw))

    for r, ky in enumerate((F.K1Y, F.K2Y)):
        for c in range(3):
            knob((("Tone", "Mix", "Rate"), ("Time", "Regen", "Depth"))[r][c], COLS[c], ky)
    toggle("Division", COLS[0], TOG_Y)
    for k in range(3):
        legend("Division", k, "lg_div_%d" % k, COLS[0] - 66 + k * 44, LEG_Y - 23, 44, 46, draw=draw_div(k), radius=11)
    toggle("Chips", COLS[1], TOG_Y)
    for k, t in enumerate("SLB"):
        legend("Chips", k, "lg_chips_%d" % k, COLS[1] - 57 + k * 38, LEG_Y - 16, 38, 32, text=t, size=23, track=0)
    toggle("Wave", COLS[2], TOG_Y)
    for k in range(3):
        legend("Wave", k, "lg_wave_%d" % k, COLS[2] - 57 + k * 38, LEG_Y - 16, 38, 32, draw=draw_wave(k))
    # LEDs: TAP/HOLD lights while HOLD is on, the middle one when a preset slot plays, BYPASS while engaged
    wg.append(dict(kind="led", param="Hold", cx=COLS[0], cy=F.LED_Y, colors=[LED_RED], strip="led_hold.png", frames=2))
    wg.append(dict(kind="led", param="Preset", cx=COLS[1], cy=F.LED_Y, colors=[LED_RED], strip="led_preset.png", frames=3, order=(1, 0, 1)))
    wg.append(dict(kind="led", param="On", cx=COLS[2], cy=F.LED_Y, colors=[LED_RED], strip="led_on.png", frames=2))
    # footswitches and the preset toggle
    wg.append(dict(kind="stomp", param="Tap", cx=COLS[0], cy=F.FS_Y, size=F.FS))
    wg.append(dict(kind="stomp", param="On", cx=COLS[2], cy=F.FS_Y, size=F.FS))
    toggle("Preset", COLS[1], F.PRE_Y, s=0.75)
    for k, (t, x, y, w) in enumerate((("L", -66, F.PRE_Y - 13, 30), ("LIVE", -29, F.PRE_Y - 51, 58), ("R", 36, F.PRE_Y - 13, 30))):
        legend("Preset", k, "lg_preset_%d" % k, COLS[1] + x, y, w, 26, text=t, size=19)
    # side panel, column A (the fourth Q-Link column)
    knob("Ramp", SIDE_A, F.S1Y, F.SKNOB, F.SWIN_DY)
    knob("Expression", SIDE_A, F.S2Y, F.SKNOB, F.SWIN_DY)
    toggle("Sync", SIDE_A, TOG_Y, (-1, 1))
    for k, t in enumerate(("FREE", "MPC")):
        key("Sync", k, 2, "pill_sync_%d" % k, t, SIDE_A - 36 + k * 72, F.SYNC_Y, 62, 34)
    wg.append(dict(kind="button", param="Hold", cx=SIDE_A, cy=F.HOLD_Y, size=100, lines=["HOLD", "RUNAWAY"], sizes=[21, 16.5], lit=(255, 52, 48), glow=.55,
                   ink=F.STXT, ink_on=(255, 255, 255), on="btn_hold_on.png", off="btn_hold_off.png"))
    # side panel, columns B / C (touch)
    knob("Level", SIDE_B, F.S1Y, F.SKNOB, F.SWIN_DY)
    for k, t in enumerate(("BLUE", "RED")):
        key("Model", k, 2, "pill_model_%d" % k, t, SIDE_C - 53 + k * 106, F.MODEL_Y, 92, 38, lit=((70, 130, 255), (255, 52, 48))[k])
    for k, t in enumerate(("RAMP", "EXP")):
        key("Control", k, 2, "pill_ctl_%d" % k, t, F.MID - 58 + k * 116, F.CTL_Y, 102, 40)
    for k, (p, t) in enumerate((("Save Left", "SAVE L"), ("Save Right", "SAVE R"))):
        key(p, 1, 1, "pill_save_%d" % k, t, F.MID - 58 + k * 116, F.SAVE_Y, 102, 42, momentary=True)
    return wg


def dips_widgets():
    wg = []
    for b, (_, params, _) in enumerate(DIP_BANKS):
        for k, p in enumerate(params):
            wg.append(dict(kind="dip", param=p, x=dip_x(b, k), y=DIP_Y, w=DIP_W, h=DIP_H))
    return wg


# ------------------------------------------------------------------------------------------------------------------
# TUI
# ------------------------------------------------------------------------------------------------------------------
FONT_NAME = "Titillium Web"
VALUE_COL = (240, 243, 252)


def children_for(widgets):
    ch = []
    for wd in widgets:
        p = wd["param"]
        remap = [("Data", H(p))]
        k = wd["kind"]
        if skin.baked(wd):
            ch.append(skin.entry_for(wd, H, remap))
        elif k == "legend":
            ch.append(entry("%s %d" % (p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", wd["idx"], wd["n"]),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "dip":
            ch.append(entry(p, "Button", button_data("dip_on.png", "dip_off.png", 1, 1),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
    return ch


def face_qcol(c):
    """The frame of Q-Link column c. HOLD's lamp sits over the TAP footswitch in the first column, not in HOLD's own."""
    face = [w for w in FACE_W if not (w["kind"] == "led" and w["param"] == "Hold")]
    rects = [[int(v) for v in skin.qrect(face, cols, ch=CH).split()] for cols in FACE_COLS]
    x, y, w, h = rects[c]
    if c < 3:                                                # the pedal's three frames share their top and bottom
        y, h = min(r[1] for r in rects[:3]), max(r[1] + r[3] for r in rects[:3]) - min(r[1] for r in rects[:3])
    return "%d %d %d %d" % (x, y, w, h)


def dip_qrect(g):
    b, k0 = g // 2, (g % 2) * 4
    x0 = dip_x(b, k0) - 5
    x1 = dip_x(b, k0 + 3) + DIP_W + 5
    return "%d %d %d %d" % (x0, DIP_Y - 8, x1 - x0, DIP_H + 16)


# The Key 61's four Q-Link knobs are one vertical column, so each bank is one vertical strip of the pedal, top to
# bottom, as it sits on the floor: the left strip (TONE, TIME, TAP/MIDI, TAP), the middle strip (MIX, REGEN, S L B,
# preset toggle), the right strip (RATE, DEPTH, wave, BYPASS), then the side panel's column (RAMP, EXP, SYNC, HOLD).
FACE_COLS = [["Tone", "Time", "Division", "Tap"], ["Mix", "Regen", "Chips", "Preset"],
             ["Rate", "Depth", "Wave", "On"], ["Ramp", "Expression", "Sync", "Hold"]]


def build_tui(cell_defs):
    defs = list(cell_defs.items())
    bgc = "ff0e0f16"
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    tabs = []
    specs = [("PEDAL", 0, "bg_pedal.png", FACE_W, [face_qcol(c) for c in range(4)]),
             ("DIPS", 1, "bg_dips.png", dips_widgets(), [dip_qrect(g) for g in range(4)])]
    for name, fk, bg, widgets, rects in specs:
        tabs.append(obj(("version", 1), ("tabName", name), ("fnKeyIndex", fk), ("fnKeySubIndex", 0),
                        ("componentDefinition", component_definition([], children_for(widgets), bgc, bg_image=bg)),
                        ("qlinkBoundsData", rects)))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs.append(obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 2), ("fnKeySubIndex", 0),
                    ("componentDefinition", component_definition([], bchildren, bgc, bg_image="bg_bent.png")),
                    ("qlinkBoundsData", brects)))
    replacements = [obj(("key", H(n)), ("value", list(ch))) for n, ch in CHOICES.items()]
    replacements += [obj(("key", H(n)), ("value", ["Off", "On"])) for n in BOOLS]
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


def build_qlinks():
    def qmap_rows(rows):
        m = {}
        for r, params in enumerate(rows):
            for c, p in enumerate(params):
                m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    def qmap_cols(cols):
        """Column banks (Bank Direction "Column"): column c, read top to bottom, is Q-Links 13+c, 9+c, 5+c, 1+c."""
        m = {}
        for c, params in enumerate(cols):
            for r, p in enumerate(params):
                m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    dips = [DIP_BANKS[0][1][0:4], DIP_BANKS[0][1][4:8], DIP_BANKS[1][1][0:4], DIP_BANKS[1][1][4:8]]
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(FACE_COLS))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "RowTopDown"), ("Q-Links", qmap_rows(dips))),
               obj(("Tab", 3), ("SubTab", 1), ("Bank Direction", "RowTopDown"), ("Q-Links", qmap_rows(bent_board.qlink_rows(bent_spec.SPEC))))]
    prog = qmap_cols(FACE_COLS)   # the same strips as the PEDAL tab
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", prog))


# ------------------------------------------------------------------------------------------------------------------
# Previews
# ------------------------------------------------------------------------------------------------------------------
DEMO = {"Level": 0.8, "Tone": 72, "Mix": 54, "Rate": 40, "Ramp": 64, "Time": 70, "Regen": 52, "Depth": 18, "Expression": 0,
        "Division": 0, "Chips": 1, "Wave": 1, "Sync": 0, "Preset": 1, "On": 1, "Hold": 0, "Control": 0, "Model": 1,
        "Dip Time": 1, "Bounce": 1, "Dir Regen": 1, "Sweep": 1}
DEMO_TEXT = {"Tone": "2.4 kHz", "Mix": "43 %", "Rate": "1.4 Hz", "Ramp": "3.4 s", "Time": "570 ms", "Regen": "41 %",
             "Depth": "14 %", "Expression": "0 %", "Level": "+0.0 dB"}


def norm_of(p):
    v = DEMO.get(p, 0)
    if p in CHOICES:
        return v / max(1, len(CHOICES[p]) - 1)
    if p in BOOLS or p == "Level":
        return float(v)
    return v / 127.0


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


def render_preview(bg, widgets, assets, qrect=None):
    im = bg.copy()
    d = ImageDraw.Draw(im, "RGBA")
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        if skin.baked(wd):
            skin.preview(im, wd, assets, norm_of, DEMO_TEXT.get(p, str(DEMO.get(p, ""))), font(FONT_SEMI, 21), VALUE_COL)
        elif k == "legend":
            on = int(round(norm_of(p) * (wd["n"] - 1))) == wd["idx"]
            im.alpha_composite(assets[wd["img"] + ("_on.png" if on else "_off.png")], (wd["x"], wd["y"]))
        elif k == "dip":
            im.alpha_composite(assets["dip_on.png" if DEMO.get(p, 0) else "dip_off.png"], (wd["x"], wd["y"]))
    for qr in (qrect or []):
        x, y, w, h = map(int, qr.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
    return im


# ------------------------------------------------------------------------------------------------------------------
def layout_check(widgets, rects):
    """Fails the build if a control pokes out of the page or a Q-Link frame cuts a control."""
    boxes = [(wd["param"], *(wd.get("cell") or wd.get("box") or (wd["x"], wd["y"], wd["w"], wd["h"]))) for wd in widgets if wd["kind"] != "led"]
    errs = []
    for name, x, y, w, h in boxes:
        if x < 0 or y < 0 or x + w > W or y + h > HT:
            errs.append("%s off the page (%d %d %d %d)" % (name, x, y, w, h))
        for qr in rects:
            qx, qy, qw, qh = map(int, qr.split())
            inside_x = x >= qx and x + w <= qx + qw
            inside_y = y >= qy and y + h <= qy + qh
            overlap = x < qx + qw and x + w > qx and y < qy + qh and y + h > qy
            if overlap and not (inside_x and inside_y):
                errs.append("Q-Link frame %s cuts %s (%d %d %d %d)" % (qr, name, x, y, w, h))
    return errs


def check_params(params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(PARAMS)))
    for p in params:
        if p["name"] in CHOICES and p.get("choices") and p["choices"] != CHOICES[p["name"]]:
            sys.exit("make_skin: choices of %s differ: %s" % (p["name"], p["choices"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--scene", help="only write the 3D scene for tools/stomp3d/bake.py into this folder")
    a = ap.parse_args()
    check_params(a.params)
    if a.scene:
        face3d.build(face_widgets()).export(a.scene)
        return
    global CH
    CH = stomp3d.Chassis(CHASSIS)
    FACE_W[:] = skin.place(CH, face_widgets())
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    skin.save_parts(CH, FACE_W, save, {"red": dict(color=(16, 10, 14), width=4.8, edge=(255, 150, 140, 90), r1=.80)}, FONT_SEMI)
    save("dip_on.png", dip_switch(True, DIP_W, DIP_H))
    save("dip_off.png", dip_switch(False, DIP_W, DIP_H))
    bg_pedal, bg_dips = CH.background(), draw_dips_tab()
    for n, im in (("bg_pedal.png", bg_pedal), ("bg_dips.png", bg_dips)):
        im.convert("RGB").save(os.path.join(a.out, n), optimize=True)

    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    cell_defs = skin.defs(FACE_W, VALUE_COL, toggle_overlay="")       # no MenuOverlay: the printed legends select the positions
    errs = layout_check(FACE_W, [face_qcol(c) for c in range(4)]) + layout_check(dips_widgets(), [dip_qrect(g) for g in range(4)])
    if errs:
        sys.exit("make_skin: layout problems:\n  " + "\n  ".join(errs))
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_tui(cell_defs)) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        render_preview(bg_pedal, FACE_W, assets).convert("RGB").save(os.path.join(a.preview, "Relapse - PEDAL (clean).png"))
        render_preview(bg_pedal, FACE_W, assets, [face_qcol(0)]).convert("RGB").save(os.path.join(a.preview, "Relapse - PEDAL.png"))
        render_preview(bg_pedal, FACE_W, assets, [face_qcol(c) for c in range(4)]).convert("RGB").save(
            os.path.join(a.preview, "Relapse - PEDAL q-links.png"))
        render_preview(bg_dips, dips_widgets(), assets, [dip_qrect(0)]).convert("RGB").save(os.path.join(a.preview, "Relapse - DIPS.png"))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Relapse - BENT.png"))
        # catalog screenshot, 1280 x 640: the PEDAL tab (1280 x 628) centred, the 6 px above and below filled with
        # the page's own edge rows
        page = render_preview(bg_pedal, FACE_W, assets).convert("RGB")
        shot = Image.new("RGB", (W, 640))
        top = (640 - HT) // 2
        shot.paste(page, (0, top))
        shot.paste(page.crop((0, 0, W, 1)).resize((W, top)), (0, 0))
        shot.paste(page.crop((0, HT - 1, W, HT)).resize((W, 640 - HT - top)), (0, top + HT))
        shots = os.path.join(os.path.dirname(os.path.abspath(a.preview)), "screenshots")
        os.makedirs(shots, exist_ok=True)
        shot.save(os.path.join(shots, "relapse.png"), optimize=True)
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
