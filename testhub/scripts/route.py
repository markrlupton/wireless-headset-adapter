#!/usr/bin/env python3
"""Autoroute the placed test hub board with Freerouting (adapted from ../../scripts/route.py).

  KP=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
  $KP testhub/scripts/route.py testhub /path/to/freerouting-cli [passes]

Antenna keep-outs here are strips along the left and right edges (radio A, radio B), not a top band.

Freerouting is not in the repo: get the CLI build from github.com/freerouting/freerouting/releases (v2.6.0 used).
Steps: set net classes and layer roles -> export Specctra DSN -> freerouting (fallback neck-down off; up to three
rounds until nothing is left unrouted) -> import SES -> widen any necked supply traces -> GND ties and stitching
vias -> refill zones -> save. Takes about 4-10 minutes.
Run it only on a board straight out of scripts/pcb.py: it routes whatever is unrouted, and pcb.py throws routing away.

Layers: F.Cu signal, In1.Cu solid GND plane (marked as a power layer, so nothing is routed on it),
In2.Cu signal with GND fill, B.Cu signal with GND fill.
"""
import os, re, sys, subprocess, tempfile
import pcbnew

ROOT = os.path.abspath(sys.argv[1])
FR = sys.argv[2]
PASSES = sys.argv[3] if len(sys.argv) > 3 else "100"
PCB = os.path.join(ROOT, "racelink_testhub.kicad_pcb")
def mm(v): return pcbnew.FromMM(v)

board = pcbnew.LoadBoard(PCB)
board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_SIGNAL)

# ---------------------------------------------------------------- net classes
ns = board.GetDesignSettings().m_NetSettings
CLASSES = {
    # name: (track, clearance, via dia, via drill, net patterns)
    "Power": (0.40, 0.20, 0.6, 0.3, ["VIN", "+3V3T", "+3V3_A", "+3V3_B", "LDO_A", "LDO_B"]),
    "DCDC":  (0.40, 0.20, 0.6, 0.3, [f"{x}_{n}" for x in "AB" for n in ("DCC", "DECR", "DCCD", "DECD")]),
}
for name, (tw, cl, vd, vdr, pats) in CLASSES.items():
    nc = pcbnew.NETCLASS(name)
    nc.SetTrackWidth(mm(tw)); nc.SetClearance(mm(cl)); nc.SetViaDiameter(mm(vd)); nc.SetViaDrill(mm(vdr))
    ns.SetNetclass(name, nc)
    for p in pats: ns.SetNetclassPatternAssignment(p, name)
ns.RecomputeEffectiveNetclasses()
board.SynchronizeNetsAndNetClasses(True)

# ---------------------------------------------------------------- pre-route each radio's DCC switch node
# A short straight top-layer track from the module's DCC pin to its inductor, locked so Freerouting keeps it.
# Left to itself Freerouting took radio A's DCC down to In2 and back (2 vias on the switch node). pcb.py puts the
# inductor's DCC pad straight in front of the pin, so their x (or y) ranges overlap and one straight segment joins them.
def preroute(netname, w=0.4):
    pads = [pd for f in board.GetFootprints() for pd in f.Pads() if pd.GetNetname() == netname]
    if len(pads) != 2: return False
    a, c = (pd.GetBoundingBox() for pd in pads)
    lo, hi = max(a.GetLeft(), c.GetLeft()), min(a.GetRight(), c.GetRight())
    if hi - lo >= mm(0.1):     # stacked vertically: vertical segment
        x = (lo + hi) // 2
        p1, p2 = pcbnew.VECTOR2I(x, pads[0].GetPosition().y), pcbnew.VECTOR2I(x, pads[1].GetPosition().y)
    else:
        lo, hi = max(a.GetTop(), c.GetTop()), min(a.GetBottom(), c.GetBottom())
        if hi - lo < mm(0.1): return False
        y = (lo + hi) // 2
        p1, p2 = pcbnew.VECTOR2I(pads[0].GetPosition().x, y), pcbnew.VECTOR2I(pads[1].GetPosition().x, y)
    t = pcbnew.PCB_TRACK(board); t.SetStart(p1); t.SetEnd(p2); t.SetWidth(mm(w)); t.SetLayer(pcbnew.F_Cu)
    t.SetNet(board.FindNet(netname)); t.SetLocked(True); board.Add(t)
    return True
