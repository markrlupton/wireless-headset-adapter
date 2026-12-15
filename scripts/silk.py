#!/usr/bin/env python3
"""Tidy the silkscreen of the routed board, in place. Run after route.py and before fab.py.

Run with KiCad's own Python (it has the pcbnew module):
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 scripts/silk.py .

Only silkscreen changes: reference and label text, and footprint silk outlines. Copper, placement and routing are
untouched, so this is safe on the routed board, and a re-run on its own output changes nothing. It does re-place
every label, so stop running it once the silk has been tuned by hand in KiCad.

- Outlines are cut back from the board edge (J1, J2 and SW1 hang over it) and 0.15 mm from other parts' pads.
- Text is 1.0 mm high with a 0.15 mm stroke, JLC's smallest legible legend. Each label goes beside its own part:
  clear of pads, holes and other silk, not over any part's body, and clearly nearer its own part than any part that
  looks like it on the bare board (any two-pad part looks like any other; an IC or button doesn't). A reference
  with no such spot is left off the silk rather than put where it could be misread; it is still on the assembly
  drawings, and the script lists them.
- The five buttons and the test points show their function (PTT, VOL+, TX ...) instead of SWn / TPn; the
  battery wire pads read + / - / NTC on the front and BAT+ / BAT- / NTC on the back. Connectors, LEDs and the power
  switch get a function label, J3 and BT1 get + / - marks, BT1 gets the cell note, and the board name and
  revision go on the front.
Labels added here are footprint fields named "Silk ..." (board text for the title), so they move with their part.
"""
import os, sys, math
import pcbnew

def drop(parent, item):
    """Remove item from its footprint or board. Remove() hands the item to Python, and freeing it there corrupts
    SWIG's type table (later calls return bare SwigPyObjects), so keep it alive: the script exits soon anyway."""
    parent.Remove(item); item.thisown = False

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
PROJ = "wireless_headset_adapter"
PCB = os.path.join(ROOT, f"{PROJ}.kicad_pcb")
mm, MM = pcbnew.FromMM, pcbnew.ToMM

TEXT_H, TEXT_W, TEXT_T = 1.0, 0.8, 0.15   # JLC: legend at least 1.0 mm high with a 0.15 mm stroke
PAD_CLR = 0.2       # text to pads and mask openings
LINE_PAD_CLR = 0.15 # outline to pads (JLC clips silk closer than this)
EDGE_CLR = 0.5      # text to board edge
LINE_EDGE_CLR = 0.35
SILK_GAP = 0.2      # text to outlines
LABEL_GAP = (0.7, 0.4)  # text to other text, side by side / stacked: any closer and neighbours read as one phrase
STEP = 0.2          # candidate grid
TITLE = "Wireless headset adapter  Rev 0.1"

# Identical parts where the function is what matters: the label replaces the reference on the silk.
def func_text(ref, value):
    if ref.startswith("SW") and ref != "SW1": return value                     # PTT, BOOT, VOL+, VOL-, RESET
    if ref.startswith("TP"): return {"PTT_EXT": "PTT"}.get(value, value)       # VSYS, TX, BAT+, ...
    return None

THT_TP = {"BAT+": "+", "BAT-": "-"}   # battery wire pads: + / - on the front (no room for the name), full name on the back
# Extra labels: (field name, text, pad it belongs beside or None for the part).
EXTRA = {
    "J1": [("Silk label", "HEADSET", None)],
    "J3": [("Silk label", "BATT", None), ("Silk +", "+", "1"), ("Silk -", "-", "2")],
    "J5": [("Silk label", "SWD", None)],
    "J6": [("Silk label", "PDM MIC", None), ("Silk 1", "3V3", "1"), ("Silk 2", "GND", "2"), ("Silk 3", "CLK", "3"),
           ("Silk 4", "DAT", "4")],
    "SW1": [("Silk label", "POWER", None)],
    "D1": [("Silk label", "STAT", None)],
    "D2": [("Silk label", "LINK", None)],
    "D3": [("Silk label", "CHG", None)],
    "BT1": [("Silk -", "-", "2")],
}
BT1_NOTE = "18650 protected button-top, 65-68 mm"
TITLE_AT = (115.0, 161.0)   # preferred spot for the title: the open band between the codec and the jack

