#!/usr/bin/env python3
"""Generate the RaceLink test hub (Rev 0.1) KiCad schematic, symbol lib, Teensy footprint, BOMs and expected nets.

A Teensy 4.1 (socketed) drives two Raytac MDBT53V-1M (nRF5340) modules, A and B. Each can run intercom or adapter
firmware, so the hub can stand in for either end of the headset adapter link. Per module the Teensy has:
  I2S (Teensy SAI1 -> A, SAI2 -> B; same nRF pins as the adapter: P0.12 MCK, P0.11 SCK, P0.10 LRCK, P0.09 SDOUT, P0.08 SDIN)
  UART (Serial1 -> A, Serial3 -> B; nRF P0.25 TX, P0.26 RX, as on the adapter)
  nRESET, BOOT (P0.15, MCUboot recovery), PTT (P0.14), SYNC (P0.13, latency marker), and LDO enable (power cycle).
Each module has its own LP5907 from Teensy VIN, with a bridged solder jumper + THT pads to measure its current.
Teensy 4.1 Ethernet (to the intercom) uses the Teensy's own 6-pin PHY header, not the edge pins.

Usage: python3 testhub/scripts/gen.py testhub
Symbol drawing code is shared with ../../scripts/gen.py (exec'd up to its design-data section).
"""
import os, sys, re, csv, json
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ADAPTER_GEN = os.path.join(HERE, "..", "..", "scripts", "gen.py")
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..")

# ---- pull in the adapter's symbol framework (helpers + MDBT53V, LP5907, Cortex SWD ... symbols)
src = open(ADAPTER_GEN).read().split("# ---------------------------------------------------------------- design data")[0]
_argv = sys.argv; sys.argv = [ADAPTER_GEN, "/tmp/_unused"]
g = {"__file__": ADAPTER_GEN, "__name__": "adapter_gen"}
exec(compile(src.replace("os.makedirs(OUT, exist_ok=True)", ""), ADAPTER_GEN, "exec"), g)
sys.argv = _argv
G, U, LIB, SYMPINS, TWO, FP = g["G"], g["U"], g["LIB"], g["SYMPINS"], g["TWO"], g["FP"]
prop, fnt, def_ic, def_power = g["prop"], g["fnt"], g["def_ic"], g["def_power"]
pa, pwi, pwo, bi = "passive", "power_in", "power_out", "bidirectional"

PROJ, LIBN = "racelink_testhub", "wha"
ROOT = U()
UP = {"VIN", "+3V3T", "+3V3_A", "+3V3_B", "LDO_A", "LDO_B"}
DOWN = {"GND"}
POWER = UP | DOWN
for k in [k for k in LIB if k in {"VBUS", "VBAT", "VSYS", "+3V3D", "+3V3A", "+3V3U"}]:
    LIB.pop(k); SYMPINS.pop(k, None)
g["UP"].clear(); g["UP"].update(UP)
for n in sorted(UP): def_power(n, "up")

FP.update({"TEENSY41": "testhub:Teensy41_Socket", "HDR1x8": "Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical",
           "HDR1x4": "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical"})

# ---- Teensy 4.1 symbol + socket footprint. Edge pins, USB at top:
#   left  column top->bottom: GND 0..12 3V3 24..32      right column top->bottom: VIN GND 3V3 23..13 GND 41..33
TL = ["GND"] + [str(i) for i in range(13)] + ["3V3"] + [str(i) for i in range(24, 33)]
TR = ["VIN", "GND", "3V3"] + [str(i) for i in range(23, 12, -1)] + ["GND"] + [str(i) for i in range(41, 32, -1)]
# pads DIP-style: left 1-24 top->bottom, right 25-48 bottom->top
TPAD = {}
for i, n in enumerate(TL): TPAD[i + 1] = n
for i, n in enumerate(TR): TPAD[48 - i] = n
def tname(n): return n if not n.isdigit() else f"D{n}"
def_ic("Teensy4.1", width=22.86, refp="A",
       left=[(str(i + 1), tname(TL[i]), pwi if TL[i] in ("GND", "3V3") else bi) for i in range(24)],
       right=[(str(48 - i), tname(TR[i]), pwi if TR[i] in ("GND", "VIN") else (pwo if TR[i] == "3V3" else bi)) for i in range(24)])
