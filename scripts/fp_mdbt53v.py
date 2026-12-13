#!/usr/bin/env python3
"""Raytac MDBT53V footprint from spec Ver.D, sec. 2.2 (p.9-10).
Spec drawing: top view, origin at bottom-left of the 7.8 x 12.4 module, antenna at the top.
KiCad: origin at module centre, y down. Pads 0.55 (x) x 0.4 (y); bottom row rotated (0.4 x 0.55).
Antenna area: top 3.8 mm -> keep-out on all copper layers (extend it on the board as wide as you can).
Top-layer no-ground pad: 1.5 x 1.15 mm, 2.05 mm from left edge, just under the antenna area.
"""
import sys, uuid
out = sys.argv[1]
W, H = 7.8, 12.4
def k(X, Y): return (round(X - W / 2, 4), round(H / 2 - Y, 4))

left_o = {1: 8.4, 2: 7.125, 4: 6.375, 6: 5.625, 8: 4.875, 10: 4.125, 12: 3.375, 14: 2.625, 16: 1.875}
left_i = {3: 6.75, 5: 6.0, 7: 5.25, 9: 4.5, 11: 3.75, 13: 3.0, 15: 2.25, 17: 1.5}
bottom = {18 + i: 0.525 + 0.75 * i for i in range(10)}
right_i = {36: 4.5, 34: 3.75, 32: 3.0, 30: 2.25, 28: 1.5}
right_o = {39: 8.4, 38: 5.625, 37: 4.875, 35: 4.125, 33: 3.375, 31: 2.625, 29: 1.875}

pads = []
# Column x from the labels above each column (0.6 / 1.55 / 6.25 / 7.2), NOT the bottom-row x labels.
for d, x in ((left_o, 0.6), (left_i, 1.55), (right_i, 6.25), (right_o, 7.2)):
    for n, y in d.items(): pads.append((n, *k(x, y), 0.55, 0.4))
for n, x in bottom.items(): pads.append((n, *k(x, 0.6), 0.4, 0.55))
assert sorted(p[0] for p in pads) == list(range(1, 40)), "pad set"

def U(): return str(uuid.uuid4())
def line(x1, y1, x2, y2, layer, w):
    return f'  (fp_line (start {x1} {y1}) (end {x2} {y2}) (stroke (width {w}) (type solid)) (layer "{layer}") (tstamp {U()}))'
def rect(x1, y1, x2, y2, layer, w):
    return "\n".join([line(x1, y1, x2, y1, layer, w), line(x2, y1, x2, y2, layer, w), line(x2, y2, x1, y2, layer, w), line(x1, y2, x1, y1, layer, w)])
def keepout(pts, layers, name):
    p = " ".join(f"(xy {x} {y})" for x, y in pts)
    return (f'  (zone (net 0) (net_name "") (layers {layers}) (tstamp {U()}) (name "{name}") (hatch full 0.5)\n'
            f'    (connect_pads (clearance 0)) (min_thickness 0.25) (filled_areas_thickness no)\n'
            f'    (keepout (tracks not_allowed) (vias not_allowed) (pads not_allowed) (copperpour not_allowed) (footprints allowed))\n'
            f'    (fill (thermal_gap 0.5) (thermal_bridge_width 0.5))\n    (polygon (pts {p})))')

hw, hh = W / 2, H / 2
ant_y = hh - 3.8                     # bottom edge of antenna area (KiCad y, negative = up)
ant = [(-hw - 2, -hh - 1), (hw + 2, -hh - 1), (hw + 2, -ant_y), (-hw - 2, -ant_y)]
x0, y0 = k(2.05, 12.4 - 3.8)        # top-layer no-ground pad
top_ng = [(x0, y0), (round(x0 + 1.5, 4), y0), (round(x0 + 1.5, 4), round(y0 + 1.15, 4)), (x0, round(y0 + 1.15, 4))]

s = [f'(footprint "Raytac_MDBT53V" (version 20221018) (generator pcbnew)',
     '  (layer "F.Cu")',
     '  (descr "Raytac MDBT53V-1M / MDBT53V-P1M nRF5340 module, 39-pad LGA, 7.8x12.4mm. Pads and keep-out per Raytac spec Ver.D sec 2.2-2.3")',
     '  (tags "nRF5340 BLE module Raytac MDBT53V")',
     '  (attr smd)',
     f'  (fp_text reference "REF**" (at 0 {-hh - 2.2}) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))) (tstamp {U()}))',
     f'  (fp_text value "Raytac_MDBT53V" (at 0 {hh + 1.5}) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))) (tstamp {U()}))',
     f'  (fp_text user "ANTENNA KEEP-OUT (all layers)" (at 0 {round(-hh + 1.9, 3)}) (layer "Cmts.User") (effects (font (size 0.5 0.5) (thickness 0.08))) (tstamp {U()}))',
     f'  (fp_text user "${{REFERENCE}}" (at 0 1) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))) (tstamp {U()}))',
     rect(-hw, -hh, hw, hh, "F.Fab", 0.1),
     line(-hw, -ant_y, hw, -ant_y, "F.Fab", 0.1),
     rect(-hw - 0.25, -hh - 0.25, hw + 0.25, hh + 0.25, "F.CrtYd", 0.05),
     # silk: outline corners clear of pads + pin-1 dot
     line(-hw - 0.15, -hh - 0.15, hw + 0.15, -hh - 0.15, "F.SilkS", 0.12),
     line(-hw - 0.15, -hh - 0.15, -hw - 0.15, round(-ant_y, 3), "F.SilkS", 0.12),
     line(hw + 0.15, -hh - 0.15, hw + 0.15, round(-ant_y, 3), "F.SilkS", 0.12),
     f'  (fp_circle (center {-hw - 0.6} {k(0, 8.4)[1]}) (end {-hw - 0.45} {k(0, 8.4)[1]}) (stroke (width 0.3) (type solid)) (fill solid) (layer "F.SilkS") (tstamp {U()}))',
     ]
for n, x, y, w, h in sorted(pads):
    s.append(f'  (pad "{n}" smd rect (at {x} {y}) (size {w} {h}) (layers "F.Cu" "F.Paste" "F.Mask") (tstamp {U()}))')
s.append(keepout(ant, '"*.Cu"', "MDBT53V antenna keep-out"))
s.append(keepout(top_ng, '"F.Cu"', "MDBT53V top-layer no ground"))
s.append(')')
open(out, "w").write("\n".join(s) + "\n")
print("pads", len(pads))
