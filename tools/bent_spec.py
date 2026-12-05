"""bent_spec.py - Relapse's BENT page: what goes on the rust board (drawn by tools/bent_board.py).

The board is the delay's analog heart: two bucket-brigade chips in series (U1, U2), the clock driver that pushes them
(U3, with its timing cap), the compander that keeps them quiet (U4), and the regen loop around it all. The bends:
  CLK DROP  a pot in series with the clock's timing resistor  -> the buckets crawl below spec: longer, darker, aliasing
  FINGER    two brass body contacts on the clock's timing cap -> the clock wanders, hums and follows the input
  LEAK      the bucket bias pulled down                      -> charge leaks out of every bucket: long echoes wither
  PUMP      the expander's rectifier cap swapped             -> compressor and expander disagree: pumping, breathing
  WHINE     the clock filter cap lifted                      -> clock bleed: a whistle that tracks the delay time
  SCREAM    a bodge wire from the line output to the regen   -> regen past the tone filter, into the op-amp rails
  BIAS      the bucket bias trimmer (LOW / TRIM / HIGH)      -> lopsided clipping and grit (TRIM = factory)
  BEND      the toggle that switches all of it in (down = the stock pedal)

Rust solder mask and a bucket in the copper (bucket brigade), REV GC-11. Both are registered here, not in
bent_board.py, so that file stays identical in every plugin.

Q-Links: two rows of four panels (Bank Direction "RowTopDown"): Clk Drop, Finger, Leak, Pump / Whine, Scream,
Bias, Bend.
"""

import bent_board as bb

# ---- Relapse's own mask and mascot (added to the shared board's tables at import)
bb.MASKS.setdefault("rust", dict(sub=(44, 16, 6), pour=(124, 50, 18), hi=(146, 62, 24), hi2=(180, 86, 36),
                                 hatch=(172, 80, 32), panel=(28, 10, 4), line=(240, 216, 200),
                                 dim=(236, 204, 186), edge=(30, 10, 2), bevel=(156, 68, 28)))

_mascot_mask = bb.mascot_mask


def _bucket_mask(kind, x, y, s=1.0):
    """A pail with a bail handle and drops spilling from it, handed down the line (Relapse's mascot)."""
    if kind != "bucket":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def ell(cx, cy, rx, ry, fill=255):
        ax, ay = T(cx, cy)
        bb._ell(d, ax, ay, rx * s, ry * s, fill)

    def poly(points, fill=255):
        d.polygon(bb.pts([T(*q) for q in points]), fill=fill)

    poly([(20, 40), (160, 40), (140, 170), (40, 170)])                     # the tapered pail
    ell(90, 40, 70, 14)                                                    # its rim
    ell(90, 40, 60, 9, 0)                                                  # the opening
    ell(90, 170, 50, 9)                                                    # the base
    for yy in (78, 128):                                                   # two pressed hoops
        poly([(20 + (yy - 40) * 0.154 - 2, yy - 3), (160 - (yy - 40) * 0.154 + 2, yy - 3),
              (160 - (yy - 40) * 0.154 + 2, yy + 3), (20 + (yy - 40) * 0.154 - 2, yy + 3)], 0)
    extras.append((bb.bezier(T(22, 44), T(30, -50), T(150, -50), T(158, 44), 40), 3.0))   # the bail handle
    for k, (dx, dy, r) in enumerate(((176, 30, 6), (196, 52, 5), (210, 80, 4), (220, 110, 3.2), (226, 138, 2.5))):
        dots.append((T(dx, dy)[0], T(dx, dy)[1], r * s))                   # drops, handed down the line
    return m, extras, dots


bb.mascot_mask = _bucket_mask

U1 = (420, 262)    # first bucket chip
U2 = (680, 262)    # second bucket chip
U3 = (300, 392)    # clock driver
U4 = (880, 400)    # compander
CT = (186, 300)    # the clock's timing cap


def parts(d, lyr):
    _ = lyr
    # the two bucket chips in series
    for k, (x, y) in enumerate((U1, U2)):
        bb.dip(d, x, y, 8, 150, 50, ["BBD %d" % (k + 1), "4096 STAGE"], print_size=12)
        bb.silk_text(d, (x - 86, y + 36), "U%d" % (k + 1), 13)
    bb.trimpot(d, 552, 196, 26, 40)
    bb.silk_text(d, (552, 224), "BIAS", 11, anchor="mm")
    # clock driver, its timing cap and the clock filter cap
    bb.dip(d, U3[0], U3[1], 14, 130, 46, ["CLOCK", "DRIVER"], print_size=12)
    bb.silk_text(d, (U3[0] - 76, U3[1] + 34), "U3", 13)
    bb.film_box(d, CT[0], CT[1], 46, 20, "1n")
    bb.silk_text(d, (CT[0], CT[1] - 22), "CT", 11, anchor="mm")
    bb.pot(d, 120, 214, 24, "CLK DROP")
    bb.body_contact(d, 156, 360)
    bb.body_contact(d, 210, 372)
    bb.ceramic(d, 470, 380, 10, "47p")
    bb.silk_text(d, (470, 404), "CLK FILT", 10, anchor="mm")
    # the compander and its rectifier caps
    bb.dip(d, U4[0], U4[1], 16, 150, 46, ["NE570", "COMPANDER"], print_size=12)
    bb.silk_text(d, (U4[0] - 86, U4[1] + 34), "U4", 13)
    bb.electrolytic(d, 1000, 372, 12, "1u")
    bb.electrolytic(d, 1000, 428, 12, "1u")
    # regen loop: tone filter parts
    bb.resistor(d, 820, 920, 196)
    bb.silk_text(d, (834, 172), "REGEN", 12)
    bb.film_box(d, 980, 196, 40, 18, "10n")