def_ic("Header_1x8", width=10.16, refp="J", left=[(str(i), str(i), pa) for i in range(1, 9)], right=[])
def_ic("PDM_Header_1x4", width=10.16, refp="J", left=[("1", "3V3", pa), ("2", "CLK", pa), ("3", "DAT", pa), ("4", "GND", pa)], right=[])

def teensy_fp():
    pads = []
    for p in range(1, 49):
        col, row = (0, p - 1) if p <= 24 else (1, 48 - p)
        x, y = col * 15.24, row * 2.54
        shape = "rect" if p == 1 else "circle"
        pads.append(f'  (pad "{p}" thru_hole {shape} (at {x:.2f} {y:.2f}) (size 1.7 1.7) (drill 1.0) (layers "*.Cu" "*.Mask"))')
    w, h = 17.78, 61.0   # Teensy 4.1 outline 17.78 x 60.96, USB end at y<0
    x0, y0 = 7.62 - w / 2, 29.21 - h / 2
    outl = "\n".join(f'  (fp_line (start {a[0]:.2f} {a[1]:.2f}) (end {b[0]:.2f} {b[1]:.2f}) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))'
                     for a, b in [((x0, y0), (x0 + w, y0)), ((x0 + w, y0), (x0 + w, y0 + h)), ((x0 + w, y0 + h), (x0, y0 + h)), ((x0, y0 + h), (x0, y0))])
    return (f'(footprint "Teensy41_Socket" (version 20240108) (generator "testhub_gen") (layer "F.Cu")\n'
            f'  (descr "Teensy 4.1 on two 1x24 2.54 mm female headers, 15.24 mm apart. Pads 1-24 left (pin GND,0..12,3V3,24..32), '
            f'25-48 right bottom-up. Keep the area over the Teensy clear: Ethernet MagJack kit and SD card")\n'
            f'  (attr through_hole)\n'
            f'  (property "Reference" "REF**" (at 7.62 -4) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))\n'
            f'  (property "Value" "Teensy4.1" (at 7.62 62) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))\n'
            f'  (fp_text user "USB" (at 7.62 1.0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))\n'
            + outl + "\n" + "\n".join(pads) + "\n)\n")

# ---- design data
PARTS, EXPECT = [], {}
def add(ref, sym, value, fp, x, y, nets, mpn="", lcsc="", note="", dnp=False):
    PARTS.append(dict(ref=ref, sym=sym, value=value, fp=fp, x=x, y=y, nets=nets, mpn=mpn, lcsc=lcsc, note=note, dnp=dnp))
    for p, n in nets.items():
        if n is not None: EXPECT[(ref, p)] = n

# Teensy pin -> net
TNET = {"GND": "GND", "3V3": "+3V3T", "VIN": "VIN",
        # module A: SAI1 + Serial1
        "23": "A_MCK", "21": "A_SCK_T", "20": "A_LRCK_T", "7": "A_SDIN_T", "8": "A_SDOUT_T", "1": "A_RX_T", "0": "A_TX_T",
        "26": "A_nRST_T", "27": "A_BOOT_T", "28": "A_PTT_T", "29": "A_SYNC_T", "30": "A_EN",
        # module B: SAI2 + Serial3
        "33": "B_MCK", "4": "B_SCK_T", "3": "B_LRCK_T", "2": "B_SDIN_T", "5": "B_SDOUT_T", "14": "B_RX_T", "15": "B_TX_T",
        "36": "B_nRST_T", "37": "B_BOOT_T", "38": "B_PTT_T", "39": "B_SYNC_T", "40": "B_EN",
        # expansion (I2C Wire, Serial4, spare)
        "18": "EXP_SDA", "19": "EXP_SCL", "16": "EXP_RX4", "17": "EXP_TX4", "22": "EXP_D22", "41": "EXP_D41"}
add("A1", "Teensy4.1", "Teensy 4.1", FP["TEENSY41"], 60.96, 101.6,
    {str(p): TNET.get(n) for p, n in TPAD.items()},
    mpn="PJRC Teensy 4.1 + 2x Samtec SSW-124-01-G-S (1x24 socket)", note="Socketed. Teensy powers the hub from VIN (USB 5 V, VUSB-VIN pad left joined). Ethernet: PJRC MagJack kit on the Teensy's own header")