for n in ("A_DCC", "B_DCC"):
    print("pre-routed", n, preroute(n))

# ---------------------------------------------------------------- DSN -> freerouting -> SES
tmp = tempfile.mkdtemp(prefix="route-")
dsn, ses = os.path.join(tmp, "board.dsn"), os.path.join(tmp, "board.ses")
# Hide the GND pours on F.Cu / In2.Cu / B.Cu from the router: otherwise it counts every GND pad as connected
# through them, and pads that the fill later can't reach (e.g. OPA1622 pin 3, boxed in between its V+ and V-
# pins) are left as islands. With only the In1 plane exported, every GND pad gets its own via to In1.
outer_gnd = [z for z in board.Zones() if not z.GetIsRuleArea() and z.GetNetname() == "GND"
             and not z.IsOnLayer(pcbnew.In1_Cu)]
for z in outer_gnd: board.Remove(z)
# Freerouting's fallback, when it stalls, re-routes the whole board necked down to 0.15 mm (VSYS included), so
# it is switched off, and its neck width for nets that won't fit at class width is raised from 0.15 to 0.3 mm
# (still fits out between 0.5 mm-pitch QFN pins with 0.2 mm clearance). A stall then leaves a few connections open: export what we have and run it again, up to
# three rounds, so it can rip up and finish the rest at full class width.
for rnd in range(3):
    if os.path.exists(ses): os.remove(ses)
    assert pcbnew.ExportSpecctraDSN(board, dsn), "DSN export failed"
    r = subprocess.run([FR, "-de", dsn, "-do", ses, "-mp", PASSES,
                        "--router.autorouter.explore_fallback_strategies=false",
                        "--router.neck_width_um=300"], capture_output=True, text=True)
    log = (r.stdout + r.stderr).splitlines()
    print("\n".join(l for l in log if any(k in l for k in ("unrouted connection", "stage completed", "ERROR")))[-2000:])
    assert os.path.exists(ses), "freerouting produced no session file"
    assert pcbnew.ImportSpecctraSES(board, ses), "SES import failed"
    m = [re.search(r"final score: [\d.]+ \((\d+) unrouted", l) for l in log]
    left = next((int(x.group(1)) for x in reversed(m) if x), None)
    print(f"round {rnd + 1}: {left} unrouted")
    if left == 0: break
for z in outer_gnd: board.Add(z)

# Freerouting's neck-down can leave stubs under the 0.127 mm board minimum where it squeezes out of a fine-pitch pad
MINW = pcbnew.FromMM(0.127)
for t in board.GetTracks():
    if t.Type() == pcbnew.PCB_TRACE_T and t.GetWidth() < MINW: t.SetWidth(MINW)

# QFN GND pins: short tie straight into the package's own GND exposed pad
gnd_net = board.FindNet("GND")
for f in board.GetFootprints():
    eps = [pd for pd in f.Pads() if pd.GetNetname() == "GND" and pd.GetSize().x > pcbnew.FromMM(1.2)
           and pd.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
    if not eps: continue
    ep = eps[0]; c = ep.GetPosition(); hx, hy = ep.GetSize().x // 2, ep.GetSize().y // 2
    for pd in f.Pads():
        if pd.GetNetname() != "GND" or pd.GetNumber() == ep.GetNumber() or pd.GetSize().x > pcbnew.FromMM(1.0): continue
        p = pd.GetPosition(); dx, dy = p.x - c.x, p.y - c.y
        if abs(dx) > abs(dy):   # pad on the left or right side: go straight in to the EP edge
            end = pcbnew.VECTOR2I(c.x + (hx - pcbnew.FromMM(0.1)) * (1 if dx > 0 else -1), p.y)
        else:
            end = pcbnew.VECTOR2I(p.x, c.y + (hy - pcbnew.FromMM(0.1)) * (1 if dy > 0 else -1))
        if abs(end.x - c.x) > hx or abs(end.y - c.y) > hy: continue   # pad not alongside the EP
        t = pcbnew.PCB_TRACK(board); t.SetStart(p); t.SetEnd(end); t.SetWidth(pcbnew.FromMM(0.15))   # 0.2 mm off a DCDC pin
        t.SetLayer(pcbnew.F_Cu); t.SetNet(gnd_net); board.Add(t)

# ---------------------------------------------------------------- widen necked-down supply traces
# When Freerouting stalls it necks every net down to 0.15 mm, power included. Put each Power / DCDC track back
# to the widest of its class width, 0.3, 0.25 or 0.2 mm that still clears all other-net copper on its layer.
def seg_seg(a, b):
    def d(px, py, x1, y1, x2, y2):
        dx, dy = x2 - x1, y2 - y1; L = dx * dx + dy * dy
        t = 0 if L == 0 else max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / L))
        return ((px - x1 - t * dx) ** 2 + (py - y1 - t * dy) ** 2) ** 0.5
    def cross(p, q, r): return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    p1, p2, p3, p4 = (a[0], a[1]), (a[2], a[3]), (b[0], b[1]), (b[2], b[3])
    if cross(p1, p2, p3) * cross(p1, p2, p4) < 0 and cross(p3, p4, p1) * cross(p3, p4, p2) < 0: return 0.0
    return min(d(*p1, *b), d(*p2, *b), d(*p3, *a), d(*p4, *a))
