#!/usr/bin/env python3
"""Generate the Rev 0.1 board (placement only, no routing) from the schematic netlist.

Run with KiCad's own Python (it has the pcbnew module):
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 scripts/pcb.py .

Board: 50 x 98 mm, 4 layers (F.Cu sig/GND, In1 GND, In2 GND, B.Cu sig/GND), JLC 4-layer rules.
Antenna at the top edge with a full-width keep-out band; mini-XLR, USB-C and power switch on the bottom edge;
battery JST on the right edge and an 18650 holder (BT1) on the back, running from just below the module
to the bottom edge; buttons in a row across the front; mic preamp bottom-left next to the jack, headphone
amp and its +-5 V converter left of the codec, charger bottom-right.
Decoupling caps, converter inductors, feedback/gain resistors and jack protection are pinned to the IC pin
they serve (ANCHORS) before the remaining passives are packed into their block's region.

Board coordinates below are local mm from the top-left corner of the outline (y down); ORG shifts them
onto the KiCad sheet.
"""
import os, sys, math, subprocess, xml.etree.ElementTree as ET
import pcbnew

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
PROJ = "wireless_headset_adapter"
KICAD = "/Applications/KiCad/KiCad.app/Contents"
CLI = f"{KICAD}/MacOS/kicad-cli"
FPDIR = f"{KICAD}/SharedSupport/footprints"
W, H = 50.0, 98.0      # 98 mm: an 18650 holder on the back, clear of the antenna and of the bottom-edge parts' holes
ORG = (100.0, 100.0)
ANT_BAND = 4.3          # keep-out band from the top edge: module top at 0.5 + 3.8 mm antenna area

def P(x, y): return pcbnew.VECTOR2I(pcbnew.FromMM(ORG[0] + x), pcbnew.FromMM(ORG[1] + y))
def mm(v): return pcbnew.FromMM(v)

# ---------------------------------------------------------------- netlist from the schematic
net_xml = os.path.join(ROOT, "fab", f"{PROJ}_netlist.xml")
subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", net_xml,
                os.path.join(ROOT, f"{PROJ}.kicad_sch")], check=True, capture_output=True)
root = ET.parse(net_xml).getroot()
COMPS = {c.get("ref"): c.findtext("footprint") for c in root.iter("comp")}
VALUES = {c.get("ref"): c.findtext("value") for c in root.iter("comp")}
PINNET = {}
for n in root.iter("net"):
    for nd in n.iter("node"):
        PINNET[(nd.get("ref"), nd.get("pin"))] = n.get("name").lstrip("/")
os.remove(net_xml)

# ---------------------------------------------------------------- board + stackup + rules
board = pcbnew.BOARD()
board.SetCopperLayerCount(4)
ds = board.GetDesignSettings()
ds.m_TrackMinWidth = mm(0.127)
ds.m_ViasMinSize = mm(0.45)
ds.m_MinThroughDrill = mm(0.2)
ds.m_CopperEdgeClearance = mm(0.3)
nc = ds.m_NetSettings.GetDefaultNetclass()
nc.SetTrackWidth(mm(0.2)); nc.SetClearance(mm(0.15)); nc.SetViaDiameter(mm(0.6)); nc.SetViaDrill(mm(0.3))

nets = {}
def net(name):
    if name not in nets:
        nets[name] = pcbnew.NETINFO_ITEM(board, name); board.Add(nets[name])
    return nets[name]
for nm in sorted(set(PINNET.values())): net(nm)

# outline
for (x1, y1, x2, y2) in ((0, 0, W, 0), (W, 0, W, H), (W, H, 0, H), (0, H, 0, 0)):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
    s.SetStart(P(x1, y1)); s.SetEnd(P(x2, y2)); s.SetWidth(mm(0.1)); board.Add(s)

# ---------------------------------------------------------------- footprints
def load(fpid):
    lib, name = fpid.split(":")
    path = os.path.join(ROOT, "lib", "adapter.pretty") if lib == "adapter" else f"{FPDIR}/{lib}.pretty"
    return pcbnew.FootprintLoad(path, name)

FP, RECTS = {}, []          # RECTS: placed courtyards (x1, y1, x2, y2, side) in local mm
def crt(f):
    c = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
    bb = c.BBox() if c.OutlineCount() else f.GetBoundingBox(False)
    t = lambda v: pcbnew.ToMM(v)
    return (t(bb.GetLeft()) - ORG[0], t(bb.GetTop()) - ORG[1], t(bb.GetRight()) - ORG[0], t(bb.GetBottom()) - ORG[1])