R0603 = "0603 1% thick film"
groups, TITLES = [], []
for X, x0, dx in (("A", 180.34, 0), ("B", 180.34, 1)):
    gy = 60.96 + dx * 190.5
    rail, ldo = f"+3V3_{X}", f"LDO_{X}"
    uref = 2 * dx
    add(f"U{1 + uref}", "MDBT53V-1M", "MDBT53V-1M", FP["MDBT53V"], x0 + 30.48, gy + 30.48, {
        "26": rail, "29": rail, "35": f"{X}_DCC", "31": f"{X}_DCCD", "25": None, "33": f"{X}_DECD", "37": f"{X}_DECR",
        "2": f"{X}_SWDIO", "3": f"{X}_SWCLK", "4": f"{X}_nRESET", "1": "GND", "18": "GND", "27": "GND", "39": "GND",
        "23": f"{X}_XL1", "24": f"{X}_XL2", "22": None, "21": None, "30": None, "28": None,
        "17": f"{X}_SDIN", "15": f"{X}_SDOUT", "13": f"{X}_LRCK", "11": f"{X}_SCK", "9": f"{X}_MCK_N", "16": f"{X}_SYNC",
        "14": f"{X}_PTT", "12": f"{X}_BOOT", "10": f"{X}_PDM_CLK_N", "8": f"{X}_PDM_DAT", "6": None,
        "7": f"{X}_TX", "5": f"{X}_RX", "38": f"{X}_LED1", "20": None, "19": None,
        "36": f"{X}_LED2", "34": None, "32": None},
        mpn="Raytac MDBT53V-1M (nRF5340, chip antenna)", lcsc="C6300378",
        note=f"Radio {X}. Same pin use as the adapter for I2S/UART/BOOT/PTT, so adapter firmware runs with a board overlay. Antenna at board edge, keep-out on all layers")
    add(f"U{2 + uref}", "LP5907-3.3", "LP5907MFX-3.3/NOPB", FP["SOT235"], x0 + 157.48, gy + 30.48,
        {"1": "VIN", "3": f"{X}_EN", "2": "GND", "5": ldo, "4": None},
        mpn="LP5907MFX-3.3/NOPB", lcsc="C80670", note=f"Radio {X} supply; Teensy pin pulls EN low to power-cycle the radio")
    add(f"J{1 + dx}", "Cortex_SWD_10", "SWD 10-pin 1.27mm", FP["SWD10"], x0 + 157.48, gy + 83.82, {
        "1": rail, "2": f"{X}_SWDIO", "3": "GND", "4": f"{X}_SWCLK", "5": "GND", "6": None, "7": None, "8": None,
        "9": "GND", "10": f"{X}_nRESET"},
        mpn="Samtec FTSH-105-01-L-DV-K", lcsc="C5155080", note="nRF5340 DK Debug out / J-Link")
    # PDM mic breakout: nRF5340 PDM on P0.16 (CLK) / P0.17 (DIN); powered from this radio's rail so the mic
    # power-cycles with it. 1x4 2.54 mm: 3V3, CLK, DAT, GND (fits a common PDM mic breakout).
    add(f"J{4 + dx}", "PDM_Header_1x4", f"PDM {X}", FP["HDR1x4"], x0 + 157.48, gy + 124.46, {
        "1": rail, "2": f"{X}_PDM_CLK", "3": f"{X}_PDM_DAT", "4": "GND"},
        mpn="XFCN PZ254V-11-04P (1x4 2.54 mm male header)", lcsc="C2691448",
        note=f"PDM mic for radio {X}: CLK = P0.16 (through 33R), DAT = P0.17. The mic's L/R select is on the mic board")
    n = 10 * dx
    T = f"T{X}"
    groups.append((f"RADIO {X} SUPPORT  (decoupling, DC/DC, 32k xtal, LEDs)", x0 + 76.2, gy, 7, [
        (f"C{1 + n}", "C", "10uF", "C0805", rail, "GND", "0805 X5R", "C15850", "Module VDD bulk"),
        (f"C{2 + n}", "C", "100nF", "C0603", rail, "GND", "0603 X7R", "C14663", "Module VDD/VDDH"),
        (f"L{1 + 2 * dx}", "L", "10uH", "L0603", f"{X}_DCC", f"{X}_DECR", "Murata LQM18DN100M70L", "C713281", "DC/DC main, Raytac ref 8.1.2"),
        (f"C{3 + n}", "C", "1uF", "C0603", f"{X}_DECR", "GND", "0603 X7R 16V", "C15849", "DECR"),
        (f"L{2 + 2 * dx}", "L", "10uH", "L0603", f"{X}_DCCD", f"{X}_DECD", "Murata LQM18DN100M70L", "C713281", "DC/DC digital, Raytac ref 8.1.2"),
        (f"C{4 + n}", "C", "1uF", "C0603", f"{X}_DECD", "GND", "0603 X7R 16V", "C15849", "DECD"),
        (f"Y{1 + dx}", "Crystal", "32.768kHz", "XTAL", f"{X}_XL1", f"{X}_XL2", "TXC 9H03200033 9pF", "C409342", "Internal load caps"),
        (f"D{1 + 2 * dx}", "LED", "GREEN", "LED", f"{X}_LED1_A", "GND", "KENTO KT-0603YG 0603 yellow-green LED (Vf 2.0-2.2V)", "C2289", "Status (P0.31). Low-Vf green: ~1.2 mA from 3.3V through 1k"),
        (f"R{1 + n}", "R", "1k", "R0603", f"{X}_LED1", f"{X}_LED1_A", R0603, "C21190", ""),
        (f"D{2 + 2 * dx}", "LED", "RED", "LED", f"{X}_LED2_A", "GND", "0603 red LED", "C2286", "Link (P1.11)"),
        (f"R{2 + n}", "R", "1k", "R0603", f"{X}_LED2", f"{X}_LED2_A", R0603, "C21190", ""),
        (f"C{5 + n}", "C", "1uF", "C0603", "VIN", "GND", "0603 X7R 16V", "C15849", "LDO in"),
        (f"C{6 + n}", "C", "1uF", "C0603", ldo, "GND", "0603 X7R 16V", "C15849", "LDO out"),
        (f"JP{1 + dx}", "SolderJumper", "I_MEAS", "SJ_B", ldo, rail, "", "", "Cut to measure radio current between TP pads (PPK2 / ammeter)"),
        (f"TP{1 + 2 * dx}", "TestPoint", ldo, "TPTH", ldo, None, "", "", "Current-measure in"),
        (f"TP{2 + 2 * dx}", "TestPoint", rail, "TPTH", rail, None, "", "", "Current-measure out"),
        (f"R{3 + n}", "R", "100k", "R0603", f"{X}_EN", "+3V3T", R0603, "C25803", "Radio on by default; Teensy pulls low to power-cycle"),
    ]))
    groups.append((f"RADIO {X} <-> TEENSY  (33R on I2S, 1k on slow lines: limits back-power into an unpowered radio)", x0 + 76.2, gy + 114.3, 7, [
        (f"R{4 + n}", "R", "33", "R0603", f"{X}_MCK", f"{X}_MCK_N", R0603, "C23140", "MCK (either side may drive)"),
        (f"R{5 + n}", "R", "33", "R0603", f"{X}_SCK_T", f"{X}_SCK", R0603, "C23140", "BCLK"),
        (f"R{6 + n}", "R", "33", "R0603", f"{X}_LRCK_T", f"{X}_LRCK", R0603, "C23140", "LRCK"),
        (f"R{7 + n}", "R", "33", "R0603", f"{X}_SDIN_T", f"{X}_SDIN", R0603, "C23140", "Teensy -> radio audio"),
        (f"R{8 + n}", "R", "33", "R0603", f"{X}_SDOUT", f"{X}_SDOUT_T", R0603, "C23140", "Radio -> Teensy audio"),
        (f"R{9 + n}", "R", "1k", "R0603", f"{X}_RX_T", f"{X}_TX", R0603, "C21190", "UART radio TX -> Teensy RX"),
        (f"R{10 + n}", "R", "1k", "R0603", f"{X}_TX_T", f"{X}_RX", R0603, "C21190", "UART Teensy TX -> radio RX"),
        (f"R{31 + 5 * dx}", "R", "1k", "R0603", f"{X}_nRST_T", f"{X}_nRESET", R0603, "C21190", "Drive low / hi-Z only"),
        (f"R{32 + 5 * dx}", "R", "1k", "R0603", f"{X}_BOOT_T", f"{X}_BOOT", R0603, "C21190", "Low at reset = MCUboot recovery"),
        (f"R{33 + 5 * dx}", "R", "1k", "R0603", f"{X}_PTT_T", f"{X}_PTT", R0603, "C21190", "Simulated PTT"),
        (f"R{34 + 5 * dx}", "R", "1k", "R0603", f"{X}_SYNC", f"{X}_SYNC_T", R0603, "C21190", "Latency marker, either direction"),
        (f"R{35 + 5 * dx}", "R", "33", "R0603", f"{X}_PDM_CLK_N", f"{X}_PDM_CLK", R0603, "C23140", "PDM clock source termination"),
    ]))

