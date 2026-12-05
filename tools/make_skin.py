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

# Geometry: the pedal face (left) and the side panel (right)
FACE_X, FACE_Y, FACE_W, FACE_H = 14, 6, 540, 616
COLS = [FACE_X + 100, FACE_X + 270, FACE_X + 440]       # knob / toggle / footswitch columns
SIDE_X, SIDE_W = 574, 692
SIDE_A = 660                                             # side panel column: the fourth Q-Link column
SIDE_B, SIDE_C = 850, 1080
KNOB, SIDE_KNOB = 92, 84
K1Y, K2Y = 72, 214                                       # knob centres
TOG_Y, TOG = 346, 60
BAND_Y0, BAND_Y1 = 420, 496
LED_Y = 514
FS_Y, FS = 580, 70
PRESET_Y = 574
NAME_DY, PILL_DY = 10, 22                                # name centre / value pill top below the knob's bottom edge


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
# Hardware pieces
# ------------------------------------------------------------------------------------------------------------------
def knob_strip(size, frames=127, sweep=300.0):
    """The pedal's knob from above: red anodised aluminium, a knurled skirt, a machined top, a black pointer line."""
    big = size * SS
    c, cy = big / 2, big * 0.48
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([big * 0.06, big * 0.10, big * 0.97, big * 1.0], fill=(0, 0, 0, 120))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(big * 0.035)))
    # knurled skirt: fine ridges, lit from the top left
    rim_r = big * 0.47
    rim = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(rim)
    n = 110
    for k in range(n):
        a0 = 2 * math.pi * k / n
        a1 = 2 * math.pi * (k + 1) / n
        light = 0.5 + 0.5 * math.cos(a0 + 2.3)
        col = mix(RED_KNOB_LO, RED_KNOB_HI, 0.15 + 0.6 * light) if k % 2 == 0 else mix(RED_KNOB_LO, RED_KNOB, 0.35 + 0.4 * light)
        d.polygon([(c, cy), (c + math.cos(a0) * rim_r, cy + math.sin(a0) * rim_r), (c + math.cos(a1) * rim_r, cy + math.sin(a1) * rim_r)],
                  fill=rgba(col))
    base.alpha_composite(rim)
    d = ImageDraw.Draw(base)
    d.ellipse([c - rim_r, cy - rim_r, c + rim_r, cy + rim_r], outline=rgba(RED_KNOB_LO, 255), width=int(SS * 1.2))
    # machined top face with spun rings
    top_r = big * 0.36
    # chamfer ring between skirt and top, then the flat anodised top (a soft sheen, no rings)
    ch_r = top_r + big * 0.025
    base.paste(linear(big, big, mix(RED_KNOB_HI, (255, 255, 255), 0.25), RED_KNOB_LO, 55), (0, 0), circle_mask(big, ch_r, c, cy))
    top = radial(big, mix(RED_KNOB, RED_KNOB_HI, 0.35), mix(RED_KNOB, RED_KNOB_LO, 0.30), centre=(0.38, 0.34), power=1.3)
    base.paste(top, (0, 0), circle_mask(big, top_r, c, cy))
    d = ImageDraw.Draw(base, "RGBA")
    d.ellipse([c - top_r, cy - top_r, c + top_r, cy + top_r], outline=rgba(mix(RED_KNOB_LO, RED_KNOB, 0.4), 200), width=SS)
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / (frames - 1)
        ang = math.radians(-90 - sweep / 2 + sweep * v)
        im = base.copy()
        dd = ImageDraw.Draw(im)
        p0 = (c + math.cos(ang) * top_r * 0.10, cy + math.sin(ang) * top_r * 0.10)
        p1 = (c + math.cos(ang) * rim_r * 0.97, cy + math.sin(ang) * rim_r * 0.97)
        w_ = int(big * 0.05)
        dd.line([p0, p1], fill=(18, 14, 16, 255), width=w_)
        dd.ellipse([p0[0] - w_ / 2, p0[1] - w_ / 2, p0[0] + w_ / 2, p0[1] + w_ / 2], fill=(18, 14, 16, 255))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def chrome(big, r, cx, cy, light=(245, 245, 248), dark=(120, 118, 124)):
    layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    layer.paste(linear(big, big, light, dark, 60), (0, 0), circle_mask(big, r, cx, cy))
    return layer


def hex_points(cx, cy, r, rot=0.0):
    return [(cx + r * math.cos(math.radians(60 * k + rot)), cy + r * math.sin(math.radians(60 * k + rot))) for k in range(6)]