def place(ref, x, y, rot=0, back=False):
    f = FP[ref]
    f.SetPosition(P(x, y)); f.SetOrientationDegrees(rot)
    if back: f.Flip(P(x, y), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
    th = any(pd.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH) for pd in f.Pads())
    RECTS.append((*crt(f), "FB" if th else ("B" if back else "F"))); return f

for ref, fpid in sorted(COMPS.items()):
    f = load(fpid); f.SetReference(ref); f.SetValue(VALUES.get(ref) or ref)   # the schematic value, e.g. OPA1622IDRCR
    for pad in f.Pads():
        n = PINNET.get((ref, pad.GetNumber()))
        if n: pad.SetNet(net(n))
    board.Add(f); FP[ref] = f

# fixed parts: (x, y, rotation)
FIXED = {
    "U1": (25.0, 6.7, 0),           # module: antenna end at the top edge, 0.5 mm in
    "J5": (12.0, 9.0, 0),            # 10-pin SWD, left of the module
    "J4": (41.5, 9.0, 0),           # Tag-Connect footprint, right of the module
    "J6": (3.0, 17.5, 0),           # PDM mic header, left edge under the SWD header, clear of BT1 on the back
    # nRF DC/DC parts in a column right at the module's DCC/DECR/DCCD/DECD pins
    "C3": (31.6, 6.6, 0), "L1": (31.6, 8.4, 0), "L2": (31.6, 10.1, 0), "C4": (31.6, 11.8, 0),
    "C2": (31.6, 13.5, 0), "C1": (34.6, 12.6, 90),
    # 32 kHz crystal right under XL1/XL2 (no external load caps: the nRF5340's internal ones match its 9 pF)
    "Y1": (25.75, 14.5, 180),    # 180: pad 1 (XL1) under module pin 23, pad 2 (XL2) under pin 24, so the traces don't cross
    "SW2": (6.0, 32.0, 0), "SW3": (15.5, 32.0, 0), "SW4": (25.0, 32.0, 0), "SW5": (34.5, 32.0, 0), "SW6": (44.0, 32.0, 0),
    "U10": (12.0, 42.0, 0),         # OPA1622 headphone amp
    "U11": (10.0, 51.0, 0),         # TPS65135 +-5 V, beside the amp it feeds
    "U2": (25.0, 45.0, -90),        # codec, turned so I2S faces the module, supplies face the open right side
    "J3": (44.6, 41.0, 90),         # battery JST (alternative to BT1), cable out the right edge
    "TP4": (41.0, 47.6, 0), "TP5": (43.8, 47.6, 0), "TP14": (46.6, 47.6, 0),
    "U7": (36.5, 46.0, 0), "U9": (36.5, 50.5, 0),
    "U5": (44.2, 55.6, 90),         # CH340C, turned flat so its passives fit above it
    "U3": (10.5, 73.0, 0),          # mic preamp, just above the jack's RF filter
    # mini-XLR: collar (footprint x = +2.921) on the bottom edge, so the whole 7.1 mm threaded nose sticks out
    # through the case wall for the panel nut. (The intercom had the nose tip flush with the edge: no room for a nut.)
    # BT1's body covers x 14.6-37.1 on the back: the jack's pins and pegs sit left of it, the USB-C shell legs right of it,
    # and the switch's two pegs below its bottom end.
    "J1": (7.5, H - 2.921, -90),
    "SW1": (32.5, H - 3.2, 0),      # power slide switch, actuator on the bottom edge
    "J2": (43.0, H - 3.9, 0),       # USB-C, opening on the bottom edge
    "U6": (40.0, 78.0, 0),          # charger
    "U4": (35.5, 83.0, 0),          # USB ESD
}
for ref, (x, y, r) in FIXED.items(): place(ref, x, y, r)

# 18650 holder on the back: + pin 3.2 mm below the module, cell along the board. Its body only blocks the back;
# the two pins and two mounting holes go through, so they block both sides.
BT_X, BT_TOP = 25.85, 17.7
bt = FP["BT1"]
# KiCad's footprint drills the pins 1.57 mm, exactly the diagonal of MPD's 0.38 x 1.52 mm flat pin (MPD's layout
# shows a 1.38 x 2.40 mm slot). 2.0 mm round gives clearance and still leaves a 0.5 mm ring on the 3 mm pad.
for pd in bt.Pads():
    if pd.GetNumber() in ("1", "2"):
        pd.SetDrillSize(pcbnew.VECTOR2I(pcbnew.FromMM(2.0), pcbnew.FromMM(2.0)))