add("J3", "Header_1x8", "EXPANSION", FP["HDR1x8"], 33.02, 233.68, {
    "1": "+3V3T", "2": "EXP_SDA", "3": "EXP_SCL", "4": "EXP_RX4", "5": "EXP_TX4", "6": "EXP_D22", "7": "EXP_D41", "8": "GND"},
    mpn="XFCN PZ254V-11-08P (1x8 2.54 mm male header)", lcsc="C492407", note="I2C (Wire), Serial4, D22, D41 for a codec / INA226 add-on later")
groups.append(("HUB BULK + I2C PULL-UPS", 15.24, 289.56, 6, [
    ("C21", "C", "10uF", "C0805", "VIN", "GND", "0805 X5R", "C15850", "VIN bulk"),
    ("C22", "C", "10uF", "C0805", "+3V3T", "GND", "0805 X5R", "C15850", "Teensy 3V3 out"),
    ("R21", "R", "4.7k", "R0603", "+3V3T", "EXP_SDA", R0603, "C23162", "I2C pull-up"),
    ("R22", "R", "4.7k", "R0603", "+3V3T", "EXP_SCL", R0603, "C23162", "I2C pull-up"),
]))

for title, gx, gy, ncol, its in groups:
    TITLES.append((title, gx - 5.08, gy - 15.24))
    for i, it in enumerate(its):
        ref, sym, val, fpk, top, bot, mpn, lcsc, note = it
        col, row = i % ncol, i // ncol
        nets = {"1": top} if sym == "TestPoint" else dict(zip(TWO[sym], (top, bot)))
        add(ref, sym, val, FP[fpk], gx + col * 12.7, gy + row * 38.1, nets, mpn, lcsc, note)