def on_tape(d, lyr):
    _ = lyr
    # BIAS: three solder pads taped up next to the switch (LOW / TRIM / HIGH)
    for x in (800, 872, 944):
        bb.leads(d, (x - 14, 450), (x + 14, 450), 2.4)
        bb.solder_joint(d, x - 14, 450, 4)
        bb.solder_joint(d, x + 14, 450, 4)


PRODUCT = "Relapse"
TABS = ["PEDAL", "DIPS", "BENT"]
ACTIVE = 2
DEMO = {"Clk Drop": (0.35, "x1.8"), "Finger": (0.5, "50 %"), "Leak": (0.3, "30 %"), "Pump": (0.0, "Off"),
        "Whine": (0.2, "20 %"), "Scream": (0.4, "40 %"), "Bias": (1, ""), "Bend": (1, "")}

SPEC = dict(
    mask="rust",
    title="RELAPSE",
    rev="REV GC-11",
    mascot=("bucket", 1060, 214, 0.6),
    seed=11,
    top=[
        dict(kind="knob", param="Clk Drop", name="Clk Drop", to=(120, 190), pad_dx=100),
        dict(kind="knob", param="Finger", name="Finger", to=(CT[0], CT[1] - 10)),
        dict(kind="knob", param="Leak", name="Leak", to=(U1[0] + 40, U1[1] - 26)),
        dict(kind="knob", param="Pump", name="Pump", to=(1000, 360), pad_dx=-40),
    ],
    bottom=[
        dict(kind="knob", param="Whine", name="Whine", to=(470, 370), pad_dx=60),
        dict(kind="knob", param="Scream", name="Scream", to=(U2[0], U2[1] + 26), pad_dx=60),
        dict(kind="seg", param="Bias", name="Bias", options=["LOW", "TRIM", "HIGH"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(U1[0] + 76, U1[1]), (U2[0] - 76, U2[1])],                        # U1 -> U2 (the chain)
        [(U3[0], U3[1] - 23), (U3[0], 320), (340, 300), (U1[0] - 40, 300), (U1[0] - 40, U1[1] + 26)],   # clock -> U1
        [(340, 300), (U2[0] - 40, 300), (U2[0] - 40, U2[1] + 26)],          # clock -> U2
        [(CT[0] + 24, CT[1]), (240, CT[1]), (260, 320), (260, U3[1]), (U3[0] - 66, U3[1])],              # CT -> U3
        [(U2[0] + 76, U2[1]), (800, U2[1]), (820, 282), (820, U4[1] - 23)],  # U2 -> compander (expand)
        [(U4[0] + 76, U4[1]), (1000, U4[1])],
        [(U4[0], U4[1] - 23), (U4[0], 222), (900, 196)],                    # compander -> regen
        [(820, 196), (300, 196), (280, 216), (280, U1[1]), (U1[0] - 76, U1[1])],   # regen -> U1 input
    ],
    parts=parts,
    tape=[(872, 450, 210, 40, 0.6, 33)],
    on_tape=on_tape,
    wires=[
        ((132, 214), (150, 250), (160, 290), (CT[0] - 22, CT[1]), (240, 200, 40)),          # CLK DROP across CT
        ((156, 360), (150, 330), (170, 316), (CT[0] - 8, CT[1] + 10), (236, 236, 236)),     # finger -> CT
        ((210, 372), (230, 340), (220, 320), (CT[0] + 10, CT[1] + 10), (236, 236, 236)),
        ((U2[0] + 60, U2[1] + 26), (760, 360), (700, 200), (840, 196), (60, 160, 236)),     # SCREAM: line out -> regen
    ],
    leads=[((1000, 428), (U4[0] + 50, U4[1] + 23), 70, 110, (220, 40, 40), 50)],          # PUMP: swapped cap
    glue=[(470, 380, 16, 12)],
    kapton=[(U1[0], U1[1] + 52, 34, 14, -8, 27)],
    sticker=(1186, 400),
    notes=[
        (24, 262, "slower!", 20, -3),
        (60, 420, "touch the clock", 19, 4),
        (236, 166, "leaky buckets", 19, -2),
        (1030, 352, "pump it", 19, 3),
        (500, 330, "let it whine", 19, -3),
        (720, 340, "scream loop", 19, 3),
        (1120, 448, "flip it", 20, -5),
    ],
    arrows=[[(62, 258), (86, 244), (104, 230)]],
    skulls=[(1238, 330, 10)],
    stars=[(110, 470), (1250, 240)],
    tag=(1000, 436),
    legend=(380, 436),
)