b = pcbnew.LoadBoard(PCB)
FS, BS = pcbnew.F_SilkS, pcbnew.B_SilkS
SIDE_SILK = {"F": FS, "B": BS}
SIDE_CU = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu}
SIDE_MASK = {"F": pcbnew.F_Mask, "B": pcbnew.B_Mask}
SIDE_FAB = {"F": pcbnew.F_Fab, "B": pcbnew.B_Fab}


# ---------------------------------------------------------------- geometry
def rect_of(box): return (MM(box.GetLeft()), MM(box.GetTop()), MM(box.GetRight()), MM(box.GetBottom()))
def grow(r, d): return (r[0] - d, r[1] - d, r[2] + d, r[3] + d)
def hit(a, c): return a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]
def inside(a, c): return a[0] >= c[0] and a[1] >= c[1] and a[2] <= c[2] and a[3] <= c[3]
def union(rs):
    rs = list(rs)
    return (min(r[0] for r in rs), min(r[1] for r in rs), max(r[2] for r in rs), max(r[3] for r in rs)) if rs else None
def gap(a, c):
    return math.hypot(max(c[0] - a[2], a[0] - c[2], 0.0), max(c[1] - a[3], a[1] - c[3], 0.0))
def centre(r): return ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)

def clip(p, q, r):
    """Parameter range [t0, t1] of segment p-q inside rectangle r (Liang-Barsky), or None."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pk, qk in ((-dx, p[0] - r[0]), (dx, r[2] - p[0]), (-dy, p[1] - r[1]), (dy, r[3] - p[1])):
        if abs(pk) < 1e-12:
            if qk < 0: return None
        else:
            t = qk / pk
            if pk < 0: t0 = max(t0, t)
            else: t1 = min(t1, t)
    return (t0, t1) if t0 < t1 else None


class Grid:
    """Bucketed rectangles for quick overlap queries."""
    def __init__(s, cell=1.0): s.c, s.d = cell, {}
    def _cells(s, r):
        c = s.c
        for i in range(math.floor(r[0] / c), math.floor(r[2] / c) + 1):
            for j in range(math.floor(r[1] / c), math.floor(r[3] / c) + 1):
                yield i, j
    def add(s, r, tag=None):
        it = (r, tag)
        for k in s._cells(r): s.d.setdefault(k, []).append(it)
    def query(s, r):
        seen = set()
        for k in s._cells(r):
            for it in s.d.get(k, ()):
                if id(it) not in seen and hit(it[0], r):
                    seen.add(id(it)); yield it
    def any(s, r): return next(s.query(r), None) is not None


# ---------------------------------------------------------------- board outline
edges = [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
ew = MM(edges[0].GetWidth()) / 2 if edges else 0.0
BOARD = grow(rect_of(b.GetBoardEdgesBoundingBox()), -ew)
TEXT_AREA = grow(BOARD, -EDGE_CLR)

fps = {f.GetReference(): f for f in b.GetFootprints()}
def side(f): return "B" if f.IsFlipped() else "F"
def pad_rect(p): return rect_of(p.GetBoundingBox())
def pad_sides(p):
    if p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH): return ("F", "B")
    return tuple(s for s in ("F", "B") if p.IsOnLayer(SIDE_CU[s]) or p.IsOnLayer(SIDE_MASK[s]))

PADS = {"F": [], "B": []}          # (rect, ref, pad number)
for ref, f in fps.items():
    for p in f.Pads():
        for s in pad_sides(p): PADS[s].append((pad_rect(p), ref, p.GetNumber()))
    for g in f.GraphicalItems():   # mask openings drawn as shapes (the solder jumpers)
        for s in ("F", "B"):
            if g.GetLayer() == SIDE_MASK[s]: PADS[s].append((rect_of(g.GetBoundingBox()), ref, ""))


# ---------------------------------------------------------------- what an earlier run added
# Reused rather than re-made, so a re-run leaves the file alone; any not wanted this time is removed at the end.
OLD = {(f.GetReference(), fl.GetName()): fl for f in fps.values() for fl in f.GetFields()
       if fl.GetName().startswith("Silk ")}
OLD_TITLE = [d for d in b.GetDrawings() if d.GetClass() == "PCB_TEXT" and (d.GetText().startswith("RaceLink ") or d.GetText() == TITLE)
             and d.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS)]


# ---------------------------------------------------------------- outlines: cut back from pads and the board edge
LINE_AREA = grow(BOARD, -LINE_EDGE_CLR)
cut_pad, cut_edge, dropped = 0, 0, []
for ref, f in fps.items():
    s = side(f)
    for g in list(f.GraphicalItems()):
        if g.GetClass() != "PCB_SHAPE" or g.GetLayer() != SIDE_SILK[s]: continue
        w = MM(g.GetWidth()) / 2
        if g.GetShape() != pcbnew.SHAPE_T_SEGMENT:
            if not inside(grow(rect_of(g.GetBoundingBox()), -w), LINE_AREA):
                drop(f, g); dropped.append(ref)
            continue
        p = (MM(g.GetStartX()), MM(g.GetStartY())); q = (MM(g.GetEndX()), MM(g.GetEndY()))
        L = math.dist(p, q)
        keep = clip(p, q, grow(LINE_AREA, -w))
        if keep is None:
            drop(f, g); cut_edge += 1; continue
        if keep != (0.0, 1.0): cut_edge += 1
        spans = [keep]
        for r, pref, _ in PADS[s]:
            if pref == ref: continue      # stock outlines already clear their own pads
            win = clip(p, q, grow(r, LINE_PAD_CLR + w))
            if not win: continue
            nxt = []
            for a, c in spans:
                if win[1] <= a or win[0] >= c: nxt.append((a, c)); continue
                if win[0] > a: nxt.append((a, win[0]))
                if win[1] < c: nxt.append((win[1], c))
            if nxt != spans: cut_pad += 1
            spans = nxt
        spans = [(a, c) for a, c in spans if (c - a) * L >= 0.25]
        if spans == [(0.0, 1.0)]: continue
        if not spans:
            drop(f, g); continue
        def at(t): return pcbnew.VECTOR2I(mm(p[0] + (q[0] - p[0]) * t), mm(p[1] + (q[1] - p[1]) * t))
        for a, c in spans[1:]:
            n = pcbnew.PCB_SHAPE(f, pcbnew.SHAPE_T_SEGMENT)
            n.SetLayer(g.GetLayer()); n.SetWidth(g.GetWidth()); n.SetStart(at(a)); n.SetEnd(at(c))
            f.Add(n); n.thisown = False    # the footprint owns it now: Python must not free it
        g.SetStart(at(spans[0][0])); g.SetEnd(at(spans[0][1]))


# ---------------------------------------------------------------- obstacles
class Side:
    def __init__(s):
        s.pads, s.silk, s.holes, s.bodies, s.vias = Grid(), Grid(), Grid(), Grid(), Grid()
SIDES = {"F": Side(), "B": Side()}
BODY = {}
for s in ("F", "B"):
    for r, ref, num in PADS[s]: SIDES[s].pads.add(grow(r, PAD_CLR), (ref, num))
for ref, f in fps.items():
    s = side(f)
    if ref.startswith("H"):        # mounting holes: keep clear of the screw head
        for t in ("F", "B"): SIDES[t].holes.add(grow(rect_of(f.GetCourtyard(pcbnew.F_CrtYd).BBox()), 0.2), ref)
    fab = [rect_of(g.GetBoundingBox()) for g in f.GraphicalItems()
           if g.GetClass() == "PCB_SHAPE" and g.GetLayer() == SIDE_FAB[s]]
    body = union([pad_rect(p) for p in f.Pads()] + fab)
    if body: BODY[ref] = body; SIDES[s].bodies.add(body, ref)
    for g in f.GraphicalItems():
        if g.GetLayer() != SIDE_SILK[s]: continue
        if g.GetClass() == "PCB_SHAPE" and g.GetShape() == pcbnew.SHAPE_T_SEGMENT:
            w = MM(g.GetWidth()) / 2 + SILK_GAP
            p = (MM(g.GetStartX()), MM(g.GetStartY())); q = (MM(g.GetEndX()), MM(g.GetEndY()))
            n = max(1, math.ceil(math.dist(p, q) / 0.25))
            for i in range(n + 1):
                x, y = p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n
                SIDES[s].silk.add((x - w, y - w, x + w, y + w), ref)
        elif g.GetClass() == "PCB_SHAPE":
            SIDES[s].silk.add(grow(rect_of(g.GetBoundingBox()), SILK_GAP), ref)
        elif g.GetClass() == "PCB_TEXT" and g.IsVisible():
            SIDES[s].silk.add(grow(rect_of(g.GetEffectiveTextShape().BBox()), SILK_GAP), ref)
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA":
        for s in ("F", "B"): SIDES[s].vias.add(rect_of(t.GetBoundingBox()))


# ---------------------------------------------------------------- the owner's pointer, on the front
# Placed before the labels, in the biggest open spot near the title, kept DOG_CLR from every part so the labels
# still fit beside their parts; the labels then treat it as silk.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import silk_art
DOG_WIDTHS = (24, 22, 20, 18, 16, 14, 12, 10)
DOG_CLR = 1.4
def grid_rects(g): return list({id(it): it[0] for k in g.d.values() for it in k}.values())
FRONT = SIDES["F"]
dog = silk_art.place(b, FS, TEXT_AREA,
                     [grow(r, DOG_CLR) for r in grid_rects(FRONT.bodies)] + grid_rects(FRONT.pads)
                     + grid_rects(FRONT.holes) + grid_rects(FRONT.silk),
                     grid_rects(FRONT.vias), TITLE_AT, DOG_WIDTHS)
if dog:
    for r in dog[1]: FRONT.silk.add(grow(r, SILK_GAP), "dog")

# ---------------------------------------------------------------- labels
class Label:
    def __init__(s, text, obj, sd, ref, anchor, kind, maxd=2.5, angles=(0, 90), inside_ok=False, pref=None,
                 siblings=()):
        s.text, s.obj, s.side, s.ref, s.anchor, s.kind = text, obj, sd, ref, anchor, kind
        s.maxd, s.angles, s.inside_ok, s.pref, s.siblings = maxd, angles, inside_ok, pref, siblings
        s.off = {}
        cx, cy = centre(anchor)
        for a in angles:
            obj.SetTextAngle(pcbnew.EDA_ANGLE(a, pcbnew.DEGREES_T))
            obj.SetPosition(pcbnew.VECTOR2I(mm(cx), mm(cy)))
            r = rect_of(obj.GetEffectiveTextShape().BBox())
            s.off[a] = (r[0] - cx, r[1] - cy, r[2] - cx, r[3] - cy)

def style(t, sd, h=TEXT_H, w=TEXT_W, th=TEXT_T):
    t.SetLayer(SIDE_SILK[sd]); t.SetMirrored(sd == "B")
    t.SetTextSize(pcbnew.VECTOR2I(mm(w), mm(h))); t.SetTextThickness(mm(th))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
    t.SetItalic(False); t.SetBold(False); t.SetVisible(True)

def field(f, name, text):
    fl = OLD.pop((f.GetReference(), name), None)
    if fl is None:
        fl = pcbnew.PCB_FIELD(f, pcbnew.FIELD_T_USER, name)
        f.Add(fl); fl.thisown = False
    fl.SetText(text)
    return fl

labels = []
for ref, f in sorted(fps.items()):
    s = side(f)
    body = BODY.get(ref)
    big = body and (body[2] - body[0]) * (body[3] - body[1]) > 20
    reach = 3.0 if big else 2.5
    if ref.startswith("H"):
        f.Reference().SetVisible(False); continue
    fn = func_text(ref, f.GetValue())
    if fn:
        f.Reference().SetVisible(False)
        front, back = (THT_TP.get(fn, fn), fn) if str(f.GetFPID().GetLibItemName()).startswith("TestPoint_THTPad") else (fn, None)
        t = field(f, "Silk label", front); style(t, s)
        pref = (centre(body)[0], body[1] - 0.9) if ref.startswith("SW") else None   # button names above the button
        labels.append(Label(front, t, s, ref, body, "func", maxd=3.0 if pref else reach, pref=pref))
        if back:   # wire pads: the full name on the back, where there is room
            t = field(f, "Silk back", back); style(t, "B")
            labels.append(Label(back, t, "B", ref, body, "func", maxd=reach))
    else:
        t = f.Reference(); style(t, s)
        if ref == "BT1":   # inside the holder outline: the holder covers it once fitted
            labels.append(Label(ref, t, s, ref, body, "ref", maxd=0, angles=(0,), inside_ok=True,
                                pref=(centre(body)[0], body[1] + 14)))
        else:
            labels.append(Label(ref, t, s, ref, body, "ref", maxd=reach))
    for name, text, padnum in EXTRA.get(ref, ()):
        t = field(f, name, text); style(t, s)
        if padnum:
            pads = {p.GetNumber(): pad_rect(p) for p in f.Pads() if p.GetNumber()}
            pr = pads[padnum]
            if ref == "BT1":   # below the holder, matching the footprint's own + above it
                style(t, s, h=1.5, w=1.5, th=0.2)
                labels.append(Label(text, t, s, ref, pr, "mark", maxd=3.5, angles=(0,), inside_ok=True,
                                    pref=(centre(pr)[0], body[3] + 1.0)))
            else:
                labels.append(Label(text, t, s, ref, pr, "mark", maxd=1.5, angles=(0,),
                                    siblings=[r for n, r in pads.items() if n != padnum]))
        else:
            labels.append(Label(text, t, s, ref, body, "extra", maxd=reach + 1.0))

bt = fps["BT1"]
t = field(bt, "Silk note", BT1_NOTE); style(t, "B")
labels.append(Label(BT1_NOTE, t, "B", "BT1", BODY["BT1"], "note", maxd=0, angles=(90,), inside_ok=True,
                    pref=centre(BODY["BT1"])))
if OLD_TITLE:
    title = OLD_TITLE.pop(0)
else:
    title = pcbnew.PCB_TEXT(b); b.Add(title); title.thisown = False
title.SetText(TITLE); style(title, "F", h=1.2, w=1.0)
labels.append(Label(TITLE, title, "F", None, (TITLE_AT[0], TITLE_AT[1], TITLE_AT[0], TITLE_AT[1]), "title",
                    maxd=12.0, angles=(0,), inside_ok=True, pref=TITLE_AT))


def candidates(L):
    ax1, ay1, ax2, ay2 = L.anchor
    for a in L.angles:
        o = L.off[a]
        ext = max(o[2] - o[0], o[3] - o[1])
        x0, x1 = ax1 - L.maxd - ext, ax2 + L.maxd + ext
        y0, y1 = ay1 - L.maxd - ext, ay2 + L.maxd + ext
        nx, ny = int((x1 - x0) / STEP) + 1, int((y1 - y0) / STEP) + 1
        for i in range(nx):
            x = round((x0 + i * STEP) / 0.05) * 0.05
            for j in range(ny):
                y = round((y0 + j * STEP) / 0.05) * 0.05
                yield a, x, y, (x + o[0], y + o[1], x + o[2], y + o[3])

AMBIG = 0.4   # a label must read as its own part's by this much and by a factor of 2 (see assoc)
def offaxis(r, box):
    """How far text at r sits off the part's centre lines, ignoring the middle half of the part."""
    (cx, cy), (bx, by) = centre(r), centre(box)
    return min(max(0.0, abs(cx - bx) - (box[2] - box[0]) / 4), max(0.0, abs(cy - by) - (box[3] - box[1]) / 4))