# ---- emit schematic (same scheme as the adapter: labels on signal pins, power symbols on rails)
items, pwr_n = [], [0]
def label(net, x, y, ang):
    just = {0: "left bottom", 180: "right bottom", 90: "left bottom", 270: "right bottom"}[ang]
    items.append(f'(label "{net}" (at {x:.2f} {y:.2f} {ang}) (fields_autoplaced) {fnt(justify=just)} (uuid {U()}))')
def wire(x1, y1, x2, y2):
    items.append(f'(wire (pts (xy {x1:.2f} {y1:.2f}) (xy {x2:.2f} {y2:.2f})) (stroke (width 0) (type default)) (uuid {U()}))')
def inst(lib, ref, x, y, props, pins, bom=True):
    items.append(f'(symbol (lib_id "{LIBN}:{lib}") (at {x:.2f} {y:.2f} 0) (unit 1) (in_bom {"yes" if bom else "no"}) (on_board yes) (dnp no) (uuid {U()})\n  '
                 + "\n  ".join(props) + "\n  " + " ".join(f'(pin "{n}" (uuid {U()}))' for n in pins) +
                 f'\n  (instances (project "{PROJ}" (path "/{ROOT}" (reference "{ref}") (unit 1)))))')
def power(net, x, y, sym=None):
    pwr_n[0] += 1
    ref = f"#{'FLG' if sym else 'PWR'}{pwr_n[0]:03d}"
    sym = sym or net
    vy = y - 2.54 if net in UP else y + 3.81
    inst(sym, ref, x, y, [prop("Reference", ref, x, y + 5.08, True), prop("Value", sym, x, vy),
                          prop("Footprint", "", x, y, True), prop("Datasheet", "", x, y, True)], ["1"], bom=False)

