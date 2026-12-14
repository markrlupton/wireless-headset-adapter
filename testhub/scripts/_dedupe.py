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