def toggle_strip(size, positions):
    """Mini bat toggle from above: chrome hex nut, collar, the lever thrown left / centre / right."""
    big = size * SS
    c = big / 2
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon(hex_points(c + SS * 2, c + SS * 4, big * 0.36, 30), fill=(20, 20, 30, 110))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(SS * 3)))
    nut = linear(big, big, (240, 240, 244), (130, 128, 136), 50)
    m = Image.new("L", (big, big), 0)
    ImageDraw.Draw(m).polygon(hex_points(c, c, big * 0.36, 30), fill=255)
    base.paste(nut, (0, 0), m)
    d = ImageDraw.Draw(base)
    d.polygon(hex_points(c, c, big * 0.36, 30), outline=(90, 88, 96, 255), width=SS)
    base = Image.alpha_composite(base, chrome(big, big * 0.22, c, c, (214, 214, 220), (92, 90, 98)))
    d = ImageDraw.Draw(base)
    d.ellipse([c - big * 0.13, c - big * 0.13, c + big * 0.13, c + big * 0.13], fill=(40, 36, 44, 255))
    strip = Image.new("RGBA", (size, size * len(positions)), (0, 0, 0, 0))
    for fi, pos in enumerate(positions):
        im = base.copy()
        dd = ImageDraw.Draw(im)
        tip = (c + pos * big * 0.31, c)
        if pos:
            for k in range(14, 0, -1):
                t = k / 14
                w_ = big * (0.075 + 0.04 * (1 - t))
                px_ = c + (tip[0] - c) * t
                col = mix((250, 250, 252), (130, 128, 136), 0.25 + 0.5 * (1 - t))
                dd.ellipse([px_ - w_, c - w_, px_ + w_, c + w_], fill=rgba(col))
            dd.ellipse([tip[0] - big * 0.10, tip[1] - big * 0.10, tip[0] + big * 0.10, tip[1] + big * 0.10], fill=(236, 236, 240, 255),
                       outline=(110, 108, 116, 255), width=SS)
            dd.ellipse([tip[0] - big * 0.05, tip[1] - big * 0.07, tip[0] + big * 0.02, tip[1] - big * 0.01], fill=(255, 255, 255, 200))
        else:
            im = Image.alpha_composite(im, chrome(big, big * 0.12, c, c, (255, 255, 255), (130, 128, 136)))
            dd = ImageDraw.Draw(im)
            dd.ellipse([c - big * 0.12, c - big * 0.12, c + big * 0.12, c + big * 0.12], outline=(100, 98, 106, 255), width=SS)
            dd.ellipse([c - big * 0.06, c - big * 0.08, c + big * 0.01, c - big * 0.02], fill=(255, 255, 255, 220))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def stomp(size, pressed=False):
    """3PDT footswitch from above: dark nut, chrome ring, domed chrome cap."""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([big * 0.04, big * 0.08, big * 0.98, big * 1.0], fill=(10, 10, 20, 140))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(big * 0.03)))
    d = ImageDraw.Draw(im)
    d.ellipse([big * 0.03, big * 0.03, big * 0.97, big * 0.97], fill=(150, 150, 156, 255))
    im = Image.alpha_composite(im, chrome(big, big * 0.42, c, c, (246, 246, 250), (104, 102, 110)))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.42, c - big * 0.42, c + big * 0.42, c + big * 0.42], outline=(70, 68, 76, 255), width=SS)
    capr = big * (0.29 if not pressed else 0.275)
    im = Image.alpha_composite(im, chrome(big, capr, c, c + (SS * 2 if pressed else 0), (250, 250, 252), (150, 148, 156)))
    d = ImageDraw.Draw(im)
    for k, a in enumerate((0.24, 0.17)):
        d.ellipse([c - big * a, c - big * a, c + big * a, c + big * a], outline=(150, 148, 156, 160 - 40 * k), width=SS)
    d.ellipse([c - big * 0.16, c - big * 0.21, c - big * 0.02, c - big * 0.11], fill=(255, 255, 255, 170))
    return downsample(im, size, size)