SMALL = set(TWO) | {"TestPoint"}
for p in PARTS:
    sym, X, Y = p["sym"], p["x"], p["y"]
    pm = SYMPINS[sym]
    small = sym in SMALL
    if small: rp, vp = (X + 2.54, Y - 1.27), (X + 2.54, Y + 1.27)
    else:
        ys = [v[1] for v in pm.values()]
        rp, vp = (X, Y - (max(ys) + 2 * G) - 1.27), (X, Y - (min(ys) - 2 * G) + 1.27)
    nopart = p["ref"].startswith(("TP", "JP"))
    inst(sym, p["ref"], X, Y, [prop("Reference", p["ref"], *rp, justify="left" if small else None),
                               prop("Value", p["value"], *vp, justify="left" if small else None),
                               prop("Footprint", p["fp"], X, Y, True), prop("Datasheet", "", X, Y, True),
                               prop("MPN", p["mpn"], X, Y, True), prop("LCSC", p["lcsc"], X, Y, True)], list(pm), bom=not nopart)
    side_pw = {}
    for num, (px, py, side) in pm.items():
        sx, sy = X + px, Y - py
        net = p["nets"].get(num)
        if net is None:
            items.append(f'(no_connect (at {sx:.2f} {sy:.2f}) (uuid {U()}))'); continue
        if net in POWER:
            if side == "T":
                if net in UP: power(net, sx, sy)
                else: wire(sx, sy, sx, sy - 2.54); power(net, sx, sy - 2.54)
            elif side == "B":
                if net in DOWN: power(net, sx, sy)
                else: wire(sx, sy, sx, sy + 2.54); power(net, sx, sy + 2.54)
            else: side_pw.setdefault((side, net), []).append((sx, sy))
        else:
            label(net, sx, sy, {"L": 180, "R": 0, "T": 90, "B": 270}[side])
    for (side, net), pts in side_pw.items():
        dx = -5.08 if side == "L" else 5.08
        pts.sort(key=lambda q: q[1])
        runs, cur = [], [pts[0]]
        for q in pts[1:]:
            if abs(q[1] - cur[-1][1] - G) < 0.01: cur.append(q)
            else: runs.append(cur); cur = [q]
        runs.append(cur)
        for run in runs:
            bx = run[0][0] + dx
            for (qx, qy) in run: wire(qx, qy, bx, qy)
            for a, b in zip(run, run[1:]): wire(bx, a[1], bx, b[1])
            for (qx, qy) in run[1:-1]: items.append(f'(junction (at {bx:.2f} {qy:.2f}) (diameter 0) (color 0 0 0 0) (uuid {U()}))')
            power(net, bx, run[0][1] if net in UP else run[-1][1])

# PWR_FLAGs: VIN and GND come in through the Teensy socket; +3V3_A/B are fed through the I_MEAS jumpers
for i, net in enumerate(["VIN", "GND", "+3V3_A", "+3V3_B"]):
    x, y = 25.4 + i * 10.16, 22.86
    power("PWR_FLAG", x, y, sym="PWR_FLAG")
    if net == "GND": wire(x, y, x, y + 2.54); power(net, x, y + 2.54)
    else: wire(x, y, x, y + 5.08); power(net, x, y + 5.08)

texts = [(t, x, y, 2.0) for t, x, y in TITLES] + [
    ("TEENSY 4.1 (socketed). A: SAI1 (MCLK1 23, BCLK1 21, LRCLK1 20, OUT1A 7, IN1 8), Serial1 (0/1), nRST 26 BOOT 27 PTT 28 SYNC 29 EN 30", 15.24, 30.48, 1.6),
    ("B: SAI2 (MCLK2 33, BCLK2 4, LRCLK2 3, OUT2 2, IN2 5), Serial3 (14/15), nRST 36 BOOT 37 PTT 38 SYNC 39 EN 40", 15.24, 34.29, 1.6),
    ("Ethernet to the intercom: PJRC MagJack kit on the Teensy's 6-pin PHY header (not the edge pins). Keep it clear.", 15.24, 38.1, 1.6),
    ("Before pulling EN low, set that radio's Teensy pins to inputs (1k/33R limit, but don't back-power it).", 15.24, 41.91, 1.6),
]
for t, x, y, s in texts:
    items.append(f'(text "{t}" (at {x:.2f} {y:.2f} 0) (effects (font (size {s} {s}) bold) (justify left bottom)) (uuid {U()}))')

os.makedirs(f"{OUT}/lib/testhub.pretty", exist_ok=True)
os.makedirs(f"{OUT}/fab", exist_ok=True)
sch = (f'(kicad_sch (version 20230121) (generator eeschema)\n(uuid {ROOT})\n(paper "A2")\n'
       f'(title_block (title "RaceLink Test Hub - Teensy 4.1 + 2x nRF5340") (date "2026-12-14") (rev "0.1") (company "") '
       f'(comment 1 "Test hub for the wireless headset adapter: two MDBT53V radios driven by a Teensy 4.1") '
       f'(comment 2 "Audio to the intercom over Teensy Ethernet"))\n'
       f'(lib_symbols\n' + "\n".join(LIB.values()) + '\n)\n' + "\n".join(items) +
       f'\n(sheet_instances (path "/" (page "1")))\n)\n')
