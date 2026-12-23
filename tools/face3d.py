"""Relapse's PEDAL page as a stomp3d scene (0.2.0): the artwork and the hardware, in the flat page's own positions.
The silver-white pedal with its red knobs and navy night-sky band, and its navy side panel, lie side by side on the desk.
make_skin.py --scene exports it, tools/stomp3d/bake.py bakes it into tools/chassis/. MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "stomp3d"))
import stomp3d  # noqa: E402
import gc_mark  # noqa: E402
import skin  # noqa: E402

SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
K = stomp3d.K

FACE = (10, 6, 536, 616)
SIDE = (580, 6, 690, 616)
COLS = [108, 278, 448]                   # knob / toggle / footswitch columns
SIDE_A, SIDE_B, SIDE_C = 663, 850, 1086  # the fourth Q-Link column; LEVEL; MODEL
MID = 968                                # centre of the CONTROL and SAVE keys
RULE = 757                               # dotted rule beside column A
KNOB = 80
K1Y, K2Y = 62, 209
SKNOB, S1Y, S2Y = 74, 70, 214            # the side panel's knobs: a little smaller and lower, clear of its border line
SNAME_DY, SWIN_DY = 48, 76
NAME_DY, WIN_DY = 51, 79                 # printed name / value window centres below a knob's centre
WIN_W, WIN_H = 108, 27
TOG_Y = 339
LEG_Y = 386                              # legends under the toggles
BAND_Y0, BAND_Y1 = 412, 486
LED_Y = 503
FSN_Y, FS_Y, FS = 529, 575, 66
PRE_Y = 570
HOLD_Y = 557
MODEL_Y, CTL_Y, SAVE_Y = 82, 234, 372
SYNC_Y = 392

ENAMEL, ENAMEL_LO = (208, 211, 219), (176, 180, 191)
INK = (26, 26, 34)
NAVY, NAVY_HI = (17, 23, 54), (38, 50, 102)
RED, RED_LO, RED_HI = (212, 36, 46), (142, 14, 30), (240, 92, 84)
RED_TXT = (255, 104, 100)
SILVER = (234, 237, 246)
SIDE_C1, SIDE_C2 = (24, 31, 68), (13, 18, 44)
STXT, SLINE = (234, 238, 250), (178, 188, 226)

LETTERS = {   # unit box 0..1 (x right, y down); thin geometric strokes after the pedal's logo lettering
    "R": [[(0, 1), (0, 0), (0.62, 0), (0.84, 0.13), (0.84, 0.37), (0.62, 0.5), (0, 0.5)], [(0.4, 0.5), (0.86, 1)]],
    "E": [[(0.8, 0), (0, 0), (0, 1), (0.8, 1)], [(0, 0.5), (0.62, 0.5)]],
    "L": [[(0, 0), (0, 1), (0.76, 1)]],
    "A": [[(0, 1), (0.46, 0), (0.92, 1)], [(0.2, 0.66), (0.72, 0.66)]],
    "P": [[(0, 1), (0, 0), (0.62, 0), (0.84, 0.13), (0.84, 0.37), (0.62, 0.5), (0, 0.5)]],
    "S": [[(0.84, 0.1), (0.7, 0), (0.14, 0), (0, 0.12), (0, 0.38), (0.14, 0.5), (0.7, 0.5), (0.84, 0.62), (0.84, 0.88),
           (0.7, 1), (0.14, 1), (0, 0.9)]],
}
NAME_X, NAME_Y, NAME_P, NAME_W, NAME_H = 100, 420, 54.6, 36, 38       # RELAPSE: left, top, pitch, letter size


def canvas_mask(fn):
    """An "L" canvas in print pixels; fn draws white on it in flat coordinates."""
    m = Image.new("L", (stomp3d.W * K, stomp3d.HT * K), 0)
    fn(stomp3d.ScaledDraw(m))
    return m


def ramp(y0, y1, c0, c1):
    """A vertical gradient canvas from flat y0 to y1."""
    g = Image.linear_gradient("L").resize((8, int((y1 - y0) * K)))
    full = Image.new("L", (8, stomp3d.HT * K), 0)
    full.paste(255, (0, int(y1 * K), 8, full.height))
    full.paste(g, (0, int(y0 * K)))
    full = full.resize((stomp3d.W * K, stomp3d.HT * K), Image.NEAREST)
    return Image.composite(Image.new("RGBA", full.size, c1 + (255,)), Image.new("RGBA", full.size, c0 + (255,)), full)


def stamp(pr, art, mask):
    art = art.copy()
    art.putalpha(mask)
    pr.im.alpha_composite(art)


def star(d, x, y, r, fill):
    """A four-pointed sparkle."""
    w = r * .16
    d.polygon([(x, y - r), (x + w, y - w), (x + r, y), (x + w, y + w), (x, y + r), (x - w, y + w), (x - r, y), (x - w, y - w)], fill=fill)


def crescent_mask(x, y, r, cut=.95, dx=.42, dy=-.02):
    m = canvas_mask(lambda d: d.ellipse([x - r, y - r, x + r, y + r], fill=255))
    c = canvas_mask(lambda d: d.ellipse([x + r * dx - r * cut, y + r * dy - r * cut, x + r * dx + r * cut, y + r * dy + r * cut], fill=255))
    return ImageChops.subtract(m, c)


def moon(pr, x, y, r):
    """The red crescent: shaded like a lit globe, with a silver halo line behind it."""
    m = crescent_mask(x, y, r)
    glow = m.filter(ImageFilter.GaussianBlur(5 * K)).point(lambda v: int(v * .55))
    glow = ImageChops.multiply(glow, canvas_mask(lambda d: d.rectangle([FACE[0], BAND_Y0 + 1, FACE[0] + FACE[2], BAND_Y1 - 1], fill=255)))
    stamp(pr, Image.new("RGBA", m.size, (190, 40, 60, 255)), glow)
    stamp(pr, ramp(y - r, y + r, RED_HI, RED_LO), m)
    inner = ImageChops.multiply(m, crescent_mask(x + 2.4, y + 1.2, r, .95, .36))
    stamp(pr, ramp(y - r, y + r, (228, 52, 56), (170, 20, 36)), inner.filter(ImageFilter.GaussianBlur(1.2 * K)))
    with pr.layer(opacity=.35, mask=m) as d:                              # a few soft seas
        for dx, dy, q in ((-.72, -.12, .13), (-.62, .30, .10), (-.30, .74, .12), (-.52, -.52, .09), (-.80, .16, .06)):
            d.ellipse([x + r * (dx - q), y + r * (dy - q), x + r * (dx + q), y + r * (dy + q)], fill=(120, 8, 26, 255))
    with pr.layer(opacity=.85) as d:
        d.arc([x - r - 5, y - r - 5, x + r + 5, y + r + 5], 112, 248, fill=SILVER + (255,), width=1.3)
    return m


def triangle(d, x, y, w, h, fill):
    d.polygon([(x - w / 2, y + h / 2), (x, y - h / 2), (x + w / 2, y + h / 2)], fill=fill)


def build(widgets):
    """widgets = make_skin.face_widgets(): every live control in flat positions."""
    sc = stomp3d.Scene(
        slabs=[dict(id="face", rect=list(FACE), height=.95, radius=28, color=ENAMEL, color2=ENAMEL_LO, finish="flake",
                    flake_color=(255, 255, 255), finish_opts=dict(flake_amount=.22),
                    jacks=[[-1, 335], [-1, 440], [1, 335], [1, 440]], dips=[[146, 262], [294, 410]]),
               dict(id="side", rect=list(SIDE), height=.42, radius=24, color=SIDE_C1, color2=SIDE_C2, finish="satin", bevel=.07)],
        styles={"red": dict(shape="spun", height=.31, skirt=(196, 22, 34), cap_color=(216, 34, 44), metal=.55, rough=.30, cuts=1)})
    pr = sc.print
    d = pr.d
    # ---- the night-sky band, edge to edge
    x0, x1 = FACE[0] + 1, FACE[0] + FACE[2] - 1
    band = canvas_mask(lambda q: q.rectangle([x0, BAND_Y0, x1, BAND_Y1], fill=255))
    stamp(pr, ramp(BAND_Y0, BAND_Y1, NAVY, NAVY_HI), band)
    rnd = random.Random(11)
    with pr.layer(opacity=.75) as q:                                      # stars on both sides of the name
        for _ in range(260):
            x, y, r = rnd.uniform(x0 + 6, x1 - 6), rnd.uniform(BAND_Y0 + 4, BAND_Y1 - 4), rnd.choice((.35, .45, .6, .8))
            if NAME_X - 8 < x < NAME_X + 7 * NAME_P - 8:                 # none between the letters: they read as dots
                continue
            q.ellipse([x - r, y - r, x + r, y + r], fill=(214, 222, 250, 255))
    with pr.layer(opacity=.95) as q:
        for x, y, r in ((76, 434, 4.0), (84, 455, 2.4), (500, 430, 5.2), (524, 462, 3.4), (489, 466, 2.4), (529, 424, 2.2)):
            star(q, x, y, r, SILVER + (255,))
    d.line([(x0, BAND_Y0 + .6), (x1, BAND_Y0 + .6)], fill=(120, 134, 190), width=1.1, caps=False)
    d.line([(x0, BAND_Y1 - .6), (x1, BAND_Y1 - .6)], fill=(120, 134, 190), width=1.1, caps=False)
    m = moon(pr, 57, 449, 29)
    # RELAPSE: thin strokes, slightly raised
    word = Image.new("L", pr.im.size, 0)
    wd = stomp3d.ScaledDraw(word)
    for k, ch in enumerate("RELAPSE"):
        x = NAME_X + k * NAME_P + (3 if ch == "L" else 0)
        for ln in LETTERS[ch]:
            wd.line([(x + a * NAME_W, NAME_Y + b * NAME_H) for a, b in ln], fill=255, width=3.7)
        pr.note(ch, (x - 2, NAME_Y - 2, x + NAME_W * .92 + 2, NAME_Y + NAME_H + 2), None, SILVER)
    glow = word.filter(ImageFilter.GaussianBlur(3 * K)).point(lambda v: int(v * .5))
    stamp(pr, Image.new("RGBA", word.size, (96, 120, 214, 255)), ImageChops.multiply(glow, band))
    stamp(pr, ramp(NAME_Y, NAME_Y + NAME_H, (255, 255, 255), (206, 213, 234)), word)
    pr.raise_mask(ImageChops.lighter(word, m), 80, 1.4)
    sub = "ANALOG DELAY"
    for k, ch in enumerate(sub):                                          # letter by letter, so no Q-Link frame swallows it whole
        if ch != " ":
            pr.text((NAME_X + 3 * NAME_P + NAME_W * .42 + (k - 5.5) * 21, 473.5), ch, SEMI, 18, RED_TXT, track=0)
    # ---- red pinstripes, cleared round the LEDs
    clear = canvas_mask(lambda q: q.rectangle([x0, BAND_Y1, x1, BAND_Y1 + 40], fill=255))
    cd = ImageDraw.Draw(clear)
    for c in COLS:
        cd.ellipse([(c - 22) * K, (LED_Y - 22) * K, (c + 22) * K, (LED_Y + 22) * K], fill=0)
    with pr.layer(mask=clear) as q:
        for k in range(4):
            y = BAND_Y1 + 6 + k * 6
            q.line([(x0, y), (x1, y)], fill=RED + (255,), width=2.1, caps=False)
    # ---- names
    for r, names in enumerate((("TONE (RAMP)", "MIX", "RATE"), ("TIME", "REGEN", "DEPTH"))):
        for c, t in enumerate(names):
            pr.text((COLS[c], (K1Y, K2Y)[r] + NAME_DY), t, SEMI, 23, INK, track=1.6)
    # MODULATION bracket: from the top down between the columns to the wave toggle
    bx = (COLS[1] + COLS[2]) / 2
    ty = (K1Y + K2Y) / 2 + 34
    d.line([(bx, 26), (bx, ty - 63)], fill=INK, width=2.2)
    d.line([(bx, ty + 63), (bx, TOG_Y - 12)], fill=INK, width=2.2)
    d.arc([bx, TOG_Y - 24, bx + 24, TOG_Y], 90, 180, fill=INK, width=2.2)
    d.line([(bx + 12, TOG_Y - 1.1), (COLS[2] - 42, TOG_Y - 1.1)], fill=INK, width=2.2)
    pr.text((bx, ty), "MODULATION", SEMI, 19.5, INK, track=1.8, angle=-90)
    # jacks
    for x, y, t, a in ((26, 325, "TAP/MIDI", 90), (26, 392, "OUT", 90), (530, 325, "EXP/CV", -90), (530, 392, "IN", -90)):
        pr.text((x, y), t, SEMI, 20, INK, track=.5, angle=a)
    pr.text((COLS[0], FSN_Y), "TAP/HOLD", SEMI, 18.5, INK, track=.9)
    pr.text((COLS[2], FSN_Y), "BYPASS", SEMI, 18.5, INK, track=.9)
    # the preset toggle's icon: a bar graph between two rules
    c, iy = COLS[1], 604
    for s in (-1, 1):
        d.line([(c + s * 17, iy), (c + s * 54, iy)], fill=INK, width=2.1)
        d.ellipse([c + s * 54 - 3.4, iy - 3.4, c + s * 54 + 3.4, iy + 3.4], fill=INK)
    for k, hh in enumerate((6, 11, 15, 11, 6)):
        d.line([(c - 10 + k * 5, iy - hh / 2 + 1), (c - 10 + k * 5, iy + hh / 2 - 1)], fill=INK, width=2.2)
    pr.note("preset icon", (c - 57, iy - 7, c + 57, iy + 7))

    side(pr)
    # ---- hardware from the live table
    on_face = lambda w: w["cx"] < 560  # noqa: E731
    skin.scene(sc, widgets, SEMI, window=lambda w: (22, 29, 64) if on_face(w) else (9, 12, 30),
               rim=lambda w: (120, 126, 146) if on_face(w) else (88, 100, 152), key=(34, 43, 88))
    return sc


def side(pr):
    d = pr.d
    r = 17
    d.rounded_rectangle([SIDE[0] + 9, 15, SIDE[0] + SIDE[2] - 9, 613], radius=r, outline=(116, 128, 180), width=1.2)
    # the band's pinstripes along the top, broken off clear of the RAMP and LEVEL knobs
    for k in range(3):
        for xa, xb in ((SIDE_A + 50, SIDE_B - 50), (SIDE_B + 50, SIDE[0] + SIDE[2] - 26)):
            d.line([(xa, 24 + k * 6), (xb, 24 + k * 6)], fill=RED, width=2.1)
    # a quiet moon and its stars pressed into the enamel beside the keys
    mx, my, mr = 1208, 262, 54
    m = crescent_mask(mx, my, mr)
    stamp(pr, ramp(my - mr, my + mr, (48, 60, 114), (30, 39, 84)), m)
    ring = canvas_mask(lambda q: q.arc([mx - mr - 9, my - mr - 9, mx + mr + 9, my + mr + 9], 108, 252, fill=255, width=1.6))
    stamp(pr, Image.new("RGBA", m.size, (72, 86, 146, 255)), ring)
    pr.raise_mask(m, 90, 2.4)
    with pr.layer() as q:
        for x, y, s in ((1222, 256, 8.5), (1243, 280, 5.5), (1213, 290, 4), (1238, 232, 4.5), (1252, 254, 2.6)):
            star(q, x, y, s, (92, 108, 172, 255))
    for y in range(52, 604, 9):
        d.ellipse([RULE - 1.1, y, RULE + 1.1, y + 2.2], fill=(112, 124, 176))
    # column A
    pr.text((SIDE_A, S1Y + SNAME_DY), "RAMP", SEMI, 21, STXT, track=1.5)
    pr.text((SIDE_A, S2Y + SNAME_DY), "EXP", SEMI, 21, STXT, track=1.5)
    pr.text((SIDE_A - 52, TOG_Y), "SYNC", SEMI, 18.5, SLINE, track=1.6, angle=90)
    # columns B / C
    pr.text((SIDE_B, S1Y + SNAME_DY), "LEVEL", SEMI, 21, STXT, track=1.5)
    pr.text((SIDE_C, 49), "MODEL", SEMI, 19, STXT, track=2)
    pr.text((SIDE_C, 121), "BLUE: 2 CHIPS, 550 ms, DARKER", MED, 17.5, SLINE, track=.4)
    pr.text((SIDE_C, 143), "RED: 4 CHIPS, 1.1 s, BRIGHTER", MED, 17.5, SLINE, track=.4)
    pr.text((MID, CTL_Y - 38), "DIP-PICKED KNOBS FOLLOW", SEMI, 19, STXT, track=1.7)
    pr.text((MID, CTL_Y + 38), "RAMP: TONE (RAMP) SETS THE SWEEP TIME", MED, 17.5, SLINE, track=.4)
    pr.text((MID, CTL_Y + 59), "EXP: THE EXP KNOB", MED, 17.5, SLINE, track=.4)
    pr.text((MID, SAVE_Y - 39), "PRESET SLOTS", SEMI, 19, STXT, track=1.7)
    pr.text((MID, SAVE_Y + 40), "SAVE STORES WHAT PLAYS NOW;", MED, 17.5, SLINE, track=.4)
    pr.text((MID, SAVE_Y + 61), "THE PRESET TOGGLE RECALLS IT", MED, 17.5, SLINE, track=.4)
    pr.mark(gc_mark, 1190, SAVE_Y + 26, 108, STXT)
    # the notes, each with its word in front
    d.line([(772, 460), (1244, 460)], fill=(84, 96, 150), width=1.2)
    y = 481
    for head, lines in (("HOLD", ("= the TAP footswitch held: the repeats run away", "into self-oscillation.")),
                        ("TAP:", ("touch it in time (two taps). SYNC MPC: the MPC's", "tempo sets the delay.")),
                        ("TIME", ("shows the delay of the chain: S one chip,", "L all chips, B both taps."))):
        pr.text((774, y), head, SEMI, 18, RED_TXT, track=.6, anchor="lm")
        for ln in lines:
            pr.text((830, y), ln, MED, 18, STXT, track=.15, anchor="lm")
            y += 20.5
        y += 2.5