def led_strip(size, colours):
    """LED: chrome bezel and a lens per frame (None = dark)."""
    big = size * SS
    c = big / 2
    strip = Image.new("RGBA", (size, size * len(colours)), (0, 0, 0, 0))
    for fi, col in enumerate(colours):
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        if col:
            glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            ImageDraw.Draw(glow).ellipse([c - big * 0.48, c - big * 0.48, c + big * 0.48, c + big * 0.48], fill=rgba(col, 160))
            im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.10)))
        im = Image.alpha_composite(im, chrome(big, big * 0.29, c, c, (246, 246, 250), (110, 108, 116)))
        d = ImageDraw.Draw(im)
        lens = col if col else (214, 214, 222)
        d.ellipse([c - big * 0.18, c - big * 0.18, c + big * 0.18, c + big * 0.18], fill=rgba(lens))
        if col:
            d.ellipse([c - big * 0.09, c - big * 0.09, c + big * 0.09, c + big * 0.09], fill=rgba(mix(col, (255, 255, 255), 0.6)))
        else:
            d.ellipse([c - big * 0.18, c - big * 0.18, c + big * 0.18, c + big * 0.18], outline=(150, 150, 160, 255), width=SS)
        d.ellipse([c - big * 0.10, c - big * 0.13, c - big * 0.01, c - big * 0.06], fill=(255, 255, 255, 170))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def legend_button(draw_fn, on, w, h, hi, size=None):
    """A printed legend that lights up when its toggle position is selected (touch it to select)."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    if on:
        d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=min(w, h) * SS // 2 - SS, fill=rgba(hi, 235))
    draw_fn(d, w * SS, h * SS, (255, 255, 255, 255) if on else rgba(INK))
    return downsample(big, w, h)


def pill_button(text, on, w, h, colour, text_off=None, fill_off=(255, 255, 255, 18)):
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=h * SS / 2 - SS,
                        fill=rgba(colour) if on else fill_off, outline=rgba(colour), width=int(SS * 2))
    tracked(d, (w * SS / 2, h * SS / 2), text, font(FONT_SEMI, int(h * SS * 0.44)),
            (255, 255, 255, 255) if on else rgba(text_off or colour), track=SS * 1.2)
    return downsample(big, w, h)


def round_button(size, label, on, colour, ring=SIDE_LINE, off_fill=(14, 18, 40), sub=None):
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    if on:
        glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse([big * 0.02, big * 0.02, big * 0.98, big * 0.98], fill=rgba(colour, 150))
        im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.06)))
    d = ImageDraw.Draw(im)
    d.ellipse([big * 0.08, big * 0.08, big * 0.92, big * 0.92], fill=rgba(colour) if on else rgba(off_fill),
              outline=rgba(ring), width=int(SS * 2.5))
    tracked(d, (c, c - (big * 0.06 if sub else 0)), label, font(FONT_SEMI, int(big * 0.18)),
            (255, 255, 255, 255) if on else rgba(ring), track=SS)
    if sub:
        tracked(d, (c, c + big * 0.14), sub, font(FONT_MED, int(big * 0.10)), (255, 255, 255, 220) if on else rgba(ring, 200), track=SS)
    return downsample(im, size, size)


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
# Printed symbols: notes (division), wave shapes, the crescent, the name in thin geometric strokes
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


def crescent(d, cx, cy, r, col, cut):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    d.ellipse([cx - r * 0.55, cy - r * 1.02, cx + r * 1.35, cy + r * 0.98], fill=cut)


LETTERS = {   # unit box 0..1 (x right, y down); thin geometric strokes after the pedal's logo lettering
    "R": [[(0, 1), (0, 0), (0.62, 0), (0.84, 0.13), (0.84, 0.37), (0.62, 0.5), (0, 0.5)], [(0.4, 0.5), (0.86, 1)]],
    "E": [[(0.8, 0), (0, 0), (0, 1), (0.8, 1)], [(0, 0.5), (0.62, 0.5)]],
    "L": [[(0, 0), (0, 1), (0.76, 1)]],
    "A": [[(0, 1), (0.46, 0), (0.92, 1)], [(0.3, 0.66), (0.98, 0.66)]],
    "P": [[(0, 1), (0, 0), (0.62, 0), (0.84, 0.13), (0.84, 0.37), (0.62, 0.5), (0, 0.5)]],
    "S": [[(0.84, 0.1), (0.7, 0), (0.14, 0), (0, 0.12), (0, 0.38), (0.14, 0.5), (0.7, 0.5), (0.84, 0.62), (0.84, 0.88),
           (0.7, 1), (0.14, 1), (0, 0.9)]],
}


def name_strokes(d, x, y, text, lw, lh, gap, stroke, fill):
    for ch in text:
        for line in LETTERS[ch]:
            d.line([(x + px * lw, y + py * lh) for px, py in line], fill=fill, width=stroke, joint="curve")
        x += lw + gap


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


def draw_face(im):
    enclosure(im, FACE_X, FACE_Y, FACE_W, FACE_H, brushed(FACE_W, FACE_H, ALU_HI, ALU_LO), (130, 132, 140))
    lyr = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lyr)
    # the red dip switch banks peeking over the top edge
    for xx in (FACE_X + 150, FACE_X + 278):
        d.rounded_rectangle([xx, FACE_Y - 5, xx + 112, FACE_Y + 3], radius=3, fill=rgba(DIP_RED))
    lab = font(FONT_SEMI, 21)
    names = (("TONE (RAMP)", "MIX", "RATE"), ("TIME", "REGEN", "DEPTH"))
    for r, ky in enumerate((K1Y, K2Y)):
        for c in range(3):
            tracked(d, (COLS[c], ky + KNOB // 2 + NAME_DY), names[r][c], lab, rgba(INK), track=1.5)
    # MODULATION bracket: a vertical rule between REGEN and RATE / DEPTH, down to the wave toggle
    mx_ = (COLS[1] + COLS[2]) // 2 - 6
    t = rotated_text("MODULATION", font(FONT_SEMI, 14), rgba(INK), track=2.2, angle=-90)
    ty = (K1Y + K2Y) // 2 + 30
    d.line([(mx_, K1Y - 34), (mx_, ty - t.height // 2 - 6)], fill=rgba(INK), width=2)
    d.line([(mx_, ty + t.height // 2 + 6), (mx_, TOG_Y), (COLS[2] - 38, TOG_Y)], fill=rgba(INK), width=2)
    lyr.alpha_composite(t, (mx_ - t.width // 2, ty - t.height // 2))
    # the toggles' side labels
    t1 = rotated_text("TAP/MIDI", font(FONT_SEMI, 14), rgba(INK), track=1.6)
    lyr.alpha_composite(t1, (FACE_X + 13 - t1.width // 2 + 8, TOG_Y - 10 - t1.height // 2))
    t2 = rotated_text("EXP/CV", font(FONT_SEMI, 14), rgba(INK), track=1.6, angle=-90)
    lyr.alpha_composite(t2, (COLS[2] + 62 - t2.width // 2, TOG_Y - t2.height // 2 + 6))
    # the logo band: navy, the red crescent, our name in thin strokes, ANALOG DELAY in red
    bx0, bx1 = FACE_X + 2, FACE_X + FACE_W - 2
    band = linear(bx1 - bx0, BAND_Y1 - BAND_Y0, NAVY_HI, NAVY, 90)
    lyr.paste(band, (bx0, BAND_Y0))
    d = ImageDraw.Draw(lyr)
    big = Image.new("RGBA", ((bx1 - bx0) * 2, (BAND_Y1 - BAND_Y0) * 2), (0, 0, 0, 0))
    bd = ImageDraw.Draw(big)
    hb = (BAND_Y1 - BAND_Y0) * 2
    crescent(bd, 110, hb / 2, 62, rgba(RED), (0, 0, 0, 0))
    bd.arc([110 - 74, hb / 2 - 74, 110 + 74, hb / 2 + 74], 110, 250, fill=rgba(SILVER_TXT, 200), width=3)
    name_strokes(bd, 206, 18, "RELAPSE", 64, 82, 26, 7, rgba(SILVER_TXT))
    tracked(bd, (206 + (7 * 90 - 26) / 2, 128), "ANALOG  DELAY", font(FONT_SEMI, 26), rgba(mix(RED, (255, 255, 255), 0.12)), track=16)
    lyr.alpha_composite(downsample(big, bx1 - bx0, BAND_Y1 - BAND_Y0), (bx0, BAND_Y0))
    d = ImageDraw.Draw(lyr)
    to = rotated_text("OUT", font(FONT_SEMI, 14), rgba(INK), track=2)
    lyr.alpha_composite(to, (FACE_X + 6, BAND_Y0 - to.height - 4))
    ti = rotated_text("IN", font(FONT_SEMI, 14), rgba(INK), track=2, angle=-90)
    lyr.alpha_composite(ti, (FACE_X + FACE_W - 6 - ti.width, BAND_Y0 - ti.height - 4))
    # red stripes behind the LEDs
    for k in range(4):
        yy = BAND_Y1 + 5 + k * 6
        d.line([(bx0, yy), (bx1, yy)], fill=rgba(RED, 230), width=2)
    for c in COLS:   # cleared round the LEDs
        d.ellipse([c - 21, LED_Y - 21, c + 21, LED_Y + 21], fill=(0, 0, 0, 0))
    lf = font(FONT_SEMI, 15)
    tracked(d, (COLS[0], LED_Y + 27), "TAP/HOLD", lf, rgba(INK), track=1.0)
    tracked(d, (COLS[2], LED_Y + 27), "BYPASS", lf, rgba(INK), track=1.0)
    # the preset toggle's icon: a bar graph between two rules
    cx, iy = COLS[1], FACE_Y + FACE_H - 16
    d.line([(cx - 54, iy), (cx - 16, iy)], fill=rgba(INK), width=2)
    d.line([(cx + 16, iy), (cx + 54, iy)], fill=rgba(INK), width=2)
    for k, hh in enumerate((6, 12, 16, 12, 6)):
        xx = cx - 10 + k * 5
        d.line([(xx, iy - hh / 2), (xx, iy + hh / 2)], fill=rgba(INK), width=2)
    for x_ in (cx - 54, cx + 54):
        d.ellipse([x_ - 3, iy - 3, x_ + 3, iy + 3], fill=rgba(INK))
    # keep the stripes off the brushed metal outside the face
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([FACE_X, FACE_Y, FACE_X + FACE_W - 1, FACE_Y + FACE_H - 1], radius=26, fill=255)
    a = lyr.getchannel("A")
    lyr.putalpha(Image.composite(a, Image.new("L", im.size, 0), m))
    im.alpha_composite(lyr)


def draw_side(im):
    enclosure(im, SIDE_X, FACE_Y, SIDE_W, FACE_H, linear(SIDE_W, FACE_H, SIDE_TOP, SIDE_BOT, 90).convert("RGBA"), SIDE_LINE)
    d = ImageDraw.Draw(im, "RGBA")
    # thin red stripes along the top, the band's motif
    for k in range(3):
        yy = FACE_Y + 12 + k * 5
        d.line([(SIDE_X + 24, yy), (SIDE_X + SIDE_W - 24, yy)], fill=rgba(RED, 200), width=2)
    lab = font(FONT_SEMI, 19)
    small = font(FONT_MED, 13)
    # column A: the fourth Q-Link column
    tracked(d, (SIDE_A, K1Y + SIDE_KNOB // 2 + NAME_DY), "RAMP", lab, rgba(SIDE_TXT), track=1.5)
    tracked(d, (SIDE_A, K2Y + SIDE_KNOB // 2 + NAME_DY), "EXP", lab, rgba(SIDE_TXT), track=1.5)
    ts = rotated_text("SYNC", font(FONT_SEMI, 15), rgba(SIDE_LINE), track=2)
    im.alpha_composite(ts, (SIDE_A - 52 - ts.width // 2, TOG_Y - ts.height // 2))
    d = ImageDraw.Draw(im, "RGBA")
    # a dotted rule between column A and the rest
    for yy in range(36, HT - 24, 9):
        d.ellipse([SIDE_A + 92 - 1, yy, SIDE_A + 92 + 1, yy + 2], fill=rgba(SIDE_LINE, 80))
    # column B / C
    tracked(d, (SIDE_B, K1Y + 76 // 2 + NAME_DY), "LEVEL", lab, rgba(SIDE_TXT), track=1.5)
    tracked(d, (SIDE_C, 40), "MODEL", font(FONT_SEMI, 16), rgba(SIDE_LINE), track=2)
    tracked(d, (SIDE_C, 120), "BLUE: 2 CHIPS, 550 ms, DARKER", small, rgba(SIDE_LINE, 210), track=1)
    tracked(d, (SIDE_C, 138), "RED: 4 CHIPS, 1.1 s, BRIGHTER", small, rgba(SIDE_LINE, 210), track=1)
    tracked(d, (SIDE_B + (SIDE_C - SIDE_B) // 2, 196), "DIP-PICKED KNOBS FOLLOW", font(FONT_SEMI, 16), rgba(SIDE_LINE), track=2)
    tracked(d, (SIDE_B + (SIDE_C - SIDE_B) // 2, 296), "RAMP: TONE (RAMP) SETS THE SWEEP TIME  -  EXP: THE EXP KNOB", small,
            rgba(SIDE_LINE, 210), track=1)
    tracked(d, (SIDE_B + (SIDE_C - SIDE_B) // 2, 340), "PRESET SLOTS", font(FONT_SEMI, 16), rgba(SIDE_LINE), track=2)
    tracked(d, (SIDE_B + (SIDE_C - SIDE_B) // 2, 430), "SAVE STORES WHAT PLAYS NOW;  THE PRESET TOGGLE RECALLS IT", small,
            rgba(SIDE_LINE, 210), track=1)
    notes = ["HOLD = the TAP footswitch held: the repeats run away into self-oscillation.",
             "TAP: touch it in time (two taps). SYNC MPC: the MPC's tempo sets the delay.",
             "TIME shows the delay of the chain: S one chip, L all chips, B both taps."]
    for i, t_ in enumerate(notes):
        d.text((SIDE_A + 112, 492 + i * 22), t_, font=font(FONT_MED, 15), fill=rgba(SIDE_TXT, 220))


def draw_pedal_tab():
    im = Image.new("RGBA", (W, HT), rgba(BG))
    im.alpha_composite(linear(W, HT, (26, 28, 40), (10, 10, 16), 90).convert("RGBA"))
    draw_face(im)
    draw_side(im)
    return im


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
    def f(d, w, h, col):
        s = h * 0.20
        x, y = w / 2, h * 0.50
        if k == 0:
            note(d, x - s * 0.3, y, s, col)
        elif k == 1:
            note(d, x - s * 0.6, y, s, col, flags=1, dot=True)
        else:
            note(d, x - s * 0.3, y, s, col, flags=1)
        y2 = h * 0.90
        s2 = h * 0.095
        if k == 0:
            beamed(d, x, y2, s2, col, 3, 1, "3")
        elif k == 1:
            beamed(d, x, y2, s2, col, 3, 1, "6")
        else:
            beamed(d, x, y2, s2, col, 2, 2)
    return f


def draw_letter(t, size):
    def f(d, w, h, col):
        tracked(d, (w / 2, h / 2), t, font(FONT_SEMI, int(h * size)), col, track=0)
    return f


def draw_wave(k):
    def f(d, w, h, col):
        draw_wave_icon(d, k, w / 2, h / 2, h * 0.50, h * 0.42, col, max(2, int(h * 0.08)))
    return f


def draw_text(t, size=0.42):
    def f(d, w, h, col):
        tracked(d, (w / 2, h / 2), t, font(FONT_SEMI, int(h * size)), col, track=SS * 1.0)
    return f


TOG_LEG_Y = TOG_Y + 34


def face_widgets():
    wg = []
    knobs = (("Tone", "Mix", "Rate"), ("Time", "Regen", "Depth"))
    for r, ky in enumerate((K1Y, K2Y)):
        for c in range(3):
            wg.append(dict(kind="knob", param=knobs[r][c], cx=COLS[c], cy=ky, size=KNOB, strip="knob_face.png", pill=PILL_DY,
                           vcol=INK, dark=False))
    # toggles and their printed legends
    wg.append(dict(kind="lever", param="Division", cx=COLS[0], cy=TOG_Y, strip="tog3.png", frames=3))
    for k in range(3):
        wg.append(dict(kind="legend", param="Division", idx=k, n=3, x=COLS[0] - 66 + k * 44, y=TOG_Y + 30, w=44, h=40,
                       img="lg_div_%d" % k, draw=draw_div(k), hi=RED))
    wg.append(dict(kind="lever", param="Chips", cx=COLS[1], cy=TOG_Y, strip="tog3.png", frames=3))
    for k, t in enumerate("SLB"):
        wg.append(dict(kind="legend", param="Chips", idx=k, n=3, x=COLS[1] - 51 + k * 34, y=TOG_LEG_Y + 2, w=34, h=30,
                       img="lg_chips_%d" % k, draw=draw_letter(t, 0.62), hi=RED))
    wg.append(dict(kind="lever", param="Wave", cx=COLS[2], cy=TOG_Y, strip="tog3.png", frames=3))
    for k in range(3):
        wg.append(dict(kind="legend", param="Wave", idx=k, n=3, x=COLS[2] - 51 + k * 34, y=TOG_LEG_Y + 2, w=34, h=30,
                       img="lg_wave_%d" % k, draw=draw_wave(k), hi=RED))
    # LEDs: TAP/HOLD lights while HOLD is on, the middle one when a preset slot plays, BYPASS while engaged
    wg.append(dict(kind="led", param="Hold", cx=COLS[0], cy=LED_Y, size=32, strip="led2.png", frames=2))
    wg.append(dict(kind="led", param="Preset", cx=COLS[1], cy=LED_Y, size=32, strip="led3.png", frames=3))
    wg.append(dict(kind="led", param="On", cx=COLS[2], cy=LED_Y, size=32, strip="led2.png", frames=2))
    # footswitches and the preset toggle
    wg.append(dict(kind="stomp", param="Tap", cx=COLS[0], cy=FS_Y, size=FS, momentary=True))
    wg.append(dict(kind="stomp", param="On", cx=COLS[2], cy=FS_Y, size=FS))
    wg.append(dict(kind="lever", param="Preset", cx=COLS[1], cy=PRESET_Y, strip="tog3_small.png", frames=3, size=46))
    for k, t in enumerate(("L", "LIVE", "R")):
        wg.append(dict(kind="legend", param="Preset", idx=k, n=3, x=COLS[1] - 23 + (k - 1) * 58 - (6 if k == 1 else 0), y=PRESET_Y - 12 - (0 if k != 1 else 30) + (0 if k != 1 else 0),
                       w=46 if k != 1 else 58, h=24, img="lg_preset_%d" % k, draw=draw_text(t, 0.62), hi=RED))
    # side panel, column A (the fourth Q-Link column)
    wg.append(dict(kind="knob", param="Ramp", cx=SIDE_A, cy=K1Y, size=SIDE_KNOB, strip="knob_side.png", pill=PILL_DY, vcol=SIDE_TXT, dark=True))
    wg.append(dict(kind="knob", param="Expression", cx=SIDE_A, cy=K2Y, size=SIDE_KNOB, strip="knob_side.png", pill=PILL_DY, vcol=SIDE_TXT, dark=True))
    wg.append(dict(kind="lever", param="Sync", cx=SIDE_A, cy=TOG_Y, strip="tog2.png", frames=2))
    for k, t in enumerate(("FREE", "MPC")):
        wg.append(dict(kind="pill", param="Sync", idx=k, n=2, x=SIDE_A - 70 + k * 72, y=TOG_LEG_Y + 4, w=68, h=28,
                       img="pill_sync_%d" % k, text=t))
    wg.append(dict(kind="button", param="Hold", cx=SIDE_A, cy=FS_Y - 8, size=86, on="btn_hold_on.png", off="btn_hold_off.png"))
    # side panel, columns B / C (touch)
    wg.append(dict(kind="knob", param="Level", cx=SIDE_B, cy=K1Y, size=76, strip="knob_level.png", pill=PILL_DY, vcol=SIDE_TXT, dark=True))
    for k, t in enumerate(("BLUE", "RED")):
        wg.append(dict(kind="pill", param="Model", idx=k, n=2, x=SIDE_C - 96 + k * 98, y=64, w=92, h=36, img="pill_model_%d" % k, text=t))
    mid = SIDE_B + (SIDE_C - SIDE_B) // 2
    for k, t in enumerate(("RAMP", "EXP")):
        wg.append(dict(kind="pill", param="Control", idx=k, n=2, x=mid - 104 + k * 108, y=218, w=100, h=40, img="pill_ctl_%d" % k, text=t))
    for k, (p, t) in enumerate((("Save Left", "SAVE L"), ("Save Right", "SAVE R"))):
        wg.append(dict(kind="pill", param=p, idx=1, n=1, x=mid - 110 + k * 116, y=364, w=104, h=44, img="pill_save_%d" % k, text=t,
                       momentary=True))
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
VAL_H = 22


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold", handle="Data"):
    return Obj([("version", 1),
                ("textStyle", obj(("version", 1),
                                  ("font", obj(("version", 1), ("name", FONT_NAME), ("style", style), ("height", float(height)))),
                                  ("colour", colour), ("justification", just), ("case", "Original"))),
                ("type", kind), ("handleName", handle)])


def focus_child(w, h, accent=(255, 255, 255)):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(accent)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def knob_acts():
    return [action("Mouse Down", "Q-Link", "Data", ""), action("Double Click", "Show Overlay", "Data", "knob overlay"),
            action("Enter Pressed", "Show Overlay", "Data", "knob overlay")]


def knob_cell_def(strip, size, vcol, pill_dy):
    w = max(size + 40, 150)
    h = size + pill_dy + VAL_H
    kx = (w - size) // 2
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(strip, 127), "%d 0 %d %d" % (kx, size, size), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(vcol), 20.0), "%d %d %d %d" % ((w - 96) // 2, size + pill_dy - 1, 96, VAL_H),
                      "No", "Show", "Always")]
    return component_definition(knob_acts(), children, "00000000"), w, h


def lever_def(strip, size, frames):
    # no MenuOverlay (blank for third-party plugins on MPC OS 3.10.1): the printed legends select the positions
    children = [focus_child(size, size),
                entry("lever", "Knob", knob_filmstrip_data(strip, frames, drag="Horizontal"), "0 0 %d %d" % (size, size),
                      "No", "Show", "Always")]
    return component_definition([action("Mouse Down", "Q-Link", "Data", "")], children, "00000000")


cell_defs_size = {}


def cell_name(wd):
    return "knob_%s_%d_%d" % (wd["strip"].split(".")[0], wd["size"], wd["pill"])


def children_for(widgets):
    ch = []
    for wd in widgets:
        p = wd["param"]
        remap = [("Data", H(p))]
        k = wd["kind"]
        if k == "knob":
            name = cell_name(wd)
            cw, chh = cell_defs_size[name]
            ch.append(entry(p, name, obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["cx"] - cw // 2, wd["cy"] - wd["size"] // 2, cw, chh), "Yes", "Hide", "Always", remap=remap))
        elif k == "lever":
            size = wd.get("size", TOG)
            name = "lever_%s" % wd["strip"].split(".")[0]
            ch.append(entry(p + " lever", name, obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["cx"] - size // 2, wd["cy"] - size // 2, size, size), "Yes", "Hide", "Always", remap=remap))
        elif k in ("legend", "pill"):
            bid, n = (wd["idx"], wd["n"]) if wd["n"] > 1 else (1, 1)
            ch.append(entry("%s %d" % (p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", bid, n),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k in ("stomp", "button"):
            s = wd["size"]
            if k == "stomp":
                on, off = ("stomp_off.png", "stomp_off.png") if wd.get("momentary") else ("stomp_on.png", "stomp_off.png")
            else:
                on, off = wd["on"], wd["off"]
            ch.append(entry(p, "Button", button_data(on, off, 1, 1),
                            "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s), "No", "Hide", "Always", remap=remap))
        elif k == "led":
            s = wd["size"]
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                        ("numFrames", wd["frames"]), ("handleName", "Data"))
            ch.append(entry(p + " led", "Image", strip, "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s), "No", "Hide", "Always",
                            remap=remap))
        elif k == "dip":
            ch.append(entry(p, "Button", button_data("dip_on.png", "dip_off.png", 1, 1),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
    return ch


def widget_box(wd):
    if wd["kind"] == "knob":
        cw, chh = cell_defs_size[cell_name(wd)]
        return wd["cx"] - cw // 2, wd["cy"] - wd["size"] // 2, cw, chh
    if wd["kind"] == "lever":
        s = wd.get("size", TOG)
        return wd["cx"] - s // 2, wd["cy"] - s // 2, s, s
    if wd["kind"] in ("stomp", "button", "led"):
        s = wd["size"]
        return wd["cx"] - s // 2, wd["cy"] - s // 2, s, s
    return wd["x"], wd["y"], wd["w"], wd["h"]


QPAD = 2


QCOLS_X = COLS + [SIDE_A]                                # the four Q-Link columns' centres


def face_column(wd):
    """Which Q-Link column a PEDAL widget sits in (0-3), or None for the touch-only side columns B / C."""
    x, _y, w, _h = widget_box(wd)
    cx = x + w / 2
    if cx > SIDE_A + 100:
        return None
    return min(range(4), key=lambda c: abs(QCOLS_X[c] - cx))


def face_qcol(c):
    """The frame of Q-Link column c: the bounding box of every control in that column, with the same gap all round."""
    boxes = [widget_box(wd) for wd in face_widgets() if face_column(wd) == c]
    x0 = min(b[0] for b in boxes) - QPAD
    y0 = min(b[1] for b in boxes) - QPAD
    x1 = max(b[0] + b[2] for b in boxes) + QPAD
    y1 = max(b[1] + b[3] for b in boxes) + QPAD
    return "%d %d %d %d" % (x0, y0, x1 - x0, y1 - y0)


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
    specs = [("PEDAL", 0, "bg_pedal.png", face_widgets(), [face_qcol(c) for c in range(4)]),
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
    vf = font(FONT_SEMI, 17)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        if k == "knob":
            s = wd["size"]
            fi = int(round(norm_of(p) * 126))
            im.alpha_composite(frame(assets[wd["strip"]], fi, 127), (wd["cx"] - s // 2, wd["cy"] - s // 2))
            py_ = wd["cy"] - s // 2 + s + wd["pill"]
            tracked(d, (wd["cx"], py_ + VAL_H / 2), DEMO_TEXT.get(p, str(DEMO.get(p, ""))), vf, rgba(wd["vcol"]), track=0.5)
        elif k == "lever":
            s = wd.get("size", TOG)
            n = wd["frames"]
            fi = int(round(norm_of(p) * (n - 1)))
            im.alpha_composite(frame(assets[wd["strip"]], fi, n), (wd["cx"] - s // 2, wd["cy"] - s // 2))
        elif k in ("legend", "pill"):
            on = (int(round(norm_of(p) * (wd["n"] - 1))) == wd["idx"]) if wd["n"] > 1 else (norm_of(p) >= 0.5 and not wd.get("momentary"))
            im.alpha_composite(assets[wd["img"] + ("_on.png" if on else "_off.png")], (wd["x"], wd["y"]))
        elif k in ("stomp", "button"):
            s = wd["size"]
            on = norm_of(p) >= 0.5 and not wd.get("momentary")
            img = assets["stomp_on.png" if on else "stomp_off.png"] if k == "stomp" else assets[wd["on"] if on else wd["off"]]
            im.alpha_composite(img, (wd["cx"] - s // 2, wd["cy"] - s // 2))
        elif k == "led":
            s = wd["size"]
            n = wd["frames"]
            im.alpha_composite(frame(assets[wd["strip"]], int(round(norm_of(p) * (n - 1))), n), (wd["cx"] - s // 2, wd["cy"] - s // 2))
        elif k == "dip":
            im.alpha_composite(assets["dip_on.png" if DEMO.get(p, 0) else "dip_off.png"], (wd["x"], wd["y"]))
    for qr in (qrect or []):
        x, y, w, h = map(int, qr.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
    return im


# ------------------------------------------------------------------------------------------------------------------
def layout_check(widgets, rects):
    """Fails the build if a control pokes out of the page or a Q-Link frame cuts a control."""
    boxes = []
    for wd in widgets:
        if wd["kind"] in ("knob",):
            cw, chh = cell_defs_size[cell_name(wd)]
            boxes.append((wd["param"], wd["cx"] - cw // 2, wd["cy"] - wd["size"] // 2, cw, chh))
        elif wd["kind"] in ("lever",):
            s = wd.get("size", TOG)
            boxes.append((wd["param"], wd["cx"] - s // 2, wd["cy"] - s // 2, s, s))
        elif wd["kind"] in ("stomp", "button", "led"):
            s = wd["size"]
            boxes.append((wd["param"], wd["cx"] - s // 2, wd["cy"] - s // 2, s, s))
        else:
            boxes.append((wd["param"], wd["x"], wd["y"], wd["w"], wd["h"]))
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
    a = ap.parse_args()
    check_params(a.params)
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    save("knob_face.png", knob_strip(KNOB))
    save("knob_side.png", knob_strip(SIDE_KNOB))
    save("knob_level.png", knob_strip(76))
    save("tog3.png", toggle_strip(TOG, [-1, 0, 1]))
    save("tog2.png", toggle_strip(TOG, [-1, 1]))
    save("tog3_small.png", toggle_strip(46, [-1, 0, 1]))
    save("stomp_off.png", stomp(FS))
    save("stomp_on.png", stomp(FS, pressed=True))
    save("led2.png", led_strip(32, [None, LED_RED]))
    save("led3.png", led_strip(32, [LED_RED, None, LED_RED]))
    for wd in face_widgets():
        if wd["kind"] == "legend":
            for on in (0, 1):
                save(wd["img"] + ("_on.png" if on else "_off.png"), legend_button(wd["draw"], on, wd["w"], wd["h"], wd["hi"]))
        elif wd["kind"] == "pill":
            colour = (96, 150, 230) if wd["param"] == "Model" and wd["idx"] == 0 else RED
            if wd.get("momentary"):
                img = pill_button(wd["text"], False, wd["w"], wd["h"], colour, text_off=SIDE_TXT)
                save(wd["img"] + "_on.png", img)
                save(wd["img"] + "_off.png", img)
            else:
                save(wd["img"] + "_on.png", pill_button(wd["text"], True, wd["w"], wd["h"], colour))
                save(wd["img"] + "_off.png", pill_button(wd["text"], False, wd["w"], wd["h"], colour, text_off=SIDE_TXT))
    save("btn_hold_on.png", round_button(86, "HOLD", True, RED, sub="RUNAWAY"))
    save("btn_hold_off.png", round_button(86, "HOLD", False, RED, sub="RUNAWAY"))
    save("dip_on.png", dip_switch(True, DIP_W, DIP_H))
    save("dip_off.png", dip_switch(False, DIP_W, DIP_H))
    for name, rgba_ in (("pill_val.png", (255, 255, 255, 120)), ("pill_val_dark.png", (255, 255, 255, 26))):
        big = Image.new("RGBA", (96 * SS, VAL_H * SS), (0, 0, 0, 0))
        ImageDraw.Draw(big).rounded_rectangle([0, 0, 96 * SS - 1, VAL_H * SS - 1], radius=VAL_H * SS // 2, fill=rgba_)
        assets[name] = downsample(big, 96, VAL_H)

    bg_pedal, bg_dips = draw_pedal_tab(), draw_dips_tab()
    # value pills printed into the background (an Image under a value label is not drawn on the MPC)
    for wd in face_widgets():
        if wd["kind"] == "knob":
            pill = assets["pill_val_dark.png" if wd["dark"] else "pill_val.png"]
            bg_pedal.alpha_composite(pill, (wd["cx"] - 48, wd["cy"] - wd["size"] // 2 + wd["size"] + wd["pill"]))
    for n, im in (("bg_pedal.png", bg_pedal), ("bg_dips.png", bg_dips)):
        im.convert("RGB").save(os.path.join(a.out, n), optimize=True)

    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    cell_defs = {}
    for wd in face_widgets():
        if wd["kind"] == "knob":
            name = cell_name(wd)
            if name not in cell_defs:
                cd, cw, chh = knob_cell_def(wd["strip"], wd["size"], wd["vcol"], wd["pill"])
                cell_defs[name] = cd
                cell_defs_size[name] = (cw, chh)
        if wd["kind"] == "lever":
            cell_defs["lever_%s" % wd["strip"].split(".")[0]] = lever_def(wd["strip"], wd.get("size", TOG), wd["frames"])
    errs = layout_check(face_widgets(), [face_qcol(c) for c in range(4)]) + layout_check(dips_widgets(), [dip_qrect(g) for g in range(4)])
    if errs:
        sys.exit("make_skin: layout problems:\n  " + "\n  ".join(errs))
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_tui(cell_defs)) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        render_preview(bg_pedal, face_widgets(), assets, [face_qcol(0)]).convert("RGB").save(os.path.join(a.preview, "Relapse - PEDAL.png"))
        render_preview(bg_pedal, face_widgets(), assets, [face_qcol(c) for c in range(4)]).convert("RGB").save(
            os.path.join(a.preview, "Relapse - PEDAL q-links.png"))
        render_preview(bg_dips, dips_widgets(), assets, [dip_qrect(0)]).convert("RGB").save(os.path.join(a.preview, "Relapse - DIPS.png"))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Relapse - BENT.png"))
        # catalog screenshot, 1280 x 640: the PEDAL tab (1280 x 628) centred, the 6 px above and below filled with
        # the page's own edge rows
        page = render_preview(bg_pedal, face_widgets(), assets).convert("RGB")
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
