#!/usr/bin/env python3
"""Generate the test hub board (placement only, no routing) from the schematic netlist.

  KP=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
  $KP testhub/scripts/pcb.py testhub

Board: 100 x 70 mm, 4 layers (F.Cu sig, In1 GND plane, In2 sig/GND, B.Cu sig/GND), JLC 4-layer rules.
Teensy 4.1 socketed in the middle, USB on the top edge. Radio A on the left edge with its antenna off that edge,
radio B on the right edge (antennas ~85 mm apart); full-height keep-out strips along both edges. Each radio's
decoupling, DC/DC parts and crystal are pinned to its pins (ANCHORS), its LDO and SWD header sit beside it, and
the 33R / 1k series resistors to the Teensy go between the socket rows, under the Teensy (it sits ~8.5 mm up on
its sockets; keep tall parts out of there). The Ethernet MagJack kit plugs onto the Teensy itself.

Like the adapter: once the .kicad_pcb is hand-edited, stop running this and route.py.
"""
import os, sys, math, subprocess, xml.etree.ElementTree as ET
import pcbnew

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
PROJ = "racelink_testhub"
KICAD = "/Applications/KiCad/KiCad.app/Contents"
CLI = f"{KICAD}/MacOS/kicad-cli"
FPDIR = f"{KICAD}/SharedSupport/footprints"
W, H = 100.0, 70.0
ORG = (100.0, 100.0)
ANT_BAND = 4.3          # keep-out strip from each side edge: module end 0.5 mm in + 3.8 mm antenna area
TX, TY = 42.38, 6.0     # Teensy pad 1 (top of left socket row); rows 15.24 mm apart, pins 2.54 mm down

def P(x, y): return pcbnew.VECTOR2I(pcbnew.FromMM(ORG[0] + x), pcbnew.FromMM(ORG[1] + y))
def mm(v): return pcbnew.FromMM(v)

# ---------------------------------------------------------------- netlist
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

# ---------------------------------------------------------------- board, rules, nets, outline
board = pcbnew.BOARD()
board.SetCopperLayerCount(4)
ds = board.GetDesignSettings()
ds.m_TrackMinWidth = mm(0.127); ds.m_ViasMinSize = mm(0.45); ds.m_MinThroughDrill = mm(0.2); ds.m_CopperEdgeClearance = mm(0.3)
nc = ds.m_NetSettings.GetDefaultNetclass()
nc.SetTrackWidth(mm(0.2)); nc.SetClearance(mm(0.15)); nc.SetViaDiameter(mm(0.6)); nc.SetViaDrill(mm(0.3))
nets = {}
def net(name):
    if name not in nets:
        nets[name] = pcbnew.NETINFO_ITEM(board, name); board.Add(nets[name])
    return nets[name]
for nm in sorted(set(PINNET.values())): net(nm)
for (x1, y1, x2, y2) in ((0, 0, W, 0), (W, 0, W, H), (W, H, 0, H), (0, H, 0, 0)):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
    s.SetStart(P(x1, y1)); s.SetEnd(P(x2, y2)); s.SetWidth(mm(0.1)); board.Add(s)

# ---------------------------------------------------------------- footprints
def load(fpid):
    lib, name = fpid.split(":")
    path = {"adapter": os.path.join(ROOT, "..", "lib", "adapter.pretty"),
            "testhub": os.path.join(ROOT, "lib", "testhub.pretty")}.get(lib, f"{FPDIR}/{lib}.pretty")
    f = pcbnew.FootprintLoad(path, name)
    assert f, f"footprint not found: {fpid}"
    return f

FP, RECTS = {}, []
def crt(f):
    c = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
    bb = c.BBox() if c.OutlineCount() else f.GetBoundingBox(False)
    t = pcbnew.ToMM
    return (t(bb.GetLeft()) - ORG[0], t(bb.GetTop()) - ORG[1], t(bb.GetRight()) - ORG[0], t(bb.GetBottom()) - ORG[1])
def is_th(f): return any(pd.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH) for pd in f.Pads())
def place(ref, x, y, rot=0):
    f = FP[ref]; f.SetPosition(P(x, y)); f.SetOrientationDegrees(rot)
    RECTS.append((*crt(f), "FB" if is_th(f) else "F")); return f
def pad_xy(pd):
    v = pd.GetPosition(); return (pcbnew.ToMM(v.x) - ORG[0], pcbnew.ToMM(v.y) - ORG[1])

for ref, fpid in sorted(COMPS.items()):
    f = load(fpid); f.SetReference(ref); f.SetValue(VALUES.get(ref) or ref)
    for pad in f.Pads():
        n = PINNET.get((ref, pad.GetNumber()))
        if n: pad.SetNet(net(n))
    board.Add(f); FP[ref] = f

