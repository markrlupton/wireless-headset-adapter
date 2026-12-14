#!/usr/bin/env python3
"""Generate the Rev 0.1 board (placement only, no routing) from the schematic netlist.

Run with KiCad's own Python (it has the pcbnew module):
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 scripts/pcb.py .

Board: 50 x 98 mm, 4 layers (F.Cu sig/GND, In1 GND, In2 GND, B.Cu sig/GND), JLC 4-layer rules.
Antenna at the top edge with a full-width keep-out band; mini-XLR, USB-C and power switch on the bottom edge;
battery JST on the right edge and an 18650 holder (BT1) on the back, running from just below the module
to the bottom edge; buttons in a row across the front; mic preamp bottom-left next to the jack, headphone
amp and its +-5 V converter left of the codec, charger bottom-right.

Board coordinates below are local mm from the top-left corner of the outline (y down); ORG shifts them
onto the KiCad sheet.
"""
import os, sys, subprocess, xml.etree.ElementTree as ET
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
    f = load(fpid); f.SetReference(ref); f.SetValue(ref)
    for pad in f.Pads():
        n = PINNET.get((ref, pad.GetNumber()))
        if n: pad.SetNet(net(n))
    board.Add(f); FP[ref] = f

# fixed parts: (x, y, rotation)
FIXED = {
    "U1": (25.0, 6.7, 0),           # module: antenna end at the top edge, 0.5 mm in
    "J5": (12.0, 9.0, 0),            # 10-pin SWD, left of the module
    "J4": (41.5, 9.0, 0),           # Tag-Connect footprint, right of the module
    # nRF DC/DC parts in a column right at the module's DCC/DECR/DCCD/DECD pins
    "C3": (31.6, 6.6, 0), "L1": (31.6, 8.4, 0), "L2": (31.6, 10.1, 0), "C4": (31.6, 11.8, 0),
    "C2": (31.6, 13.5, 0), "C1": (34.6, 12.6, 90),
    # 32 kHz crystal right under XL1/XL2; DNP load caps either side, clear of BT1's top pin
    "Y1": (25.75, 14.5, 0), "C5": (21.6, 15.5, 90), "C6": (29.3, 16.0, 90),
    "SW2": (6.0, 32.0, 0), "SW3": (15.5, 32.0, 0), "SW4": (25.0, 32.0, 0), "SW5": (34.5, 32.0, 0), "SW6": (44.0, 32.0, 0),
    "U10": (12.0, 42.0, 0),         # OPA1622 headphone amp
    "U11": (10.0, 51.0, 0),         # TPS65135 +-5 V, beside the amp it feeds
    "U2": (25.0, 42.0, 0),          # codec
    "J3": (44.6, 41.0, 90),         # battery JST (alternative to BT1), cable out the right edge
    "TP4": (41.0, 47.6, 0), "TP5": (43.8, 47.6, 0), "TP14": (46.6, 47.6, 0),
    "U7": (32.2, 47.5, 0), "U9": (32.2, 52.0, 0),
    "U5": (44.2, 55.6, 90),         # CH340C, turned flat so its passives fit above it
    "U3": (10.0, 68.0, 0),          # mic preamp, next to the jack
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
# the two pins and two locating pegs go through, so they block both sides.
BT_X, BT_TOP = 25.85, 17.7
bt = FP["BT1"]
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

# keep a clear ring round the codec's 0.5 mm-pitch QFN so the router can fan its pins out
# (packed passives hard against it left five codec nets unroutable)
x1, y1, x2, y2 = crt(FP["U2"])
RECTS.append((x1 - 1.2, y1 - 1.2, x2 + 1.2, y2 + 1.2, "F"))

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
    "CODEC": (19.5, 36.0, 30.0, 60.0),
    "LDO":   (30.0, 44.5, 39.0, 60.0),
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
    "MCU":   "C1-C7 L1-L2 Y1 R1-R4 R11-R14 D1-D2",
    "CODEC": "C8-C16 C30-C33 R10 R15",
    "AMP":   "C17-C18 R16-R19 R35-R40 L3 C45-C48",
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

loose = [r for r in COMPS if r not in FIXED and not r.startswith("TP")]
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