open(f"{OUT}/{PROJ}.kicad_sch", "w").write(sch)
open(f"{OUT}/lib/{LIBN}.kicad_sym", "w").write("(kicad_symbol_lib (version 20220914) (generator testhub_gen)\n" + "\n".join(
    s.replace(f'(symbol "{LIBN}:', '(symbol "', 1) for s in LIB.values()) + "\n)\n")
open(f"{OUT}/lib/testhub.pretty/Teensy41_Socket.kicad_mod", "w").write(teensy_fp())
open(f"{OUT}/sym-lib-table", "w").write(f'(sym_lib_table\n  (lib (name "{LIBN}")(type "KiCad")(uri "${{KIPRJMOD}}/lib/{LIBN}.kicad_sym")(options "")(descr "Test hub symbols"))\n)\n')
open(f"{OUT}/fp-lib-table", "w").write(
    '(fp_lib_table\n'
    '  (lib (name "adapter")(type "KiCad")(uri "${KIPRJMOD}/../lib/adapter.pretty")(options "")(descr "Shared with the adapter (MDBT53V)"))\n'
    '  (lib (name "testhub")(type "KiCad")(uri "${KIPRJMOD}/lib/testhub.pretty")(options "")(descr "Test hub footprints"))\n)\n')
if not os.path.exists(f"{OUT}/{PROJ}.kicad_pro"):
    open(f"{OUT}/{PROJ}.kicad_pro", "w").write(json.dumps({"meta": {"filename": f"{PROJ}.kicad_pro", "version": 1}}, indent=2))

# ---- BOMs (JLC basic/all, full, DigiKey/Mouser/Newark); hand-solder rules as on the adapter
sys.path.insert(0, os.path.join(HERE, "..", "..", "scripts"))
import sourcing
def by_jlc(l): return bool(l) and sourcing.JLC.get(l, ("",))[0] == "Basic"
def refkey(r): m = re.match(r"([A-Z]+)(\d+)", r); return (m.group(1), int(m.group(2)))
grp = defaultdict(list)
for p in PARTS:
    if p["ref"].startswith(("TP", "JP")): continue
    grp[(p["value"], p["fp"], p["mpn"], p["lcsc"])].append(p["ref"])
rows = sorted(grp.items(), key=lambda kv: refkey(sorted(kv[1], key=refkey)[0]))
for name, pick in (("basic", by_jlc), ("all", bool)):
    with open(f"{OUT}/fab/{PROJ}_BOM_JLC_{name}.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "JLC Library", "JLC Stock"])
        for (val, fp, mpn, lcsc), refs in rows:
            if not pick(lcsc): continue
            st, q = sourcing.JLC.get(lcsc, ("unchecked", None))
            w.writerow([val, ",".join(sorted(refs, key=refkey)), fp.split(":")[1], lcsc, st, "unknown" if q is None else q])
with open(f"{OUT}/fab/{PROJ}_BOM_full.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["Qty", "Designator", "Value", "Description / MPN", "Footprint", "LCSC", "Assembly", "Note"])
    for (val, fp, mpn, lcsc), refs in rows:
        notes = sorted({p["note"] for p in PARTS if p["ref"] in refs and p["note"]})
        w.writerow([len(refs), ",".join(sorted(refs, key=refkey)), val, mpn, fp.split(":")[1], lcsc or "not at LCSC",
                    "JLC" if by_jlc(lcsc) else "hand", "; ".join(notes)])
# Distributor upload BOMs (DigiKey / Mouser / Newark): hand-solder parts, and every fitted part (_all).
sourcing.write_dist_boms(f"{OUT}/fab/{PROJ}", [(refs, mpn, lcsc, by_jlc(lcsc)) for (val, fp, mpn, lcsc), refs in rows], refkey)
json.dump({f"{r}.{p}": n for (r, p), n in EXPECT.items()}, open(f"{OUT}/fab/expected_nets.json", "w"), indent=1)
print("parts", len(PARTS), "pins", len(EXPECT))