# Teensy: only its socket pads block the board (it sits above the parts between the rows), so log pads, not the outline
place_t = FP["A1"]; place_t.SetPosition(P(TX, TY)); place_t.SetOrientationDegrees(0)
for pd in place_t.Pads():
    x, y = pad_xy(pd); RECTS.append((x - 1.15, y - 1.15, x + 1.15, y + 1.15, "FB"))

MOD_Y = 35.0
FIXED = {
    "U1": (0.5 + 6.495, MOD_Y, 90),         # radio A, antenna end 0.5 mm from the left edge
    "U3": (W - 0.5 - 6.495, MOD_Y, -90),    # radio B, antenna end 0.5 mm from the right edge
    "J1": (24.0, 10.0, 0), "J2": (W - 24.0, 10.0, 0),      # SWD headers, near the top so a cable can leave upward
    "U2": (24.0, 60.0, 0), "U4": (W - 24.0, 60.0, 0),      # LDOs, near the bottom
    "J3": (66.5, 42.0, 0),                                  # expansion header, beside the Teensy's lower right
    "J4": (33.0, 16.0, 0), "J5": (W - 33.0, 16.0, 0),      # PDM mic headers (3V3, CLK, DAT, GND), below the SWD headers
}
for ref, (x, y, r) in FIXED.items(): place(ref, x, y, r)
PLACED = set(FIXED) | {"A1"}

for i, (x, y) in enumerate(((3.5, 3.5), (W - 3.5, 3.5), (3.5, H - 3.5), (W - 3.5, H - 3.5))):
    m = load("MountingHole:MountingHole_3.2mm_M3"); m.SetReference(f"H{i + 1}"); m.SetValue("M3")
    m.SetPosition(P(x, y)); board.Add(m); RECTS.append((*crt(m), "FB"))

# ---------------------------------------------------------------- anchors (radio support parts at their pins)
def overlaps(r, side):
    return any(any(c in q[4] for c in side) and not (r[2] <= q[0] or r[0] >= q[2] or r[3] <= q[1] or r[1] >= q[3]) for q in RECTS)

def anchor(ref, ic, pins, reach=8.0, step=0.25):
    f = FP[ref]
    targets = [(pd.GetNetname(), pad_xy(pd)) for pd in FP[ic].Pads() if pd.GetNumber() in pins]
    tnets = {n for n, _ in targets}
    mx = sum(q[0] for _, q in targets) / len(targets); my = sum(q[1] for _, q in targets) / len(targets)
    cands = []
    for rot in (0, 90, 180, 270):
        f.SetPosition(P(0, 0)); f.SetOrientationDegrees(rot)
        r = crt(f)
        offs = [(pd.GetNetname(), pad_xy(pd)) for pd in f.Pads() if pd.GetNetname() in tnets]
        if not offs: continue
        n = int(reach / step)
        for i in range(-n, n + 1):
            for j in range(-n, n + 1):
                ox, oy = mx + i * step, my + j * step
                sc = sum(min(math.dist((ox + o[0], oy + o[1]), q) for nn, o in offs if nn == tn) for tn, q in targets)
                cands.append((sc, rot, ox, oy, r))
    cands.sort(key=lambda c: c[0])
    for sc, rot, ox, oy, r in cands:
        rect = (r[0] + ox, r[1] + oy, r[2] + ox, r[3] + oy)
        if rect[0] < ANT_BAND + 0.5 or rect[2] > W - ANT_BAND - 0.5 or rect[1] < 0.5 or rect[3] > H - 0.5: continue
        if overlaps(rect, "F"): continue
        f.SetPosition(P(0, 0)); f.SetOrientationDegrees(rot); f.SetPosition(P(ox, oy))
        RECTS.append((*rect, "F")); PLACED.add(ref); return sc
    return None

ANCHORS = []
for X, (u, ldo, c, l, y) in (("A", ("U1", "U2", 0, 0, 1)), ("B", ("U3", "U4", 10, 2, 2))):
    # DC/DC inductors and their DECR / DECD caps first (they carry the switching current), then the supply caps:
    # with C2 first it took the spot at pin 33 and pushed the DECD cap ~4.5 mm away (3 vias on DECD)
    ANCHORS += [
        (f"L{1 + l}", u, ["35", "37"]), (f"C{3 + c}", u, ["37"]),
        (f"L{2 + l}", u, ["31", "33"]), (f"C{4 + c}", u, ["33"]),
        (f"C{2 + c}", u, ["26", "29"]), (f"Y{y}", u, ["23", "24"]), (f"C{1 + c}", u, ["26"]),
        (f"C{5 + c}", ldo, ["1"]), (f"C{6 + c}", ldo, ["5"]), (f"R{3 + c}", ldo, ["3"]),
    ]