bt.SetPosition(P(0, 0)); bt.SetOrientationDegrees(90)
bt.Flip(P(0, 0), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
py = min(pad_y for pad_y in (pcbnew.ToMM(pd.GetPosition().y) - ORG[1] for pd in bt.Pads()))
bt.SetPosition(P(BT_X, BT_TOP - py))
RECTS.append((*crt(bt), "B"))
for pd in bt.Pads():
    v, sz = pd.GetPosition(), max(pcbnew.ToMM(pd.GetSize().x), pcbnew.ToMM(pd.GetSize().y)) / 2 + 0.4
    x, y = pcbnew.ToMM(v.x) - ORG[0], pcbnew.ToMM(v.y) - ORG[1]
    RECTS.append((x - sz, y - sz, x + sz, y + sz, "FB"))
FIXED["BT1"] = (BT_X, BT_TOP, 90)


# mounting holes, M3, 3.5 mm in from each corner
# bottom pair 17 mm up: the jack body and USB-C fill the bottom corners
for i, (x, y) in enumerate(((3.5, 3.5), (W - 3.5, 3.5), (3.5, H - 17.0), (W - 3.5, H - 17.0))):
    m = load("MountingHole:MountingHole_3.2mm_M3"); m.SetReference(f"H{i + 1}"); m.SetValue("M3")
    m.SetPosition(P(x, y)); board.Add(m); RECTS.append((*crt(m), "FB"))

# ---------------------------------------------------------------- passives: assign to the IC block they serve
POWER = {"GND", "+3V3D", "+3V3A", "+3V3U", "VSYS", "VBAT", "VBUS", "+5VA", "-5VA"}
BLOCK_OF_IC = {"U1": "MCU", "J5": "MCU", "U2": "CODEC", "U3": "PRE", "J1": "PRE", "U5": "UART", "U7": "LDO",
               "U9": "LDO", "U6": "CHG", "U4": "CHG", "J2": "CHG", "SW1": "CHG", "J3": "CHG", "BT1": "CHG",
               "U10": "AMP", "U11": "AMP"}
REGION = {                      # free area each block's passives are packed into (x1, y1, x2, y2)
    "MCU":   (2.5, 14.3, 47.5, 28.5),
    "AMP":   (1.5, 36.5, 19.5, 58.0),
    "PRE":   (1.5, 58.0, 20.0, 84.0),
    "CODEC": (18.5, 36.0, 34.0, 62.0),
    "LDO":   (34.0, 43.0, 40.5, 58.0),
    "UART":  (39.5, 49.0, 49.0, 51.8),
    "CHG":   (19.5, 62.0, 49.0, 88.5),
}
SIDE_BLOCK = {}                 # parts with no signal link to an IC
def _refs(spec):
    out = []
    for part in spec.split():
        if "-" in part:
            a, b = part.split("-"); pre = a.rstrip("0123456789")
            out += [f"{pre}{i}" for i in range(int(a[len(pre):]), int(b[len(pre):]) + 1)]
        else: out.append(part)
    return out
# Explicit homes for decoupling / power-only parts (from the schematic notes); the rest follow their nets.
HINT = {r: blk for blk, spec in {
    "MCU":   "C1-C7 L1-L2 Y1 R1-R4 R11-R14 R41 D1-D2",
    "CODEC": "C8-C16 C30-C33 R10 R15",
    "AMP":   "C17-C18 R16-R19 R35-R40 L3 C45-C50",
    "PRE":   "FB1-FB2 D4-D7 C19-C29 R20-R27 JP1",
    "LDO":   "C37-C38 C41-C42 R34 FB3",
    "UART":  "C43-C44 R5-R8",
    "CHG":   "C34-C36 R28-R33 JP2 D3",
}.items() for r in _refs(spec)}

def block_for(ref):
    if ref in HINT: return HINT[ref]
    sig = {PINNET[k] for k in PINNET if k[0] == ref} - POWER
    score = {}
    for (r, p), n in PINNET.items():
        if r != ref and n in sig and r in BLOCK_OF_IC:
            b = BLOCK_OF_IC[r]; score[b] = score.get(b, 0) + 1
    if score: return max(score, key=score.get)
    pw = {PINNET[k] for k in PINNET if k[0] == ref} & POWER - {"GND"}
    if pw & {"+3V3A"}: return "CODEC"
    if pw & {"VBUS", "VSYS", "VBAT"}: return "CHG"
    if pw & {"+3V3U"}: return "UART"
    return "MCU"

def overlaps(r, side):
    return any(any(c in q[4] for c in side) and not (r[2] <= q[0] or r[0] >= q[2] or r[3] <= q[1] or r[1] >= q[3]) for q in RECTS)

PLACED = set(FIXED)
def pad_xy(pd):
    v = pd.GetPosition(); return (pcbnew.ToMM(v.x) - ORG[0], pcbnew.ToMM(v.y) - ORG[1])
def target(ref, region):
    """Mean position of the already-placed pads this part connects to (power nets: only pads in its own block)."""
    blk = block_for(ref); pts = []
    for n in {PINNET[k] for k in PINNET if k[0] == ref} - {"GND"}:
        for r in PLACED:
            if r == ref or (n in POWER and BLOCK_OF_IC.get(r, block_for(r) if r in COMPS else None) != blk): continue
            pts += [pad_xy(pd) for pd in FP[r].Pads() if pd.GetNetname() == n]
    if not pts: return ((region[0] + region[2]) / 2, (region[1] + region[3]) / 2)
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))