def seg_box(s, bx):
    x1, y1, x2, y2 = bx
    if any(x1 <= px <= x2 and y1 <= py <= y2 for px, py in ((s[0], s[1]), (s[2], s[3]))): return 0.0
    edges = ((x1, y1, x2, y1), (x2, y1, x2, y2), (x2, y2, x1, y2), (x1, y2, x1, y1))
    return min(seg_seg(s, e) for e in edges)
WIDEN = {n: CLASSES[c][0] for c in ("Power", "DCDC") for n in CLASSES[c][4]}
CL = 0.2 + 0.005
cu = []   # (net, layer or None for all copper layers, kind, geometry, halfwidth, track)
for t in board.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        x, y = pcbnew.ToMM(t.GetPosition().x), pcbnew.ToMM(t.GetPosition().y)
        cu.append([t.GetNetname(), None, "seg", (x, y, x, y), pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) / 2, None])
    else:
        s, e = t.GetStart(), t.GetEnd()
        cu.append([t.GetNetname(), t.GetLayer(), "seg", (pcbnew.ToMM(s.x), pcbnew.ToMM(s.y), pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)),
                   pcbnew.ToMM(t.GetWidth()) / 2, t])
for f in board.GetFootprints():
    for pd in f.Pads():
        bb = pd.GetBoundingBox(); box = (pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))
        for L in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
            if pd.IsOnLayer(L): cu.append([pd.GetNetname(), L, "box", box, 0.0, None])
widened = 0
for item in cu:
    t = item[5]
    if t is None or item[0] not in WIDEN: continue
    s, have = item[3], item[4] * 2
    for w in sorted({WIDEN[item[0]], 0.3, 0.25, 0.2}, reverse=True):
        if w <= have + 1e-6: break
        reach = w / 2 + CL
        ok = True
        for o in cu:
            if o[0] == item[0] or (o[1] is not None and o[1] != t.GetLayer()): continue
            g = o[3]
            if o[2] == "seg":
                if max(g[0], g[2]) + o[4] + reach < min(s[0], s[2]) or min(g[0], g[2]) - o[4] - reach > max(s[0], s[2]): continue
                if max(g[1], g[3]) + o[4] + reach < min(s[1], s[3]) or min(g[1], g[3]) - o[4] - reach > max(s[1], s[3]): continue
                if seg_seg(s, g) < reach + o[4]: ok = False; break
            else:
                if g[2] + reach < min(s[0], s[2]) or g[0] - reach > max(s[0], s[2]): continue
                if g[3] + reach < min(s[1], s[3]) or g[1] - reach > max(s[1], s[3]): continue
                if seg_box(s, g) < reach: ok = False; break
        if ok:
            t.SetWidth(pcbnew.FromMM(w)); item[4] = w / 2; widened += 1; break
print("supply track segments widened", widened)

