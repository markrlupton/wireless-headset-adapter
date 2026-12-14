"""The owner's pointer silhouette on the silkscreen, for scripts/silk.py and testhub/scripts/silk.py.

lib/art/pointer_dog.json is the outline traced from the owner's photo (copied from preamp-bench/scripts/art):
one polygon, art-local mm, y down. place() finds the largest size that fits a clear spot on one side, nearest a
preferred point, and draws it there as one filled silk polygon in a group named "Pointer dog". A re-run reuses
that polygon, so the file only changes when the dog moves.
"""
import json, math, os
import pcbnew

ART = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib", "art", "pointer_dog.json")
GROUP = "Pointer dog"
RES = 0.2   # raster cell, mm
mm, MM = pcbnew.FromMM, pcbnew.ToMM


def _seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _mask(pts, w, h):
    """Row runs [(row, c0, c1)] of the raster cells the polygon touches: the cell centre is inside, or within a
    cell's half-diagonal of the outline. Also returns the size in cells."""
    nc, nr = int(math.ceil(w / RES)) + 1, int(math.ceil(h / RES)) + 1
    edges = list(zip(pts, pts[1:] + pts[:1]))
    near = RES * 0.75
    runs = []
    for r in range(nr):
        y = (r + 0.5) * RES
        xs = sorted(ax + (y - ay) * (bx - ax) / (by - ay) for (ax, ay), (bx, by) in edges if (ay > y) != (by > y))
        close = [e for e in edges if min(e[0][1], e[1][1]) - near <= y <= max(e[0][1], e[1][1]) + near]
        start = None
        for c in range(nc + 1):
            x = (c + 0.5) * RES
            on = c < nc and (sum(1 for v in xs if v < x) % 2 == 1
                             or any(_seg_dist(x, y, *a, *b) < near for a, b in close))
            if on and start is None: start = c
            if not on and start is not None:
                runs.append((r, start, c)); start = None
    return runs, nc, nr


def place(board, side_layer, area, obstacles, vias, pref, widths):
    """Draw the dog on side_layer at the largest width in `widths` (mm, descending) that fits inside `area`
    (x0, y0, x1, y1) clear of every rectangle in `obstacles`, nearest `pref` (x, y), with a small penalty per via
    under it. Returns the rectangles it covers (row runs, mm) for the label placer, or None if it fits nowhere."""
    art = json.load(open(ART))
    pts0, w0 = [tuple(p) for p in art["pts"]], art["w"]
    x0, y0 = area[0], area[1]
    NC, NR = int((area[2] - x0) / RES), int((area[3] - y0) / RES)

    def raster(rects):
        g = [[0] * (NC + 1) for _ in range(NR)]
        for a, b, c, d in rects:
            i0, i1 = max(0, int((a - x0) / RES)), min(NC - 1, int(math.ceil((c - x0) / RES)) - 1)
            j0, j1 = max(0, int((b - y0) / RES)), min(NR - 1, int(math.ceil((d - y0) / RES)) - 1)
            for j in range(j0, j1 + 1):
                row = g[j]
                for i in range(i0, i1 + 1): row[i] = 1
        for row in g:                      # prefix sums: row[i] = cells 0..i-1 occupied
            s = 0
            for i in range(NC + 1):
                v = row[i]; row[i] = s; s += v
        return g
    occ, via = raster(obstacles), raster(vias)

    for width in widths:
        k = width / w0
        pts = [(x * k, y * k) for x, y in pts0]
        runs, nc, nr = _mask(pts, w0 * k, art["h"] * k)
        best = None
        for oj in range(0, NR - nr, 2):
            for oi in range(0, NC - nc, 2):
                if any(occ[oj + r][oi + c1] - occ[oj + r][oi + c0] for r, c0, c1 in runs): continue
                cx, cy = x0 + (oi + nc / 2) * RES, y0 + (oj + nr / 2) * RES
                nv = sum(via[oj + r][oi + c1] - via[oj + r][oi + c0] for r, c0, c1 in runs)
                cost = math.hypot(cx - pref[0], cy - pref[1]) + 0.02 * nv
                if best is None or cost < best[0]: best = (cost, oi, oj)
        if best:
            _, oi, oj = best
            ox, oy = x0 + oi * RES, y0 + oj * RES
            _draw(board, side_layer, [(ox + x, oy + y) for x, y in pts])
            return width, [(ox + c0 * RES, oy + r * RES, ox + c1 * RES, oy + (r + 1) * RES) for r, c0, c1 in runs]
    _draw(board, side_layer, None)
    return None


def _draw(board, layer, pts):
    """Make the group's one polygon follow pts (None: remove the group). Reuses the polygon from a previous run."""
    groups = [g for g in board.Groups() if g.GetName() == GROUP]
    items = [it for g in groups for it in g.GetItems()]
    shape = next((it for it in items if it.GetClass() == "PCB_SHAPE"), None) if pts else None
    for g in groups:
        for it in list(g.GetItems()):
            g.RemoveItem(it)
            # SWIG hands out a new wrapper per call, so compare KiCad's ids, not Python objects
            if shape is None or it.m_Uuid.AsString() != shape.m_Uuid.AsString():
                board.Remove(it); it.thisown = False
        if g is not (groups[0] if pts else None): board.Remove(g); g.thisown = False
    if not pts: return
    if shape is None:
        shape = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_POLY)
        board.Add(shape); shape.thisown = False
    sps = pcbnew.SHAPE_POLY_SET(); sps.NewOutline()
    for x, y in pts: sps.Append(mm(round(x, 4)), mm(round(y, 4)))
    shape.SetPolyShape(sps); shape.SetLayer(layer); shape.SetWidth(0); shape.SetFilled(True)
    if groups:
        group = groups[0]
    else:
        group = pcbnew.PCB_GROUP(board); group.SetName(GROUP); board.Add(group); group.thisown = False
    group.AddItem(shape)