def assoc(r, box):
    """How far text at r is from a part, as a reader judges it: the gap, plus a penalty for sitting off to one side
    (a label squarely beside one part and diagonally off another reads as the first one's). Lower is closer."""
    return gap(r, box) + 0.5 * offaxis(r, box)

# What a part looks like on the bare board: a test point is one pad, every two-pad part (R, C, L, FB, diode, LED)
# is a pair of pads, and an IC, button or connector is recognisable by its pad pattern.
LOOK = {ref: min(len(f.Pads()), 3) for ref, f in fps.items()}

def cost(L, r, a):
    """(cost, misleading) for text at rectangle r, or None if it can't go there. Misleading: over another part's
    body, or about as near another part as its own."""
    if not inside(r, TEXT_AREA): return None
    S = SIDES[L.side]
    if S.pads.any(r) or S.holes.any(r) or S.silk.any(r): return None
    g = gap(r, L.anchor)
    if g > L.maxd + 1e-9: return None
    c, bad = g, False
    if a == 90: c += 0.6
    c += 0.3 * min(sum(1 for _ in S.vias.query(r)), 5)
    cx, cy = centre(r)
    if L.pref: c += 0.5 * math.dist((cx, cy), L.pref)
    if L.kind in ("title", "note"): return c, False
    own = assoc(r, L.anchor)
    if not L.pref:
        acx, acy = centre(L.anchor)
        c += offaxis(r, L.anchor) + 0.3 * min(abs(cx - acx), abs(cy - acy))   # centred beside its part
    clear = max(own + AMBIG, 2 * own)
    for br, ref in S.bodies.query(grow(r, clear)):
        if ref == L.ref:
            if hit(br, r) and not L.inside_ok:                 # under its own part once fitted:
                if L.kind in ("func", "extra"): bad = True     # fine for an assembly reference, not for a name
                c += 3                                         # the user has to read (PTT, VOL+, HEADSET)
        elif hit(br, r): bad = True                            # under another part
        elif LOOK[ref] == LOOK[L.ref]:
            # A label is only mistaken for a neighbour that looks like its part: C16 between two pad pairs is
            # ambiguous, but U9 or VOL+ beside a resistor plainly belongs to the SOT-23 or the button.
            if assoc(r, br) < clear: bad = True
    for sr in L.siblings:
        if assoc(r, sr) < clear: bad = True
    return c, bad