for ref, ic, pins in ANCHORS:
    sc = anchor(ref, ic, pins)
    if sc is None: print("anchor failed:", ref)
    elif sc > 3.0: print(f"anchor far: {ref} {sc:.1f} mm from {ic}.{'/'.join(pins)}")

# ---------------------------------------------------------------- pack the rest into their block
def _refs(spec):
    out = []
    for part in spec.split():
        if "-" in part:
            a, b = part.split("-"); pre = a.rstrip("0123456789")
            out += [f"{pre}{i}" for i in range(int(a[len(pre):]), int(b[len(pre):]) + 1)]
        else: out.append(part)
    return out
BLOCK = {r: b for b, spec in {
    "A":      "D1-D2 R1-R2 R35 JP1 TP1-TP2",
    "B":      "D3-D4 R11-R12 R40 JP2 TP3-TP4",
    "SER":    "R4-R10 R31-R34 R14-R20 R36-R39",   # Teensy <-> radio series resistors, under the Teensy
    "HUB":    "C21-C22 R21-R22",
}.items() for r in _refs(spec)}
REGION = {
    "A":   (ANT_BAND + 0.8, 4.5, TX - 1.6, H - 1.0),
    "B":   (TX + 15.24 + 1.6, 4.5, W - ANT_BAND - 0.8, H - 1.0),
    "SER": (TX + 1.6, TY + 1.0, TX + 15.24 - 1.6, TY + 57.0),
    "HUB": (TX + 1.6, TY + 1.0, TX + 15.24 - 1.6, TY + 57.0),
}
def target(ref, region):
    pts = []
    for n in {PINNET[k] for k in PINNET if k[0] == ref} - {"GND", "VIN", "+3V3T"}:
        for r in PLACED:
            if r != ref: pts += [pad_xy(pd) for pd in FP[r].Pads() if pd.GetNetname() == n]
    if not pts: return ((region[0] + region[2]) / 2, (region[1] + region[3]) / 2)
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
def pack(ref, region, side="F", step=0.5):
    f = FP[ref]; tx, ty = target(ref, region)
    th = is_th(f); best = None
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

loose = [r for r in COMPS if r not in PLACED]
order = sorted(loose, key=lambda r: (["SER", "A", "B", "HUB"].index(BLOCK.get(r, "HUB")), r))
failed = [r for r in order if not pack(r, REGION[BLOCK.get(r, "HUB")])]
if failed: print("could not place:", failed)

# ---------------------------------------------------------------- keep-out strips, GND planes, stitching
def zone_rect(x1, y1, x2, y2, layers, netname=None, keepout=False, name=""):
    z = pcbnew.ZONE(board); ls = pcbnew.LSET()
    for l in layers: ls.AddLayer(l)
    z.SetLayerSet(ls)
    o = z.Outline(); o.NewOutline()
    for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)): o.Append(P(x, y))
    if keepout:
        z.SetIsRuleArea(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowFootprints(False); z.SetZoneName(name)
    else:
        z.SetNet(net(netname)); z.SetMinThickness(mm(0.2)); z.SetLocalClearance(mm(0.2))
        z.SetThermalReliefGap(mm(0.3)); z.SetThermalReliefSpokeWidth(mm(0.3)); z.SetAssignedPriority(0)
    board.Add(z); return z
CU = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
zone_rect(-0.5, -0.5, ANT_BAND, H + 0.5, CU, keepout=True, name="Radio A antenna keep-out")
zone_rect(W - ANT_BAND, -0.5, W + 0.5, H + 0.5, CU, keepout=True, name="Radio B antenna keep-out")
for l in CU: zone_rect(0.2, 0.2, W - 0.2, H - 0.2, [l], "GND")

def via(x, y):
    v = pcbnew.PCB_VIA(board); v.SetPosition(P(x, y)); v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3))
    v.SetNet(net("GND")); board.Add(v)
# fence along each keep-out strip, skipping the module (y within MOD_Y +-4.5) and the corner holes
for xv in (ANT_BAND + 0.7, W - ANT_BAND - 0.7):
    y = 8.0
    while y <= H - 8.0:
        if abs(y - MOD_Y) > 4.6: via(xv, y)
        y += 1.5
# module corners
for xv in (ANT_BAND + 0.7, W - ANT_BAND - 0.7):
    for yv in (MOD_Y - 4.6, MOD_Y + 4.6): via(xv, yv)
for xv in (0.5 + 13.0 - 0.3, W - 0.5 - 13.0 + 0.3):
    for yv in (MOD_Y - 4.6, MOD_Y + 4.6): via(xv, yv)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
out = os.path.join(ROOT, f"{PROJ}.kicad_pcb")
board.Save(out)
print("saved", out, "footprints", len(COMPS), "placed", len(COMPS) - len(failed))
