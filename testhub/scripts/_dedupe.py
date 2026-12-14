"""Remove duplicate track segments and segments lying inside a longer collinear one of the same net and layer
(left by Freerouting's repeated rounds; DRC reports their loose ends as dangling). Imported by route.py."""
import pcbnew
def dedupe(board):
    segs = [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]
    gone, drop = set(), []
    def on(p, a, b, tol=1000):      # within 1 um of segment a-b (KiCad internal units are nm)
        dx, dy = b.x - a.x, b.y - a.y; L = (dx * dx + dy * dy) ** 0.5
        if L == 0: return abs(p.x - a.x) + abs(p.y - a.y) <= tol
        if abs(dx * (p.y - a.y) - dy * (p.x - a.x)) / L > tol: return False
        return min(a.x, b.x) - tol <= p.x <= max(a.x, b.x) + tol and min(a.y, b.y) - tol <= p.y <= max(a.y, b.y) + tol
    for i, t in enumerate(segs):
        if id(t) in gone: continue
        for u in segs:
            if u is t or id(u) in gone or u.GetNetCode() != t.GetNetCode() or u.GetLayer() != t.GetLayer(): continue
            if u.GetWidth() > t.GetWidth(): continue
            if on(u.GetStart(), t.GetStart(), t.GetEnd()) and on(u.GetEnd(), t.GetStart(), t.GetEnd()):
                if u.GetLength() == t.GetLength() and id(u) < id(t) and u.GetWidth() == t.GetWidth(): continue
                gone.add(id(u)); drop.append(u)
    for u in drop: board.Delete(u)
    return len(drop)


def drop_stray_vias(board):
    """Delete signal vias that reach copper on fewer than two layers (Freerouting leftovers; DRC: via_dangling).
    GND vias are stitching into the pours and are left alone."""
    layers_at = {}
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_TRACE_T:
            for p in (t.GetStart(), t.GetEnd()):
                layers_at.setdefault((t.GetNetCode(), p.x, p.y), set()).add(t.GetLayer())
    pads = [pd for f in board.GetFootprints() for pd in f.Pads()]
    drop = []
    for v in board.GetTracks():
        if v.Type() != pcbnew.PCB_VIA_T or v.GetNetname() == "GND": continue
        pos = v.GetPosition()
        ls = set(layers_at.get((v.GetNetCode(), pos.x, pos.y), ()))
        for pd in pads:   # a via inside a pad (centred or not) is connected on that pad's layers
            if pd.GetNetCode() == v.GetNetCode() and pd.HitTest(pos):
                ls |= {l for l in (pcbnew.F_Cu, pcbnew.B_Cu) if pd.IsOnLayer(l)}
        if len(ls) < 2: drop.append(v)
    for v in drop: board.Delete(v)
    return len(drop)