# Every clear, unambiguous spot for each label, best first. Only the other labels change between passes.
for L in labels:
    L.cands = sorted((cb[0], a, x, y, r) for a, x, y, r in candidates(L)
                     for cb in [cost(L, r, a)] if cb is not None and not cb[1])

GROUP = {"title": 0, "note": 0, "mark": 1, "func": 2, "extra": 3, "ref": 4}
def place(first):
    """Greedy pass: each label takes its best spot still free. Labels in `first`, then those with the fewest
    spots, go first within their group."""
    taken = {"F": Grid(), "B": Grid()}
    got, miss = {}, []
    for L in sorted(labels, key=lambda L: (GROUP[L.kind], L not in first, len(L.cands))):
        for c, a, x, y, r in L.cands:
            if not taken[L.side].any(r):
                gx, gy = LABEL_GAP
                taken[L.side].add((r[0] - gx, r[1] - gy, r[2] + gx, r[3] + gy))
                got[L] = (c, a, x, y); break
        else:
            miss.append(L)
    return got, miss

# Greedy order decides who loses a contested spot: re-run with the labels left out so far placed first, and keep
# the pass that leaves the fewest out.
first, best = set(), None
for _ in range(8):
    got, miss = place(first)
    score = (len(miss), sum(v[0] for v in got.values()))
    if best is None or score < best[0]: best = (score, got, miss)
    if not miss or set(miss) <= first: break
    first |= set(miss)
_, got, miss = best

hidden = []
for L in labels:
    if L in got:
        c, a, x, y = got[L]
        L.obj.SetTextAngle(pcbnew.EDA_ANGLE(a, pcbnew.DEGREES_T))
        L.obj.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
    else:
        L.obj.SetVisible(False); hidden.append(L.ref if L.kind == "ref" else f"{L.ref} '{L.text}'")

for (ref, _), fl in OLD.items(): drop(fps[ref], fl)
for d in OLD_TITLE: drop(b, d)
pcbnew.SaveBoard(PCB, b)
print(f"silk: {len(labels)} labels, outlines cut at {cut_pad} pad crossings and {cut_edge} edge crossings, "
      f"{len(dropped)} shapes dropped past the edge ({', '.join(sorted(set(dropped))) or '-'})")
print(f"  pointer: {dog[0]} mm wide" if dog else "  pointer: no room on the front")
print(f"  {len(hidden)} left off the silk (no spot that is clear and unambiguous; all are on the assembly drawings): "
      f"{', '.join(sorted(hidden)) or 'none'}")