def pack(ref, region, side="F", step=0.5):
    f = FP[ref]
    tx, ty = target(ref, region)
    th = any(pd.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for pd in f.Pads())
    best = None
    for rot in (0, 90):
        f.SetPosition(P(0, 0)); f.SetOrientationDegrees(rot)
        if side == "B" and not f.IsFlipped(): f.Flip(P(0, 0), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
        x1, y1, x2, y2 = crt(f); w, h = x2 - x1, y2 - y1
        sd = "FB" if th else side
        y = region[1]
        while y + h <= region[3] + 1e-6:
            x = region[0]
            while x + w <= region[2] + 1e-6:
                d = (x + w / 2 - tx) ** 2 + (y + h / 2 - ty) ** 2
                if (best is None or d < best[0]) and not overlaps((x, y, x + w, y + h), sd):
                    best = (d, rot, x - x1, y - y1, (x, y, x + w, y + h), sd)
                x += step
            y += step
    if best is None: return False
    _, rot, px, py, r, sd = best
    f.SetPosition(P(0, 0)); f.SetOrientationDegrees(rot); f.SetPosition(P(px, py))
    RECTS.append((*r, sd)); PLACED.add(ref); return True

# ---------------------------------------------------------------- parts that belong right at one IC pin
# Decoupling caps, feedback / gain resistors, converter inductor, jack ESD and RF filter: each goes where its
# pad(s) on the pin's net land closest to the listed pin(s), clear of everything placed so far. One pin gives a
# radial part; two or more pins of one side give a part lying across them. Smallest caps first.
ANCHORS = [
    # codec U2: 100 nF before the bulk caps, then the input coupling caps and the two pin-side resistors
    ("C8", "U2", ["6"]), ("C9", "U2", ["26"]), ("C14", "U2", ["29"]), ("C12", "U2", ["24"]), ("C15", "U2", ["18"]),
    ("C16", "U2", ["14", "15"]), ("C10", "U2", ["26"]), ("C13", "U2", ["29"]), ("C11", "U2", ["24"]),
    ("C30", "U2", ["13"]), ("C31", "U2", ["16"]), ("C32", "U2", ["20"]), ("C33", "U2", ["21"]),
    ("R15", "U2", ["5"]), ("R10", "U2", ["31"]),
    # TPS65135 U11: switch loop, VAUX, outputs, feedback divider at FB / FBG (datasheet: as close as possible)
    # input cap and OUTN cap carry the switched current, so they get the left-side spots before VAUX
    ("L3", "U11", ["16", "15", "14", "13"]), ("C45", "U11", ["1"]), ("C48", "U11", ["2", "3"]),
    ("C46", "U11", ["4"]), ("C47", "U11", ["9", "10"]),
    ("R38", "U11", ["7", "6"]), ("R37", "U11", ["7"]), ("R39", "U11", ["6"]),
    # OPA1622 U10: supply decoupling, then the gain resistors on the inverting inputs
    ("C49", "U10", ["2"]), ("C50", "U10", ["4"]), ("R35", "U10", ["10", "9"]), ("R36", "U10", ["6", "7"]),
    ("R18", "U10", ["10"]), ("R19", "U10", ["6"]), ("R40", "U10", ["8"]),
    # mic preamp U3
    ("C28", "U3", ["8"]), ("R22", "U3", ["1", "2"]), ("R23", "U3", ["7", "6"]), ("C24", "U3", ["1", "2"]),
    ("C25", "U3", ["7", "6"]), ("R24", "U3", ["2"]), ("R25", "U3", ["2"]), ("C26", "U3", ["6"]),
    ("R20", "U3", ["3"]), ("R21", "U3", ["5"]), ("C22", "U3", ["3"]), ("C23", "U3", ["5"]), ("C29", "U3", ["8"]),
    ("JP1", None, ["R25.2", "R24.2"]),   # gain jumper between the 40 dB resistor and the gain node
    # jack J1: ESD diodes and RF ferrites as close to the pins as the jack body allows
    ("D6", "J1", ["1"]), ("D7", "J1", ["2"]), ("FB1", "J1", ["1"]), ("FB2", "J1", ["2"]), ("D4", "J1", ["4"]), ("D5", "J1", ["5"]),
    # charger, LDOs, USB-UART
    ("C34", "U6", ["13"]), ("C36", "U6", ["2", "3"]), ("C35", "U6", ["10", "11"]), ("R28", "U6", ["16"]), ("R29", "U6", ["12"]),
    ("C37", "U7", ["1"]), ("C38", "U7", ["5"]), ("C41", "U9", ["1"]), ("C42", "U9", ["5"]),
    ("C43", "U5", ["16"]), ("C44", "U5", ["4"]),
    ("R41", "U1", ["28"]),   # PDM clock series R at P0.05
]
def anchor(ref, ic, pins, reach=10.0, step=0.25):
    f = FP[ref]
    if ic is None:      # pins given as "REF.PIN" on different parts
        targets = [(pd.GetNetname(), pad_xy(pd)) for rp in pins for pd in FP[rp.split(".")[0]].Pads()
                   if pd.GetNumber() == rp.split(".")[1]]
    else:
        targets = [(pd.GetNetname(), pad_xy(pd)) for pd in FP[ic].Pads() if pd.GetNumber() in pins]
    nets = {n for n, _ in targets}
    th = any(pd.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for pd in f.Pads())
    side = "FB" if th else "F"
    mx = sum(q[0] for _, q in targets) / len(targets); my = sum(q[1] for _, q in targets) / len(targets)
    cands = []
    for rot in (0, 90, 180, 270):
        f.SetPosition(P(0, 0)); f.SetOrientationDegrees(rot)
        r = crt(f)
        offs = [(pd.GetNetname(), pad_xy(pd)) for pd in f.Pads() if pd.GetNetname() in nets]
        if not offs: continue
        n = int(reach / step)
        for i in range(-n, n + 1):
            for j in range(-n, n + 1):
                ox, oy = mx + i * step, my + j * step
                score = sum(min(math.dist((ox + o[0], oy + o[1]), q) for nn, o in offs if nn == tn) for tn, q in targets)
                cands.append((score, rot, ox, oy, r))
    cands.sort(key=lambda c: c[0])
    for score, rot, ox, oy, r in cands:
        rect = (r[0] + ox, r[1] + oy, r[2] + ox, r[3] + oy)
        if rect[0] < 0.5 or rect[2] > W - 0.5 or rect[1] < ANT_BAND + 0.5 or rect[3] > H - 0.5: continue
        if overlaps(rect, side): continue
        f.SetPosition(P(0, 0)); f.SetOrientationDegrees(rot); f.SetPosition(P(ox, oy))
        RECTS.append((*rect, side)); PLACED.add(ref)
        return score
    return None
# Fan-out lane in front of a row of fine-pitch signal pins: anchored caps and resistors go beside it, not in
# front, so every pin in the row can leave the package (R15 and C8 parked right over the codec's I2S pins
# left WCLK and DIN one trace-width of room).
def fanout_lane(ic, pins, depth=3.0, margin=0.35):
    f = FP[ic]
    v = f.GetPosition(); cx, cy = pcbnew.ToMM(v.x) - ORG[0], pcbnew.ToMM(v.y) - ORG[1]
    pts = [pad_xy(p) for p in f.Pads() if p.GetNumber() in pins]
    x1 = min(p[0] for p in pts) - margin; x2 = max(p[0] for p in pts) + margin
    y1 = min(p[1] for p in pts) - margin; y2 = max(p[1] for p in pts) + margin
    mx = sum(p[0] for p in pts) / len(pts) - cx; my = sum(p[1] for p in pts) / len(pts) - cy
    if abs(mx) > abs(my):
        x1, x2 = (x1, x2 + depth) if mx > 0 else (x1 - depth, x2)
    else:
        y1, y2 = (y1, y2 + depth) if my > 0 else (y1 - depth, y2)
    RECTS.append((x1, y1, x2, y2, "F"))
fanout_lane("U2", ["1", "2", "3", "4", "5"])
fanout_lane("U2", ["30", "31"], depth=1.6)     # LDO_SELECT strap and RESET: DVDD caps on pin 29 boxed them in
fanout_lane("U10", ["8"], depth=1.6)           # amp EN, between the two gain resistors lying across pins 9-10 and 6-7

for ref, ic, pins in ANCHORS:
    if ref not in FP: continue
    sc = anchor(ref, ic, pins)
    if sc is None: print("anchor failed:", ref)
    elif sc > 3.0: print(f"anchor far: {ref} {sc:.1f} mm from {ic or ''}.{'/'.join(pins)}")

# keep a clear ring round the codec's 0.5 mm-pitch QFN so the router can fan its other pins out
x1, y1, x2, y2 = crt(FP["U2"])
RECTS.append((x1 - 0.8, y1 - 0.8, x2 + 0.8, y2 + 0.8, "F"))

loose = [r for r in COMPS if r not in PLACED and not r.startswith("TP")]
# parts that sit between two ICs go after the ones that hang off a single IC
PACK_ORDER = ["MCU", "AMP", "LDO", "UART", "CHG", "CODEC", "PRE"]   # tightest areas first
order = sorted(loose, key=lambda r: (PACK_ORDER.index(block_for(r)), r[0], int("".join(c for c in r if c.isdigit()))))
def pack_any(r):
    b = block_for(r)
    if pack(r, REGION[b]): return True
    cx, cy = (REGION[b][0] + REGION[b][2]) / 2, (REGION[b][1] + REGION[b][3]) / 2
    near = sorted(REGION.values(), key=lambda q: abs((q[0] + q[2]) / 2 - cx) + abs((q[1] + q[3]) / 2 - cy))
    if any(pack(r, q) for q in near): print("overflow:", r, b); return True
    return pack(r, REGION[b], side="B") and (print("on back:", r, b) or True)
failed = [r for r in order if not pack_any(r)]
# test points on the back, spread over the middle of the board
for r in sorted((r for r in COMPS if r.startswith("TP") and r not in FIXED), key=lambda r: int(r[2:])):
    if not pack(r, (2.0, 30.0, 48.0, 76.0), side="B"): failed.append(r)
if failed:
    print("could not place:", failed)

# ---------------------------------------------------------------- antenna keep-out band, GND planes, stitching
def zone_rect(x1, y1, x2, y2, layers, netname=None, keepout=False):
    z = pcbnew.ZONE(board)
    ls = pcbnew.LSET()
    for l in layers: ls.AddLayer(l)
    z.SetLayerSet(ls)
    o = z.Outline(); o.NewOutline()
    for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)): o.Append(P(x, y))
    if keepout:
        z.SetIsRuleArea(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowFootprints(False)
        z.SetZoneName("Antenna keep-out (full width)")
    else:
        z.SetNet(net(netname)); z.SetMinThickness(mm(0.2)); z.SetLocalClearance(mm(0.2))
        z.SetThermalReliefGap(mm(0.3)); z.SetThermalReliefSpokeWidth(mm(0.3)); z.SetAssignedPriority(0)
    board.Add(z); return z

CU = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
zone_rect(-0.5, -0.5, W + 0.5, ANT_BAND, CU, keepout=True)
for l in CU: zone_rect(0.2, 0.2, W - 0.2, H - 0.2, [l], "GND")

def via(x, y):
    v = pcbnew.PCB_VIA(board); v.SetPosition(P(x, y)); v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3))
    v.SetNet(net("GND")); board.Add(v)
# fence just below the keep-out band, skipping the module itself
x = 1.0
while x <= W - 1.0:
    if not (20.2 < x < 29.8) and 7.0 < x < W - 7.0: via(x, ANT_BAND + 0.7)
    x += 1.5
# module corners (Raytac: GND vias especially at the four corners). The sides and bottom are left open:
# the left column, bottom row and DC/DC pins all fan out there. Add more GND vias by hand once routed.
for x, y in ((20.3, ANT_BAND + 0.7), (29.7, ANT_BAND + 0.7), (20.3, 13.6), (29.7, 13.6)): via(x, y)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
out = os.path.join(ROOT, f"{PROJ}.kicad_pcb")
board.Save(out)
print("saved", out, "footprints", len(COMPS), "placed", len(COMPS) - len(failed))