# ---------------------------------------------------------------- GND stitching
# Freerouting treats GND as one plane, so pour islands on F/In2/B can end up with no via to In1.
# Drop GND vias on a grid wherever there is room on every layer (outside the antenna keep-out),
# plus one beside any GND pad that still has a free spot within 1.5 mm.
ORG, W, H, BAND = (100.0, 100.0), 100.0, 70.0, 4.3
VIA_R, CLR = 0.3, 0.25
gnd = board.FindNet("GND")
def to_mm(v): return (pcbnew.ToMM(v.x), pcbnew.ToMM(v.y))
OBST = []   # ("seg", x1, y1, x2, y2, halfwidth) / ("box", x1, y1, x2, y2)
for t in board.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        x, y = to_mm(t.GetPosition()); r = pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) / 2
        OBST.append(("box", x - r, y - r, x + r, y + r))
    else:
        (x1, y1), (x2, y2) = to_mm(t.GetStart()), to_mm(t.GetEnd())
        OBST.append(("seg", x1, y1, x2, y2, pcbnew.ToMM(t.GetWidth()) / 2))
for f in board.GetFootprints():
    for pd in f.Pads():
        bb = pd.GetBoundingBox()
        OBST.append(("box", pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())))
# nothing under the radio module (Raytac top-layer no-ground area, and its own pads underneath)
for mref in ("U1", "U3"):
    u1 = board.FindFootprintByReference(mref).GetCourtyard(pcbnew.F_CrtYd).BBox()
    OBST.append(("box", pcbnew.ToMM(u1.GetLeft()), pcbnew.ToMM(u1.GetTop()), pcbnew.ToMM(u1.GetRight()), pcbnew.ToMM(u1.GetBottom())))
def seg_d(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / L))
    return ((px - x1 - t * dx) ** 2 + (py - y1 - t * dy) ** 2) ** 0.5
def free(x, y):
    if not (ORG[0] + BAND + 0.8 < x < ORG[0] + W - BAND - 0.8 and ORG[1] + 1.0 < y < ORG[1] + H - 1.0): return False
    need = VIA_R + CLR
    for o in OBST:
        if o[0] == "seg":
            if seg_d(x, y, *o[1:5]) < need + o[5]: return False
        elif o[1] - need < x < o[3] + need and o[2] - need < y < o[4] + need: return False
    return True
def add_via(x, y):
    v = pcbnew.PCB_VIA(board); v.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
    v.SetWidth(mm(2 * VIA_R)); v.SetDrill(mm(0.3)); v.SetNet(gnd); board.Add(v)
    OBST.append(("box", x - VIA_R, y - VIA_R, x + VIA_R, y + VIA_R))
n = 0
gy = ORG[1] + 1.5
while gy < ORG[1] + H:
    gx = ORG[0] + BAND + 1.5
    while gx < ORG[0] + W:
        if free(gx, gy): add_via(gx, gy); n += 1
        gx += 2.5
    gy += 2.5
for f in board.GetFootprints():
    for pd in f.Pads():
        if pd.GetNetname() != "GND" or pd.GetAttribute() == pcbnew.PAD_ATTRIB_PTH: continue
        px, py = to_mm(pd.GetPosition())
        for r in (0.9, 1.2, 1.5):
            spot = next(((px + dx * r, py + dy * r) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (.7, .7), (-.7, .7), (.7, -.7), (-.7, -.7))
                         if free(px + dx * r, py + dy * r)), None)
            if spot: add_via(*spot); n += 1; break
print("GND stitching vias", n)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _dedupe import dedupe, drop_stray_vias
print("redundant track segments removed", dedupe(board))
print("stray signal vias removed", drop_stray_vias(board))
# drop zero-length stubs Freerouting leaves on some pads (DRC: dangling track)
for t in list(board.GetTracks()):
    if t.Type() == pcbnew.PCB_TRACE_T and t.GetLength() < pcbnew.FromMM(0.01): board.Delete(t)
# ...and snap track ends that miss another end of the same net by under 10 um (KiCad then calls them dangling)
ends = [(t, w) for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T for w in ("S", "E")]
def gp(t, w): return t.GetStart() if w == "S" else t.GetEnd()
for i, (t, w) in enumerate(ends):
    a = gp(t, w)
    for u, v in ends[i + 1:]:
        b = gp(u, v)
        if u is not t and u.GetNetCode() == t.GetNetCode() and a != b and abs(a.x - b.x) + abs(a.y - b.y) < pcbnew.FromMM(0.01):
            (u.SetStart if v == "S" else u.SetEnd)(a)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
board.Save(PCB)
print("routed and saved", PCB, "tracks", len(board.GetTracks()))
