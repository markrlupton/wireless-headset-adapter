#!/usr/bin/env python3
"""Generate the RaceLink wireless headset adapter (Rev 0.1) KiCad schematic, symbol lib, BOMs and pin map.

MDBT53V-1M (nRF5340) + TLV320AIC3204 codec + OPA2365 mic preamp + OPA1622 headphone amp (TPS65135 +-5 V),
one 5-pin mini-XLR headset jack, USB-C power/charge (BQ24072) with an 18650 holder and battery pads, CH340C USB-UART for serial console / MCUboot recovery,
Tag-Connect TC2030 + 10-pin Cortex SWD for programming.
Framework adapted from blackpill-audio-hat/scripts/gen.py.
"""
import uuid, csv, json, os, sys, re
from collections import defaultdict

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
PROJ = "wireless_headset_adapter"
LIBN = "wha"
os.makedirs(OUT, exist_ok=True)

def U(): return str(uuid.uuid4())
ROOT = U()
G = 2.54

UP = {"VBUS", "VBAT", "VSYS", "+3V3D", "+3V3A", "+3V3U"}
DOWN = {"GND"}
POWER = UP | DOWN

FP = {
    "R0603": "Resistor_SMD:R_0603_1608Metric",
    "C0603": "Capacitor_SMD:C_0603_1608Metric",
    "C0805": "Capacitor_SMD:C_0805_2012Metric",
    "C1206": "Capacitor_SMD:C_1206_3216Metric",
    "L0603": "Inductor_SMD:L_0603_1608Metric",
    "LED": "LED_SMD:LED_0603_1608Metric",
    "TVS": "Diode_SMD:D_SOD-523",
    "XTAL": "Crystal:Crystal_SMD_3215-2Pin_3.2x1.5mm",
    "SJ_O": "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm",
    "SJ_B": "Jumper:SolderJumper-2_P1.3mm_Bridged_RoundedPad1.0x1.5mm",
    "BTN": "Button_Switch_SMD:SW_SPST_TL3342",
    "SLIDE": "Button_Switch_SMD:SW_SPDT_PCM12",
    "TP": "TestPoint:TestPoint_Pad_D1.5mm",
    "TPTH": "TestPoint:TestPoint_THTPad_D1.5mm_Drill0.7mm",
    "MDBT53V": "adapter:Raytac_MDBT53V",
    "RHB": "Package_DFN_QFN:Texas_RHB0032E_VQFN-32-1EP_5x5mm_P0.5mm_EP3.45x3.45mm_ThermalVias",
    "RGT": "Package_DFN_QFN:VQFN-16-1EP_3x3mm_P0.5mm_EP1.68x1.68mm_ThermalVias",
    "RTE": "Package_DFN_QFN:WQFN-16-1EP_3x3mm_P0.5mm_EP1.68x1.68mm_ThermalVias",
    "DRC": "Package_SON:Texas_DRC0010J_ThermalVias",
    "L2016": "Inductor_SMD:L_Murata_DFE201610P",
    "SOIC8": "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
    "SOIC16": "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm",
    "SOT235": "Package_TO_SOT_SMD:SOT-23-5",
    "SOT236": "Package_TO_SOT_SMD:SOT-23-6",
    "USBC": "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
    "XLR5": "adapter:Switchcraft_TRAPC5MX",
    "JST2": "Connector_JST:JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal",
    "BH18650": "Battery:BatteryHolder_MPD_BH-18650-PC",
    "TC2030": "Connector:Tag-Connect_TC2030-IDC-NL_2x03_P1.27mm_Vertical",
    "SWD10": "Connector_PinHeader_1.27mm:PinHeader_2x05_P1.27mm_Vertical_SMD",
    "HDR4": "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
}

# ---------------------------------------------------------------- s-expr helpers
def fnt(size=1.27, hide=False, justify=None):
    j = f" (justify {justify})" if justify else ""
    h = " hide" if hide else ""
    return f"(effects (font (size {size} {size})){j}{h})"

def prop(name, val, x, y, hide=False, justify=None, ang=0):
    return f'(property "{name}" "{val}" (at {x:.2f} {y:.2f} {ang}) {fnt(hide=hide, justify=justify)})'

def pin_s(ptype, x, y, ang, length, name, num, hide=False):
    h = " hide" if hide else ""
    return (f'(pin {ptype} line (at {x:.2f} {y:.2f} {ang}) (length {length}){h} '
            f'(name "{name}" {fnt()}) (number "{num}" {fnt()}))')

def stroke(w=0.254): return f"(stroke (width {w}) (type default))"

LIB, SYMPINS, TWO = {}, {}, {}

def def_ic(name, left, right, width=20.32, refp="U"):
    n = max(len(left), len(right), 1)
    top = round(((n - 1) * G / 2) / G) * G
    hw = width / 2
    pins, pmap = [], {}
    for side, lst in (("L", left), ("R", right)):
        for i, p in enumerate(lst):
            if p is None: continue
            num, pname, ptype = p
            y = top - i * G
            x = -(hw + G) if side == "L" else (hw + G)
            pins.append(pin_s(ptype, x, y, 0 if side == "L" else 180, G, pname, num))
            pmap[num] = (x, y, side)
    y1, y2 = top + G, top - n * G
    body = f'(rectangle (start {-hw:.2f} {y1:.2f}) (end {hw:.2f} {y2:.2f}) {stroke()} (fill (type background)))'
    LIB[name] = (f'(symbol "{LIBN}:{name}" (pin_names (offset 1.016)) (in_bom yes) (on_board yes)\n'
                 f'  {prop("Reference", refp, 0, y1 + 1.27)}\n  {prop("Value", name, 0, y2 - 1.27)}\n'
                 f'  {prop("Footprint", "", 0, 0, True)}\n  {prop("Datasheet", "", 0, 0, True)}\n'
                 f'  (symbol "{name}_0_1" {body})\n  (symbol "{name}_1_1" {" ".join(pins)}))')
    SYMPINS[name] = pmap

def def_two(name, refp, graphics, pinlen, top="1", bot="2", tname="~", bname="~"):
    pins = [pin_s("passive", 0, 3.81, 270, pinlen, tname, top), pin_s("passive", 0, -3.81, 90, pinlen, bname, bot)]
    LIB[name] = (f'(symbol "{LIBN}:{name}" (pin_numbers hide) (pin_names (offset 0) hide) (in_bom yes) (on_board yes)\n'
                 f'  {prop("Reference", refp, 2.54, 1.27, justify="left")}\n  {prop("Value", name, 2.54, -1.27, justify="left")}\n'
                 f'  {prop("Footprint", "", 0, 0, True)}\n  {prop("Datasheet", "", 0, 0, True)}\n'
                 f'  (symbol "{name}_0_1" {graphics})\n  (symbol "{name}_1_1" {" ".join(pins)}))')
    SYMPINS[name] = {top: (0, 3.81, "T"), bot: (0, -3.81, "B")}
    TWO[name] = (top, bot)

def pl(pts, w=0.254, fill="none"):
    return f'(polyline (pts {" ".join(f"(xy {x} {y})" for x, y in pts)}) {stroke(w)} (fill (type {fill})))'

def_two("R", "R", f'(rectangle (start -1.016 2.54) (end 1.016 -2.54) {stroke()} (fill (type none)))', 1.27)
def_two("C", "C", pl([(-2.032, 0.762), (2.032, 0.762)], 0.508) + " " + pl([(-2.032, -0.762), (2.032, -0.762)], 0.508), 3.048)
def_two("L", "L", pl([(0, 2.54), (0, -2.54)]) + " " + " ".join(f'(arc (start 0 {2.54 - i * 1.27}) (mid 0.635 {1.905 - i * 1.27}) (end 0 {1.27 - i * 1.27}) {stroke()} (fill (type none)))' for i in range(4)), 1.27)
def_two("FB", "FB", f'(rectangle (start -1.27 2.54) (end 1.27 -2.54) {stroke()} (fill (type outline)))', 1.27)
def_two("SolderJumper", "JP", f'(rectangle (start -1.27 2.54) (end 1.27 0.381) {stroke()} (fill (type outline))) '
                              f'(rectangle (start -1.27 -0.381) (end 1.27 -2.54) {stroke()} (fill (type outline)))', 1.27)
# LED: anode (pin 2) on top, cathode (pin 1) bottom; KiCad LED footprints use pad 1 = K
def_two("LED", "D", pl([(-1.27, 1.27), (1.27, 1.27), (0, -1.27), (-1.27, 1.27)]) + " " + pl([(-1.27, -1.27), (1.27, -1.27)]),
        2.54, top="2", bot="1", tname="A", bname="K")
def_two("TVS_Bidir", "D", pl([(-1.27, 2.54), (1.27, 2.54), (0, 0), (-1.27, 2.54)]) + " " +
        pl([(-1.27, -2.54), (1.27, -2.54), (0, 0), (-1.27, -2.54)]) + " " + pl([(-1.778, 0.508), (-1.27, 0), (1.27, 0), (1.778, -0.508)]), 1.27)
def_two("Crystal", "Y", f'(rectangle (start -1.524 0.762) (end 1.524 -0.762) {stroke()} (fill (type none))) ' +
        pl([(-2.032, 1.524), (2.032, 1.524)]) + " " + pl([(-2.032, -1.524), (2.032, -1.524)]), 2.286)
def_two("Button", "SW", pl([(0, 2.54), (0, 1.27)]) + " " + pl([(0, -2.54), (0, -1.27)]) + " " +
        pl([(0, -1.27), (-1.524, 1.016)]) + " " + pl([(-2.54, 0), (-1.27, 0)]), 1.27)

def def_tp(name="TestPoint"):
    LIB[name] = (f'(symbol "{LIBN}:{name}" (pin_numbers hide) (pin_names (offset 0) hide) (in_bom yes) (on_board yes)\n'
                 f'  {prop("Reference", "TP", 2.54, 1.27, justify="left")}\n  {prop("Value", name, 2.54, -1.27, justify="left")}\n'
                 f'  {prop("Footprint", "", 0, 0, True)}\n  {prop("Datasheet", "", 0, 0, True)}\n'
                 f'  (symbol "{name}_0_1" (circle (center 0 1.27) (radius 0.762) {stroke()} (fill (type none))))\n'
                 f'  (symbol "{name}_1_1" {pin_s("passive", 0, -3.81, 90, 3.302, "1", "1")}))')
    SYMPINS[name] = {"1": (0, -3.81, "B")}
def_tp()

def def_power(name, style, flag=False):
    if style == "up":
        g = pl([(0, 0), (0, 1.27)]) + " " + pl([(-1.27, 1.27), (1.27, 1.27)]); vy = 2.54
    elif style == "flag":
        g = pl([(0, 0), (0, 1.27), (-1.016, 1.905), (0, 2.54), (1.016, 1.905), (0, 1.27)], 0); vy = 3.175
    else:
        g = pl([(0, 0), (0, -1.27), (1.27, -1.27), (0, -2.54), (-1.27, -1.27), (0, -1.27)]); vy = -3.81
    sym = "PWR_FLAG" if flag else name
    LIB[sym] = (f'(symbol "{LIBN}:{sym}" (power) (pin_names (offset 0)) (in_bom yes) (on_board yes)\n'
                f'  {prop("Reference", "#FLG" if flag else "#PWR", 0, -5.08, True)}\n  {prop("Value", sym, 0, vy)}\n'
                f'  {prop("Footprint", "", 0, 0, True)}\n  {prop("Datasheet", "", 0, 0, True)}\n'
                f'  (symbol "{sym}_0_1" {g})\n'
                f'  (symbol "{sym}_1_1" {pin_s("power_out" if flag else "power_in", 0, 0, 270 if style == "down" else 90, 0, sym, "1", hide=True)}))')
for n in sorted(UP): def_power(n, "up")
def_power("GND", "down")
def_power("PWR_FLAG", "flag", flag=True)

# ---------------------------------------------------------------- IC / connector symbols
pi, po, bi, pa, pwi, pwo, nc = "input", "output", "bidirectional", "passive", "power_in", "power_out", "no_connect"

def_ic("MDBT53V-1M", width=27.94, left=[
    ("26", "VDD", pwi), ("29", "VDDH", pwi), None, ("35", "DCC", pa), ("31", "DCCD", pa), ("25", "DCCH", pa),
    ("33", "DECD", pa), ("37", "DECR", pa), None, ("2", "SWDIO", bi), ("3", "SWCLK", pi), ("4", "~{RESET}", pi), None, None,
    None, None, None, None, None, None, None,
    ("1", "GND", pwi), ("18", "GND", pa), ("27", "GND", pa), ("39", "GND", pa),
], right=[
    ("23", "P0.00/XL1", bi), ("24", "P0.01/XL2", bi), ("22", "P0.02/NFC1", bi), ("21", "P0.03/NFC2", bi),
    ("30", "P0.04/AIN0", bi), ("28", "P0.05/AIN1", bi), ("17", "P0.08", bi), ("15", "P0.09", bi), ("13", "P0.10", bi),
    ("11", "P0.11", bi), ("9", "P0.12", bi), ("16", "P0.13", bi), ("14", "P0.14", bi), ("12", "P0.15", bi),
    ("10", "P0.16", bi), ("8", "P0.17", bi), ("6", "P0.18", bi), ("7", "P0.25/AIN4", bi), ("5", "P0.26/AIN5", bi),
    ("38", "P0.31", bi), ("20", "P1.02", bi), ("19", "P1.03", bi), ("36", "P1.11", bi), ("34", "P1.12", bi), ("32", "P1.13", bi),
])
def_ic("TLV320AIC3204", width=25.4, left=[
    None, ("6", "IOVDD", pwi), None, ("26", "LDOIN/HPVDD", pwi), ("24", "AVDD", pa), ("29", "DVDD", pa), None,
    ("1", "MCLK", pi), ("2", "BCLK", bi), ("3", "WCLK", bi), ("4", "DIN/MFP1", pi), ("5", "DOUT/MFP2", po), None,
    ("9", "SCL/SS", pi), ("10", "SDA/MOSI", bi), ("31", "~{RESET}", pi), None,
    ("30", "LDO_SELECT", pi), None, ("11", "MISO/MFP4", po), ("32", "GPIO/MFP5", bi), ("12", "SPI_SELECT", pi), ("8", "SCLK/MFP3", pi),
], right=[
    ("13", "IN1_L", pi), ("14", "IN1_R", pi), ("15", "IN2_L", pi), ("16", "IN2_R", pi), ("20", "IN3_L", pi), ("21", "IN3_R", pi), None,
    ("19", "MICBIAS", po), ("18", "REF", pa), None,
    ("22", "LOL", po), ("23", "LOR", po), ("25", "HPL", po), ("27", "HPR", po), None,
    ("7", "IOVSS", pwi), ("17", "AVSS", pwi), ("28", "DVSS", pwi), ("33", "EP", pwi),
])
def_ic("OPA2365", width=15.24, left=[("3", "+INA", pi), ("2", "-INA", pi), None, ("5", "+INB", pi), ("6", "-INB", pi)],
       right=[("8", "V+", pwi), ("1", "OUTA", po), None, ("7", "OUTB", po), ("4", "V-", pwi)])
def_ic("BQ24072", width=20.32, left=[
    ("13", "IN", pwi), None, ("4", "~{CE}", pi), ("6", "EN1", pi), ("5", "EN2", pi), ("15", "TD", pi), None,
    ("16", "ISET", pa), ("12", "ILIM", pa), ("14", "TMR", pa)],
    right=[("10", "OUT", pwo), ("11", "OUT", pa), ("2", "BAT", pa), ("3", "BAT", pa), ("1", "TS", pa), None,
           ("7", "~{PGOOD}", po), ("9", "~{CHG}", po), None, ("8", "VSS", pwi), ("17", "EP", pa)])
# -IN above +IN and blank rows under each grounded pin, so the GND symbols hang into empty space, not over a label
def_ic("OPA1622", width=15.24,
       left=[("10", "-INA", pi), ("1", "+INA", pi), None, None, ("6", "-INB", pi), ("5", "+INB", pi), None, None, ("8", "EN", pi)],
       right=[("2", "V+", pwi), ("9", "OUTA", po), None, None, ("7", "OUTB", po), None, ("4", "V-", pwi), ("11", "EP", pa), None,
              ("3", "GND", pwi)])
def_ic("TPS65135", width=17.78, left=[("1", "VIN", pwi), ("8", "EN", pi), None, ("4", "VAUX", pa), ("7", "FB", pi), ("6", "FBG", pi), None,
                                      ("5", "GND", pwi), ("11", "PGND", pa), ("12", "PGND", pa), ("17", "EP", pa)],
       right=[("15", "L1", pa), ("16", "L1", pa), ("13", "L2", pa), ("14", "L2", pa), None,
              ("9", "OUTP", pwo), ("10", "OUTP", pa), ("2", "OUTN", pwo), ("3", "OUTN", pa)])
def_ic("LP5907-3.3", width=15.24, left=[("1", "IN", pwi), ("3", "EN", pi), ("2", "GND", pwi)],
       right=[("5", "OUT", pwo), None, ("4", "NC", nc)])
def_ic("CH340C", width=17.78, left=[("16", "VCC", pwi), ("4", "V3", pa), None, ("5", "UD+", bi), ("6", "UD-", bi), None, ("15", "R232", pi), ("1", "GND", pwi)],
       right=[("2", "TXD", po), ("3", "RXD", pi), None, ("9", "~{CTS}", pi), ("10", "~{DSR}", pi), ("11", "~{RI}", pi),
              ("12", "~{DCD}", pi), ("13", "~{DTR}", po), ("14", "~{RTS}", po), ("7", "NC", nc), ("8", "NC", nc)])
def_ic("USBLC6-2SC6", width=15.24, left=[("1", "I/O1", pa), ("6", "I/O1", pa), ("3", "I/O2", pa), ("4", "I/O2", pa)],
       right=[("5", "VBUS", pa), None, None, ("2", "GND", pa)])
def_ic("USB_C_Power_Data", width=15.24, refp="J", left=[], right=[
    ("A4", "VBUS", pa), ("A9", "VBUS", pa), ("B4", "VBUS", pa), ("B9", "VBUS", pa), None,
    ("A5", "CC1", pa), ("B5", "CC2", pa), None, ("A6", "D+", pa), ("B6", "D+", pa), ("A7", "D-", pa), ("B7", "D-", pa), None,
    ("A8", "SBU1", pa), ("B8", "SBU2", pa), None,
    ("A1", "GND", pa), ("A12", "GND", pa), ("B1", "GND", pa), ("B12", "GND", pa), ("SH", "SHIELD", pa)])   # SH: the HRO footprint names its 4 shell tabs SH
def_ic("MiniXLR5_Male", width=12.7, refp="J", left=[("1", "MIC+", pa), ("2", "MIC-", pa), ("3", "GND", pa), ("4", "SPK_L", pa), ("5", "SPK_R", pa)], right=[])
def_ic("Battery_JST_PH2", width=10.16, refp="J", left=[("1", "BAT+", pa), ("2", "BAT-", pa)], right=[])
def_ic("Battery_18650_Holder", width=10.16, refp="BT", left=[("1", "+", pa), ("2", "-", pa)], right=[])
def_ic("SW_SPDT", width=10.16, refp="SW", left=[("1", "A", pa), ("2", "COM", pa), ("3", "B", pa)], right=[])
def_ic("TC2030_SWD", width=15.24, refp="J", left=[("1", "VTREF", pa), ("2", "SWDIO", pa), ("3", "~{RESET}", pa),
                                                   ("4", "SWCLK", pa), ("5", "GND", pa), ("6", "SWO", pa)], right=[])
def_ic("Cortex_SWD_10", width=15.24, refp="J", left=[("1", "VTREF", pa), ("2", "SWDIO", pa), ("3", "GND", pa), ("4", "SWCLK", pa),
                                                     ("5", "GND", pa), ("6", "SWO", pa), ("7", "KEY", pa), ("8", "NC", pa),
                                                     ("9", "GNDDET", pa), ("10", "~{RESET}", pa)], right=[])

# ---------------------------------------------------------------- design data
PARTS, EXPECT = [], {}
def add(ref, sym, value, fp, x, y, nets, mpn="", lcsc="", note="", dnp=False):
    PARTS.append(dict(ref=ref, sym=sym, value=value, fp=fp, x=x, y=y, nets=nets, mpn=mpn, lcsc=lcsc, note=note, dnp=dnp))
    for p, n in nets.items():
        if n is not None: EXPECT[(ref, p)] = n

# --- MCU module
add("U1", "MDBT53V-1M", "MDBT53V-1M", FP["MDBT53V"], 76.2, 116.84, {
    "26": "+3V3D", "29": "+3V3D", "35": "DCC", "31": "DCCD", "25": None, "33": "DECD", "37": "DECR",
    "2": "SWDIO", "3": "SWCLK", "4": "nRESET", "1": "GND", "18": "GND", "27": "GND", "39": "GND",
    "23": "XL1", "24": "XL2", "22": "PDM_DATA", "21": "TP_NFC2", "30": "VBAT_SENSE", "28": "PDM_CLK_MCU",
    "17": "MCU_SDIN", "15": "MCU_SDOUT", "13": "MCU_LRCK", "11": "MCU_SCK", "9": "MCU_MCK", "16": "CODEC_nRST",
    "14": "BTN_PTT", "12": "BTN_BOOT", "10": "BTN_VOLUP", "8": "BTN_VOLDN", "6": "AMP_EN",
    "7": "UART_TX", "5": "UART_RX", "38": "LED_STAT", "20": "I2C_SDA", "19": "I2C_SCL",
    "36": "LED_LINK", "34": "CHG_n", "32": "PGOOD_n"},
    mpn="Raytac MDBT53V-1M (nRF5340, chip antenna)", lcsc="C6300378",
    note="Footprint per Raytac spec Ver.D 2.2; module at board edge, antenna keep-out on all layers; normal-voltage mode (VDD=VDDH)")

# --- codec
add("U2", "TLV320AIC3204", "TLV320AIC3204IRHBR", FP["RHB"], 327.66, 116.84, {
    "6": "+3V3D", "26": "+3V3A", "24": "AVDD", "29": "DVDD",
    "1": "MCLK", "2": "BCLK", "3": "WCLK", "4": "DIN", "5": "DOUT",
    "9": "I2C_SCL", "10": "I2C_SDA", "31": "CODEC_nRST",
    "30": "+3V3D", "11": None, "32": None, "12": "GND", "8": "GND",
    "13": "CODEC_IN1L", "14": "UNUSED_IN", "15": "UNUSED_IN", "16": "CODEC_IN2R", "20": "CODEC_IN3L", "21": "CODEC_IN3R",
    "19": None, "18": "REF", "22": "LOL", "23": "LOR", "25": None, "27": None,
    "7": "GND", "17": "GND", "28": "GND", "33": "GND"},
    mpn="TLV320AIC3204IRHBR", lcsc="C24109", note="NRND at TI; TLV320AIC3254IRHBR is a pin-compatible drop-in")

# --- mic preamp
add("U3", "OPA2365", "OPA2365AIDR", FP["SOIC8"], 485.14, 109.22, {
    "3": "MIC_P_IN", "2": "PRE_FB_A", "5": "MIC_N_IN", "6": "PRE_FB_B",
    "8": "+3V3A", "1": "PRE_P", "7": "PRE_N", "4": "GND"},
    mpn="OPA2365AIDR (2.2-5.5V RRIO, 4.5nV/rtHz)", lcsc="C130011", note="Alternates: AD8656ARZ, OPA2350 (same SOIC-8 dual pinout)")

# --- headset jack
add("J1", "MiniXLR5_Male", "HEADSET (TA5M)", FP["XLR5"], 563.88, 109.22, {
    "1": "MIC_P_J", "2": "MIC_N_J", "3": "GND", "4": "HS_L", "5": "HS_R"},
    mpn="Switchcraft TRAPC5MX", note="Not at LCSC - hand-solder, buy from DigiKey/Mouser/Newark. Same jack and pinout as intercom_pcb J1-J4 (1 MIC+, 2 MIC-, 3 GND, 4 L, 5 R)")

# --- USB / UART
add("J2", "USB_C_Power_Data", "USB-C", FP["USBC"], 33.02, 297.18, {
    "A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS", "A5": "CC1", "B5": "CC2",
    "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DM", "B7": "USB_DM", "A8": None, "B8": None,
    "A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "SH": "GND"},
    mpn="HRO TYPE-C-31-M-12", lcsc="C165948")
add("U4", "USBLC6-2SC6", "USBLC6-2SC6", FP["SOT236"], 93.98, 294.64, {
    "1": "USB_DP", "6": "USB_DP", "3": "USB_DM", "4": "USB_DM", "5": "VBUS", "2": "GND"},
    mpn="USBLC6-2SC6", lcsc="C7519", note="Flow-through: pins 1-6 and 3-4 are the same line")
add("U5", "CH340C", "CH340C", FP["SOIC16"], 152.4, 299.72, {
    "16": "+3V3U", "4": "+3V3U", "5": "USB_DP", "6": "USB_DM", "15": "GND", "1": "GND",
    "2": "CH_TXD", "3": "CH_RXD", "9": None, "10": None, "11": None, "12": None, "13": None, "14": None, "7": None, "8": None},
    mpn="CH340C (internal oscillator)", lcsc="C84681", note="Powered only from USB (U9) so it can't load the battery; alt CP2102N needs new layout")

# --- charger / power
add("U6", "BQ24072", "BQ24072RGTR", FP["RGT"], 241.3, 299.72, {
    "13": "VBUS", "4": "GND", "6": "CHG_EN1", "5": "GND", "15": "GND",
    "16": "ISET", "12": "ILIM", "14": None,
    "10": "VSYS", "11": "VSYS", "2": "VBAT", "3": "VBAT", "1": "TS",
    "7": "PGOOD_n", "9": "CHG_n", "8": "GND", "17": "GND"},
    mpn="BQ24072RGTR", lcsc="C140288", note="Power path; OUT = VBAT+225mV (min 3.4V). EN1=H/EN2=L -> 500 mA USB limit. TMR open = default safety timer. Alt: BQ24073 (TD->different fn) - check before swapping")
add("U7", "LP5907-3.3", "LP5907MFX-3.3/NOPB", FP["SOT235"], 368.3, 299.72, {
    "1": "VSYS", "3": "LDO_EN", "2": "GND", "5": "+3V3D", "4": None},
    mpn="LP5907MFX-3.3/NOPB", lcsc="C80670", note="+3V3D: nRF5340, codec IOVDD; +3V3A through FB3. Alt TPS7A2033PDBVR / RT9080-33")
add("U9", "LP5907-3.3", "LP5907MFX-3.3/NOPB", FP["SOT235"], 490.22, 299.72, {
    "1": "VBUS", "3": "VBUS", "2": "GND", "5": "+3V3U", "4": None},
    mpn="LP5907MFX-3.3/NOPB", lcsc="C80670", note="+3V3U: CH340C only (USB-powered)")
add("J3", "Battery_JST_PH2", "BATTERY 1S Li-ion", FP["JST2"], 563.88, 299.72, {"1": "VBAT", "2": "GND"},
    mpn="XYECONN XY-S2B-PH-SM4-TB (JST S2B-PH-SM4-TB clone)", lcsc="C54582899", note="Use a protected cell. Check pack polarity - JST-PH packs are not standardized")
add("BT1", "Battery_18650_Holder", "18650 holder", FP["BH18650"], 530.86, 299.72, {"1": "VBAT", "2": "GND"},
    mpn="MPD BH-18650-PC", lcsc="C5339083",
    note="On the back of the board, cell under the PCB. Use a protected button-top 18650, 65-68 mm long (MPD's limit; many protected cells are 69-70 mm and won't fit). In parallel with J3 / TP4-TP5: fit only one battery")
add("SW1", "SW_SPDT", "POWER", FP["SLIDE"], 187.96, 375.92, {"1": "VSYS", "2": "LDO_EN", "3": None},
    mpn="C&K PCM12SMTR", lcsc="C221841", note="Turns the 3.3V LDOs off; charging still works when off")

# --- headphone amp (OPA1622) and its +-5 V rail (TPS65135)
add("U10", "OPA1622", "OPA1622IDRCR", FP["DRC"], 396.24, 264.16, {   # in the HEADSET AMP block
    "1": "GND", "10": "AMP_INL", "5": "GND", "6": "AMP_INR", "8": "AMP_EN",
    "2": "+5VA", "9": "AMP_L", "7": "AMP_R", "3": "GND", "4": "-5VA", "11": "-5VA"},
    mpn="OPA1622IDRCR", lcsc="C2876559",
    note="Headset driver, inverting gain -2.7, DC-coupled out. EN referenced to its GND pin; AMP_EN (P0.18) high = on, R40 holds it off at reset. EP to V-")
add("U11", "TPS65135", "TPS65135RTER", FP["RTE"], 513.08, 350.52, {
    "1": "VSYS", "8": "LDO_EN", "4": "VAUX", "7": "AMP_FB", "6": "AMP_FBG", "5": "GND", "11": "GND", "12": "GND", "17": "GND",
    "15": "AMP_SW1", "16": "AMP_SW1", "13": "AMP_SW2", "14": "AMP_SW2", "9": "+5VA", "10": "+5VA", "2": "-5VA", "3": "-5VA"},
    mpn="TPS65135RTER", lcsc="C57950",
    note="Single-inductor +-5 V for the OPA1622, 80 mA per rail. On with SW1 (LDO_EN). VPOS = 1.24*(1+R37/R38), VNEG = -1.24*R39/R38")

# --- debug connectors
add("J4", "TC2030_SWD", "SWD Tag-Connect", FP["TC2030"], 198.12, 190.5, {
    "1": "+3V3D", "2": "SWDIO", "3": "nRESET", "4": "SWCLK", "5": "GND", "6": None},
    mpn="Tag-Connect TC2030-CTX-NL (cable, no part on board)", note="Footprint only - not on BOM")
add("J5", "Cortex_SWD_10", "SWD 10-pin 1.27mm", FP["SWD10"], 198.12, 236.22, {
    "1": "+3V3D", "2": "SWDIO", "3": "GND", "4": "SWCLK", "5": "GND", "6": None, "7": None, "8": None,
    "9": "GND", "10": "nRESET"},
    mpn="Samtec FTSH-105-01-L-DV-K", lcsc="C5155080", note="Plugs straight into nRF5340 DK 'Debug out' / J-Link 10-pin cable")

# --- PDM digital-mic breakout (nRF5340 PDM on the spare P0.05 / P0.02), for testing digital MEMS mics.
# Defined here, after the design-data split, so the test hub (which execs the code above it) is unaffected.
def_ic("PDM_Mic_Header", width=12.7, refp="J", left=[("1", "3V3", pa), ("2", "GND", pa), ("3", "CLK", pa), ("4", "DATA", pa)], right=[])
add("J6", "PDM_Mic_Header", "PDM MIC", FP["HDR4"], 198.12, 274.32, {
    "1": "+3V3D", "2": "GND", "3": "PDM_CLK", "4": "PDM_DATA"},
    mpn="XFCN PZ254V-11-04P", lcsc="C492403",
    note="nRF5340 PDM: CLK = P0.05 (via R41), DATA = P0.02 (NFC pin: set UICR NFCPINS to GPIO). One mic: tie its L/R select to GND or 3V3; two mics share CLK and DATA, one select to each")

R0603 = "0603 1% thick film"
groups = [
  ("MCU SUPPORT  (decoupling, 32k xtal, I2C pull-ups, VBAT sense, UART)", 132.08, 38.1, 8, [
    ("C1", "C", "10uF", "C0805", "+3V3D", "GND", "0805 X5R 10V", "C15850", "Module VDD bulk"),
    ("C2", "C", "100nF", "C0603", "+3V3D", "GND", "0603 X7R", "C14663", "Module VDD/VDDH"),
    ("L1", "L", "10uH", "L0603", "DCC", "DECR", "Murata LQM18DN100M70L 10uH 300mA 0603", "C713281", "DC/DC main, Raytac ref 8.1.2"),
    ("C3", "C", "1uF", "C0603", "DECR", "GND", "0603 X5R 50V", "C15849", "DC/DC main, Raytac ref 8.1.2 (C27)"),
    ("L2", "L", "10uH", "L0603", "DCCD", "DECD", "Murata LQM18DN100M70L 10uH 300mA 0603", "C713281", "DC/DC digital, Raytac ref 8.1.2"),
    ("C4", "C", "1uF", "C0603", "DECD", "GND", "0603 X5R 50V", "C15849", "DC/DC digital, Raytac ref 8.1.2 (C26)"),
    ("Y1", "Crystal", "32.768kHz", "XTAL", "XL1", "XL2", "TXC 9H03200033 32.768kHz 9pF 20ppm", "C409342", "9pF to match nRF5340 internal load caps (max 9pF); was 12.5pF C32346"),
    ("R1", "R", "4.7k", "R0603", "+3V3D", "I2C_SDA", R0603, "C23162", "I2C pull-up"),
    ("R2", "R", "4.7k", "R0603", "+3V3D", "I2C_SCL", R0603, "C23162", "I2C pull-up"),
    ("R3", "R", "1M", "R0603", "VBAT", "VBAT_SENSE", R0603, "C22935", "VBAT/2 to AIN0"),
    ("R4", "R", "1M", "R0603", "VBAT_SENSE", "GND", R0603, "C22935", "VBAT/2 to AIN0"),
    ("C7", "C", "100nF", "C0603", "VBAT_SENSE", "GND", "0603 X7R", "C14663", "SAADC charge reservoir"),
    ("R5", "R", "1k", "R0603", "UART_TX", "CH_RXD", R0603, "C21190", "Limits back-power when USB unplugged"),
    ("R6", "R", "1k", "R0603", "CH_TXD", "UART_RX", R0603, "C21190", "Limits back-power when USB unplugged"),
    ("R41", "R", "33", "R0603", "PDM_CLK_MCU", "PDM_CLK", R0603, "C23140", "PDM clock series R, near U1 (goes off-board on J6)"),
  ]),
  ("USER I/O  (buttons to GND, internal pull-ups; LEDs)", 15.24, 200.66, 7, [
    ("SW2", "Button", "PTT", "BTN", "BTN_PTT", "GND", "E-Switch TL3342F260QG", "C2886894", "Push-to-talk"),
    ("SW3", "Button", "BOOT", "BTN", "BTN_BOOT", "GND", "E-Switch TL3342F260QG", "C2886894", "Hold at reset = MCUboot serial recovery"),
    ("SW4", "Button", "VOL+", "BTN", "BTN_VOLUP", "GND", "E-Switch TL3342F260QG", "C2886894", ""),
    ("SW5", "Button", "VOL-", "BTN", "BTN_VOLDN", "GND", "E-Switch TL3342F260QG", "C2886894", ""),
    ("SW6", "Button", "RESET", "BTN", "nRESET", "GND", "E-Switch TL3342F260QG", "C2886894", ""),
    ("R7", "R", "1k", "R0603", "LED_STAT", "LED1_A", R0603, "C21190", ""),
    ("D1", "LED", "GREEN", "LED", "LED1_A", "GND", "KENTO KT-0603YG 0603 yellow-green LED (Vf 2.0-2.2V)", "C2289", "Status. Low-Vf green: ~1.2 mA from 3.3V through 1k"),
    ("R8", "R", "1k", "R0603", "LED_LINK", "LED2_A", R0603, "C21190", ""),
    ("D2", "LED", "AMBER", "LED", "LED2_A", "GND", "KENTO KT-0603Y 0603 yellow LED", "C2287", "Radio link"),
    ("R9", "R", "2.2k", "R0603", "VBUS", "LED3_A", R0603, "C4190", ""),
    ("D3", "LED", "RED", "LED", "LED3_A", "CHG_n", "0603 red LED", "C2286", "Charging (hardware, works with MCU off)"),
  ]),
  ("TEST + BATTERY PADS  (TP4/TP5/TP14 = THT wire pads)", 15.24, 355.6, 8, [
    ("TP1", "TestPoint", "VSYS", "TP", "VSYS", None, "", "", ""),
    ("TP2", "TestPoint", "+3V3D", "TP", "+3V3D", None, "", "", ""),
    ("TP3", "TestPoint", "+3V3A", "TP", "+3V3A", None, "", "", ""),
    ("TP4", "TestPoint", "BAT+", "TPTH", "VBAT", None, "", "", "Battery + wire pad"),
    ("TP5", "TestPoint", "BAT-", "TPTH", "GND", None, "", "", "Battery - wire pad"),
    ("TP14", "TestPoint", "NTC", "TPTH", "TS", None, "", "", "Pack thermistor (cut JP2)"),
    ("TP8", "TestPoint", "P0.03", "TP", "TP_NFC2", None, "", "", "Spare (NFC pins: set UICR to use as GPIO)"),
    ("TP10", "TestPoint", "PTT_EXT", "TP", "BTN_PTT", None, "", "", "External PTT switch to GND"),
    ("TP11", "TestPoint", "TX", "TP", "UART_TX", None, "", "", "Console TX (nRF out)"),
    ("TP12", "TestPoint", "RX", "TP", "UART_RX", None, "", "", "Console RX (nRF in)"),
    ("TP13", "TestPoint", "GND", "TP", "GND", None, "", "", ""),
  ]),
  ("CODEC SUPPLY / I2S  (33R at driving end)", 363.22, 38.1, 9, [
    ("C8", "C", "100nF", "C0603", "+3V3D", "GND", "0603 X7R", "C14663", "IOVDD pin 6"),
    ("C9", "C", "100nF", "C0603", "+3V3A", "GND", "0603 X7R", "C14663", "LDOIN pin 26"),
    ("C10", "C", "10uF", "C0805", "+3V3A", "GND", "0805 X5R 10V", "C15850", "LDOIN pin 26"),
    ("C11", "C", "1uF", "C0603", "AVDD", "GND", "0603 X5R 50V", "C15849", "AVDD pin 24"),
    ("C12", "C", "100nF", "C0603", "AVDD", "GND", "0603 X7R", "C14663", "AVDD pin 24"),
    ("C13", "C", "1uF", "C0603", "DVDD", "GND", "0603 X5R 50V", "C15849", "DVDD pin 29"),
    ("C14", "C", "100nF", "C0603", "DVDD", "GND", "0603 X7R", "C14663", "DVDD pin 29"),
    ("C15", "C", "10uF", "C0805", "REF", "GND", "0805 X5R 10V", "C15850", "REF pin 18"),
    ("C16", "C", "100nF", "C0603", "UNUSED_IN", "GND", "0603 X7R", "C14663", "Unused IN1_R/IN2_L"),
    ("R10", "R", "100k", "R0603", "CODEC_nRST", "GND", R0603, "C25803", "Codec held in reset until FW ready"),
    ("R11", "R", "33", "R0603", "MCU_MCK", "MCLK", R0603, "C23140", "Near U1"),
    ("R12", "R", "33", "R0603", "MCU_SCK", "BCLK", R0603, "C23140", "Near U1"),
    ("R13", "R", "33", "R0603", "MCU_LRCK", "WCLK", R0603, "C23140", "Near U1"),
    ("R14", "R", "33", "R0603", "MCU_SDOUT", "DIN", R0603, "C23140", "Near U1"),
    ("R15", "R", "33", "R0603", "DOUT", "MCU_SDIN", R0603, "C23140", "Near U2"),
  ]),
  ("HEADSET AMP  (U10 OPA1622, G = -2.7, DC coupled)", 363.22, 190.5, 7, [
    ("C17", "C", "1uF", "C0603", "LOL", "AMP_CL", "0603 X5R 50V", "C15849", "Input coupling, 16 Hz with R18"),
    ("R18", "R", "10k", "R0603", "AMP_CL", "AMP_INL", R0603, "C25804", "Rin L"),
    ("R35", "R", "27k", "R0603", "AMP_INL", "AMP_L", R0603, "C22967", "Rf L"),
    ("C18", "C", "1uF", "C0603", "LOR", "AMP_CR", "0603 X5R 50V", "C15849", "Input coupling, 16 Hz with R19"),
    ("R19", "R", "10k", "R0603", "AMP_CR", "AMP_INR", R0603, "C25804", "Rin R"),
    ("R36", "R", "27k", "R0603", "AMP_INR", "AMP_R", R0603, "C22967", "Rf R"),
    ("R40", "R", "100k", "R0603", "AMP_EN", "GND", R0603, "C25803", "Amp off until firmware drives P0.18 high"),
    ("R16", "R", "2.2", "R0603", "AMP_L", "HS_L", R0603, "C22939", "Output isolation"),
    ("R17", "R", "2.2", "R0603", "AMP_R", "HS_R", R0603, "C22939", "Output isolation"),
    ("D4", "TVS_Bidir", "ESD 5V", "TVS", "HS_L", "GND", "Nexperia PESD5V0S1BB,115 bidir ESD, SOD-523", "C97640", "At jack"),
    ("D5", "TVS_Bidir", "ESD 5V", "TVS", "HS_R", "GND", "Nexperia PESD5V0S1BB,115 bidir ESD, SOD-523", "C97640", "At jack"),
    ("C49", "C", "100nF", "C0603", "+5VA", "GND", "0603 X7R", "C14663", "U10 V+ pin 2"),
    ("C50", "C", "100nF", "C0603", "-5VA", "GND", "0603 X7R", "C14663", "U10 V- pin 4"),
  ]),
  ("MIC PREAMP  (G = 1+2*R22/Rg: 26 dB, JP1 bridged = 40 dB)", 469.9, 190.5, 9, [
    ("FB1", "FB", "600R", "L0603", "MIC_P_J", "MIC_P_F", "Murata BLM18KG601SN1D 600R@100MHz", "C85833", "RF filter"),
    ("FB2", "FB", "600R", "L0603", "MIC_N_J", "MIC_N_F", "Murata BLM18KG601SN1D 600R@100MHz", "C85833", "RF filter"),
    ("D6", "TVS_Bidir", "ESD 5V", "TVS", "MIC_P_J", "GND", "Nexperia PESD5V0S1BB,115 bidir ESD, SOD-523", "C97640", "At jack"),
    ("D7", "TVS_Bidir", "ESD 5V", "TVS", "MIC_N_J", "GND", "Nexperia PESD5V0S1BB,115 bidir ESD, SOD-523", "C97640", "At jack"),
    ("C19", "C", "100pF", "C0603", "MIC_P_F", "GND", "0603 C0G", "C14858", "RF to GND"),
    ("C20", "C", "100pF", "C0603", "MIC_N_F", "GND", "0603 C0G", "C14858", "RF to GND"),
    ("C21", "C", "470pF", "C0603", "MIC_P_F", "MIC_N_F", "0603 C0G", "C106211", "Differential RF"),
    ("C22", "C", "4.7uF", "C0805", "MIC_P_F", "MIC_P_IN", "0805 X5R 25V (film better)", "C1779", "Input coupling"),
    ("C23", "C", "4.7uF", "C0805", "MIC_N_F", "MIC_N_IN", "0805 X5R 25V (film better)", "C1779", "Input coupling"),
    ("R20", "R", "22k", "R0603", "MIC_P_IN", "VCM", R0603, "C31850", "Input bias"),
    ("R21", "R", "22k", "R0603", "MIC_N_IN", "VCM", R0603, "C31850", "Input bias"),
    ("R22", "R", "10k", "R0603", "PRE_P", "PRE_FB_A", R0603, "C25804", "Rf A"),
    ("R23", "R", "10k", "R0603", "PRE_N", "PRE_FB_B", R0603, "C25804", "Rf B"),
    ("C24", "C", "100pF", "C0603", "PRE_P", "PRE_FB_A", "0603 C0G", "C14858", "Rolloff ~160 kHz"),
    ("C25", "C", "100pF", "C0603", "PRE_N", "PRE_FB_B", "0603 C0G", "C14858", "Rolloff ~160 kHz"),
    ("R24", "R", "1k", "R0603", "PRE_FB_A", "RG_MID", R0603, "C21190", "Rg (26 dB)"),
    ("R25", "R", "249", "R0603", "PRE_FB_A", "RG_HI", R0603, "C22919", "Parallel Rg for 40 dB"),
    ("JP1", "SolderJumper", "GAIN_40dB", "SJ_O", "RG_HI", "RG_MID", "solder jumper, open", "", "Bridge for +40 dB"),
    ("C26", "C", "22uF", "C0805", "RG_MID", "PRE_FB_B", "0805 X5R 10V", "C45783", "DC gain = 1"),
    ("R26", "R", "10k", "R0603", "+3V3A", "VCM", R0603, "C25804", "Mid-rail bias"),
    ("R27", "R", "10k", "R0603", "VCM", "GND", R0603, "C25804", "Mid-rail bias"),
    ("C27", "C", "10uF", "C0805", "VCM", "GND", "0805 X5R 10V", "C15850", "Bias filter"),
    ("C28", "C", "100nF", "C0603", "+3V3A", "GND", "0603 X7R", "C14663", "U3 V+"),
    ("C29", "C", "1uF", "C0603", "+3V3A", "GND", "0603 X5R 50V", "C15849", "U3 V+"),
    ("C30", "C", "1uF", "C0603", "PRE_P", "CODEC_IN1L", "0603 X5R 50V", "C15849", "To MICPGA-L (+)"),
    ("C31", "C", "1uF", "C0603", "PRE_N", "CODEC_IN2R", "0603 X5R 50V", "C15849", "To MICPGA-L (-)"),
    ("C32", "C", "1uF", "C0603", "MIC_P_F", "CODEC_IN3L", "0603 X5R 50V", "C15849", "DNP - fit to test mic straight into codec", True),
    ("C33", "C", "1uF", "C0603", "MIC_N_F", "CODEC_IN3R", "0603 X5R 50V", "C15849", "DNP - fit to test mic straight into codec", True),
  ]),
  ("+-5 V FOR THE AMP  (TPS65135 U11, set by R37-R39)", 378.46, 360.68, 9, [
    ("L3", "L", "2.2uH", "L2016", "AMP_SW1", "AMP_SW2", "Murata DFE201612P-2R2M=P2 2.2uH 2.1A", "C79317", "TPS65135 inductor (datasheet: 2.2uH, Isat >= 1A)"),
    ("C45", "C", "10uF", "C0805", "VSYS", "GND", "0805 X5R 10V", "C15850", "U11 VIN"),
    ("C46", "C", "100nF", "C0603", "VAUX", "GND", "0603 X7R", "C14663", "U11 VAUX (required for stability)"),
    ("C47", "C", "10uF", "C0805", "+5VA", "GND", "0805 X5R 10V", "C15850", "U11 OUTP"),
    ("C48", "C", "10uF", "C0805", "-5VA", "GND", "0805 X5R 10V", "C15850", "U11 OUTN"),
    ("R37", "R", "300k", "R0603", "+5VA", "AMP_FB", R0603, "C23024", "VPOS = +4.96 V"),
    ("R38", "R", "100k", "R0603", "AMP_FB", "AMP_FBG", R0603, "C25803", "12 uA divider"),
    ("R39", "R", "402k", "R0603", "AMP_FBG", "-5VA", R0603, "C23048", "VNEG = -4.98 V"),
  ]),
  ("POWER  (USB-C -> BQ24072 -> VSYS -> LP5907 3.3V; ICHG = 890/RISET)", 228.6, 350.52, 11, [
    ("R32", "R", "5.1k", "R0603", "CC1", "GND", R0603, "C23186", "USB-C sink"),
    ("R33", "R", "5.1k", "R0603", "CC2", "GND", R0603, "C23186", "USB-C sink"),
    ("C34", "C", "4.7uF", "C0805", "VBUS", "GND", "0805 X5R 25V", "C1779", "U6 IN"),
    ("C35", "C", "10uF", "C0805", "VSYS", "GND", "0805 X5R 10V", "C15850", "U6 OUT"),
    ("C36", "C", "10uF", "C0805", "VBAT", "GND", "0805 X5R 10V", "C15850", "U6 BAT"),
    ("R28", "R", "1.8k", "R0603", "ISET", "GND", R0603, "C4177", "Charge current ~500 mA - set to ~0.5C of your cell"),
    ("R29", "R", "1.5k", "R0603", "ILIM", "GND", R0603, "C22843", "Only used if EN2=H"),
    ("R30", "R", "10k", "R0603", "VBUS", "CHG_EN1", R0603, "C25804", "EN1=H: 500 mA USB mode"),
    ("R31", "R", "10k", "R0603", "TS", "NTC_JP", R0603, "C25804", "Stands in for pack NTC"),
    ("JP2", "SolderJumper", "NO_NTC", "SJ_B", "NTC_JP", "GND", "solder jumper, bridged", "", "Cut if pack NTC wired to TP14"),
    ("R34", "R", "100k", "R0603", "LDO_EN", "GND", R0603, "C25803", "LDOs off when SW1 open"),
    ("C37", "C", "1uF", "C0603", "VSYS", "GND", "0603 X5R 50V", "C15849", "U7 IN"),
    ("C38", "C", "1uF", "C0603", "+3V3D", "GND", "0603 X5R 50V", "C15849", "U7 OUT"),
    ("FB3", "FB", "600R", "L0603", "+3V3D", "+3V3A", "Murata BLM18KG601SN1D 600R@100MHz", "C85833", "Splits +3V3A (codec analog, preamp) off +3V3D"),
    ("C41", "C", "1uF", "C0603", "VBUS", "GND", "0603 X5R 50V", "C15849", "U9 IN"),
    ("C42", "C", "1uF", "C0603", "+3V3U", "GND", "0603 X5R 50V", "C15849", "U9 OUT"),
    ("C43", "C", "100nF", "C0603", "+3V3U", "GND", "0603 X7R", "C14663", "U5 VCC"),
    ("C44", "C", "100nF", "C0603", "+3V3U", "GND", "0603 X7R", "C14663", "U5 V3"),
  ]),
]
TITLES = []
for title, gx, gy, ncol, items in groups:
    TITLES.append((title, gx - 5.08, gy - 15.24))
    for i, it in enumerate(items):
        ref, sym, val, fpk, top, bot, mpn, lcsc, note = it[:9]
        dnp = len(it) > 9 and it[9]
        col, row = i % ncol, i // ncol
        if sym == "TestPoint":
            nets = {"1": top}
        else:
            t, b = TWO[sym]
            nets = {t: top, b: bot}
        add(ref, sym, val, FP[fpk], gx + col * 12.7, gy + row * 38.1, nets, mpn, lcsc, note, dnp)

# ---------------------------------------------------------------- emit schematic
items, pwr_n = [], [0]
def label(net, x, y, ang):
    just = {0: "left bottom", 180: "right bottom", 90: "left bottom", 270: "right bottom"}[ang]
    items.append(f'(label "{net}" (at {x:.2f} {y:.2f} {ang}) (fields_autoplaced) {fnt(justify=just)} (uuid {U()}))')
def wire(x1, y1, x2, y2):
    items.append(f'(wire (pts (xy {x1:.2f} {y1:.2f}) (xy {x2:.2f} {y2:.2f})) (stroke (width 0) (type default)) (uuid {U()}))')
def inst(lib, ref, x, y, props_extra, pins, dnp=False, bom=True):
    items.append(f'(symbol (lib_id "{LIBN}:{lib}") (at {x:.2f} {y:.2f} 0) (unit 1) (in_bom {"yes" if bom else "no"}) (on_board yes) (dnp {"yes" if dnp else "no"}) (uuid {U()})\n  '
                 + "\n  ".join(props_extra) + "\n  " + " ".join(f'(pin "{n}" (uuid {U()}))' for n in pins) +
                 f'\n  (instances (project "{PROJ}" (path "/{ROOT}" (reference "{ref}") (unit 1)))))')
def power(net, x, y):
    pwr_n[0] += 1
    ref = f"#PWR{pwr_n[0]:03d}"
    vy = y - 2.54 if net in UP else y + 3.81
    inst(net, ref, x, y, [prop("Reference", ref, x, y + 5.08, True), prop("Value", net, x, vy),
                          prop("Footprint", "", x, y, True), prop("Datasheet", "", x, y, True)], ["1"], bom=False)
def flag(x, y):
    pwr_n[0] += 1
    ref = f"#FLG{pwr_n[0]:03d}"
    inst("PWR_FLAG", ref, x, y, [prop("Reference", ref, x, y + 2.54, True), prop("Value", "PWR_FLAG", x, y - 3.81),
                                 prop("Footprint", "", x, y, True), prop("Datasheet", "", x, y, True)], ["1"], bom=False)
def noconn(x, y): items.append(f'(no_connect (at {x:.2f} {y:.2f}) (uuid {U()}))')

SMALL = set(TWO) | {"TestPoint"}
for p in PARTS:
    sym, X, Y = p["sym"], p["x"], p["y"]
    pm = SYMPINS[sym]
    small = sym in SMALL
    if small:
        rp, vp = (X + 2.54, Y - 1.27), (X + 2.54, Y + 1.27)
    else:
        ys = [v[1] for v in pm.values()]
        rp, vp = (X, Y - (max(ys) + 2 * G) - 1.27), (X, Y - (min(ys) - 2 * G) + 1.27)
    tp_fp_only = p["ref"].startswith("TP") or p["ref"] == "J4" or p["ref"].startswith("JP")
    inst(sym, p["ref"], X, Y, [prop("Reference", p["ref"], *rp, justify="left" if small else None),
                               prop("Value", p["value"], *vp, justify="left" if small else None),
                               prop("Footprint", p["fp"], X, Y, True), prop("Datasheet", "", X, Y, True),
                               prop("MPN", p["mpn"], X, Y, True), prop("LCSC", p["lcsc"], X, Y, True)],
         list(pm), dnp=p["dnp"], bom=not tp_fp_only)
    side_pw = {}
    for num, (px, py, side) in pm.items():
        sx, sy = X + px, Y - py
        net = p["nets"].get(num)
        if net is None:
            noconn(sx, sy); continue
        if net in POWER:
            if side == "T":
                if net in UP: power(net, sx, sy)
                else: wire(sx, sy, sx, sy - 2.54); power(net, sx, sy - 2.54)
            elif side == "B":
                if net in DOWN: power(net, sx, sy)
                else: wire(sx, sy, sx, sy + 2.54); power(net, sx, sy + 2.54)
            else:
                side_pw.setdefault((side, net), []).append((sx, sy))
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
            if len(run) > 1:
                for a, b in zip(run, run[1:]): wire(bx, a[1], bx, b[1])
                for (qx, qy) in run[1:-1]: items.append(f'(junction (at {bx:.2f} {qy:.2f}) (diameter 0) (color 0 0 0 0) (uuid {U()}))')
            if net in UP: power(net, bx, run[0][1])
            else: power(net, bx, run[-1][1])

# PWR_FLAGs on nets fed only through connectors
for i, net in enumerate(["VBUS", "VBAT", "GND", "+3V3A"]):
    x, y = 25.4 + i * 10.16, 22.86
    flag(x, y)
    if net == "GND": wire(x, y, x, y + 2.54); power(net, x, y + 2.54)
    else: wire(x, y, x, y + 5.08); power(net, x, y + 5.08)

texts = [(t, x, y, 2.0) for t, x, y in TITLES]
texts += [
    ("MCU  U1  Raytac MDBT53V-1M (nRF5340). VDD = VDDH = +3V3D (normal-voltage mode).", 25.4, 165.1, 1.6),
    ("DC/DC parts L1/L2 fitted (ref 8.1.2); DCCH open. I2S: P0.12 MCK, P0.11 SCK, P0.10 LRCK, P0.09 SDOUT, P0.08 SDIN.", 25.4, 169.42, 1.6),
    ("I2C: P1.02 SDA, P1.03 SCL (codec addr 0x18). UART: P0.25 TX, P0.26 RX.", 25.4, 173.74, 1.6),
    ("CODEC  U2  TLV320AIC3204: IOVDD = +3V3D, LDOIN = +3V3A, internal AVDD/DVDD LDOs. LOL/LOR -> OPA1622 U10; HPL/HPR unused.", 297.18, 160.02, 1.6),
    ("Mic on MICPGA-L: IN1_L(+) / IN2_R(-). IN3_L/IN3_R = direct-mic option (C32/C33).", 297.18, 164.34, 1.6),
    ("Sidetone: AIC3204 analog bypass (~0 ms) or MCU path (~3-4 ms).", 297.18, 168.66, 1.6),
    ("PREAMP U3 + HEADSET J1 (TRAPC5MX): 1 MIC+ 2 MIC- 3 GND 4 L 5 R (same as intercom)", 444.5, 63.5, 1.6),
    ("PROGRAMMING: J4 Tag-Connect TC2030-NL", 215.9, 185.42, 1.4),
    ("or J5 10-pin Cortex SWD (nRF5340 DK", 215.9, 189.23, 1.4),
    ("Debug-out / J-Link). After MCUboot is on:", 215.9, 193.04, 1.4),
    ("USB-C -> CH340C serial, hold BOOT +", 215.9, 196.85, 1.4),
    ("tap RESET, flash with mcumgr.", 215.9, 200.66, 1.4),
    ("USB-C: power + CH340C serial only (MDBT53V has no USB pins). 5.1k CC = 5V sink.", 15.24, 262.89, 1.6),
    ("SW1 switches only the 3.3V LDOs;", 172.72, 351.79, 1.4), ("charging still works when off.", 172.72, 355.6, 1.4),
]
for t, x, y, s in texts:
    items.append(f'(text "{t}" (at {x:.2f} {y:.2f} 0) (effects (font (size {s} {s}) bold) (justify left bottom)) (uuid {U()}))')

sch = (f'(kicad_sch (version 20230121) (generator eeschema)\n(uuid {ROOT})\n(paper "A2")\n'
       f'(title_block (title "Wireless Headset Adapter - nRF5340 + AIC3204") (date "2026-12-13") (rev "0.1") (company "") '
       f'(comment 1 "1 analog headset -> 2.4 GHz link. USB-C charge, battery pads.") '
       f'(comment 2 "MDBT53V footprint drawn from Raytac spec Ver.D"))\n'
       f'(lib_symbols\n' + "\n".join(LIB.values()) + '\n)\n' + "\n".join(items) +
       f'\n(sheet_instances (path "/" (page "1")))\n)\n')
open(f"{OUT}/{PROJ}.kicad_sch", "w").write(sch)

# standalone symbol library (same symbols, unprefixed names)
symlib = "(kicad_symbol_lib (version 20220914) (generator wha_gen)\n" + "\n".join(
    s.replace(f'(symbol "{LIBN}:', '(symbol "', 1) for s in LIB.values()) + "\n)\n"
open(f"{OUT}/lib/{LIBN}.kicad_sym", "w").write(symlib)
open(f"{OUT}/sym-lib-table", "w").write(f'(sym_lib_table\n  (lib (name "{LIBN}")(type "KiCad")(uri "${{KIPRJMOD}}/lib/{LIBN}.kicad_sym")(options "")(descr "Adapter symbols"))\n)\n')
open(f"{OUT}/fp-lib-table", "w").write('(fp_lib_table\n  (lib (name "adapter")(type "KiCad")(uri "${KIPRJMOD}/lib/adapter.pretty")(options "")(descr "Adapter footprints"))\n)\n')
# only a stub when missing: pcb.py and route.py keep the board rules and net classes in this file
if not os.path.exists(f"{OUT}/{PROJ}.kicad_pro"):
    open(f"{OUT}/{PROJ}.kicad_pro", "w").write(json.dumps({"meta": {"filename": f"{PROJ}.kicad_pro", "version": 1}}, indent=2))

# ---------------------------------------------------------------- BOMs
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sourcing
# Assembly split (owner's choice for Rev 0.1): JLC places only Basic library parts; the owner hand-solders
# everything else (Extended parts, the TRAPC5MX jack), buying those from DigiKey/Mouser/Newark or LCSC.
def by_jlc(lcsc): return bool(lcsc) and sourcing.JLC.get(lcsc, ("",))[0] == "Basic"
def jlc(lcsc):
    if not lcsc: return ("", "")
    st, qty = sourcing.JLC.get(lcsc, ("unchecked", None))
    return (st, "unknown" if qty is None else qty)
def refkey(r):
    m = re.match(r"([A-Z]+)(\d+)", r); return (m.group(1), int(m.group(2)))
grp = defaultdict(list)
for p in PARTS:
    grp[(p["value"], p["fp"], p["mpn"], p["lcsc"], p["dnp"])].append(p["ref"])
rows = sorted(grp.items(), key=lambda kv: refkey(sorted(kv[1], key=refkey)[0]))
os.makedirs(f"{OUT}/fab", exist_ok=True)
def no_part(refs): return refs[0].startswith(("JP", "TP")) or refs == ["J4"]
# JLC assembly BOMs, two options (fab.py writes the matching CPL for each):
#   basic: Basic library parts only; everything else is hand-soldered (the Rev 0.1 plan)
#   all:   every fitted part with an LCSC number. Each Extended part adds JLC's setup fee, out-of-stock ones need JLC
#          global sourcing or your own parts, and J1 (no LCSC part) is still hand-soldered.
for name, pick in (("basic", by_jlc), ("all", bool)):
    with open(f"{OUT}/fab/{PROJ}_BOM_JLC_{name}.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "JLC Library", "JLC Stock"])
        for (val, fp, mpn, lcsc, dnp), refs in rows:
            if dnp or no_part(refs) or not pick(lcsc): continue
            st, qty = jlc(lcsc)
            w.writerow([val, ",".join(sorted(refs, key=refkey)), fp.split(":")[1], lcsc, st, qty])
def global_mpn(mpn, lcsc):
    if lcsc: return sourcing.LCSC[lcsc][2:]
    return sourcing.NO_LCSC.get(mpn, ("", ""))
with open(f"{OUT}/fab/{PROJ}_BOM_full.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["Qty", "Designator", "Value", "Description / MPN", "Footprint", "LCSC", "LCSC MPN",
                                   "Manufacturer", "MPN (DigiKey/Mouser/Newark)", "JLC Library", "JLC Stock", "Assembly", "Fit", "Note"])
    for (val, fp, mpn, lcsc, dnp), refs in rows:
        notes = sorted({p["note"] for p in PARTS if p["ref"] in refs and p["note"]})
        if no_part(refs): lc = "no part"
        elif lcsc: lc = lcsc
        elif mpn in sourcing.NO_LCSC: lc = "not at LCSC"
        else: lc = "-" if dnp else "choose"
        mfr, gm = global_mpn(mpn, lcsc) if not no_part(refs) else ("", "")
        w.writerow([len(refs), ",".join(sorted(refs, key=refkey)), val, mpn, fp.split(":")[1], lc,
                    sourcing.LCSC[lcsc][1] if lcsc else "", mfr, gm, *jlc(lcsc), "" if no_part(refs) or dnp else ("JLC" if by_jlc(lcsc) else "hand"),
                    "DNP" if dnp else "fit", "; ".join(notes)])
# Distributor upload BOMs: the hand-solder parts only (JLC supplies the Basic ones); quantity is per board.
DIST_FMT = {
    "DigiKey": ("digikey", ["Digi-Key Part Number", "Manufacturer", "Manufacturer Part Number", "Quantity", "Customer Reference", "Note"]),
    "Mouser":  ("mouser",  ["Mouser Part Number", "Manufacturer", "Manufacturer Part Number", "Quantity", "Customer Part Number", "Note"]),
    "Newark":  ("newark",  ["Newark Part Number", "Manufacturer", "Manufacturer Part Number", "Quantity", "Line Note", "Note"]),
}
for dist, (key, hdr) in DIST_FMT.items():
    with open(f"{OUT}/fab/{PROJ}_BOM_{dist}.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(hdr)
        merged = {}
        for (val, fp, mpn, lcsc, dnp), refs in rows:
            if dnp or no_part(refs) or by_jlc(lcsc): continue
            mfr, gm = global_mpn(mpn, lcsc)
            assert gm, f"no MPN for {refs}"
            m = merged.setdefault(gm, dict(mfr=mfr, refs=[], lcsc=lcsc))
            m["refs"] += refs
        for gm, m in merged.items():
            note = "Not stocked here - buy from LCSC " + m["lcsc"] if gm in sourcing.LCSC_ONLY else ""
            w.writerow([sourcing.DIST.get(gm, {}).get(key, ""), m["mfr"], gm, len(m["refs"]),
                        ",".join(sorted(m["refs"], key=refkey)), note])
# LCSC order BOM: every fitted part that has an LCSC number, one line per LCSC number, quantity per board. LCSC's BOM
# tool (lcsc.com/bom) needs Quantity plus one of LCSC Part Number / Mfr.# / Description; its "Quantity Multiple"
# box scales it to N boards. J1 (TRAPC5MX) isn't sold by LCSC: it is on the DigiKey/Mouser/Newark BOMs.
lcsc_lines = {}
for (val, fp, mpn, lcsc, dnp), refs in rows:
    if dnp or no_part(refs) or not lcsc: continue
    lcsc = sourcing.LCSC_ORDER_SUB.get(lcsc, lcsc)   # LCSC out of a part JLC still stocks
    m = lcsc_lines.setdefault(lcsc, dict(refs=[], desc=set(), fp=fp.split(":")[1]))
    m["refs"] += refs
    # R and C: value and size only (the schematic text gives the minimum spec, not the stocked part's)
    size = re.search(r"_(\d{4})_", fp)
    m["desc"].add(f"{val} {size.group(1)}" if refs[0][0] in "RC" and size else mpn)
with open(f"{OUT}/fab/{PROJ}_BOM_LCSC.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Quantity", "LCSC Part Number", "Manufacturer", "Manufacture Part Number", "Description", "Package",
                "Designator"])
    for lcsc, m in sorted(lcsc_lines.items(), key=lambda kv: refkey(min(kv[1]["refs"], key=refkey))):
        lmfr, lmpn = sourcing.LCSC[lcsc][:2]
        w.writerow([len(m["refs"]), lcsc, lmfr, lmpn, min(m["desc"], key=len), m["fp"],
                    ",".join(sorted(m["refs"], key=refkey))])
json.dump({f"{r}.{p}": n for (r, p), n in EXPECT.items()}, open(f"{OUT}/fab/expected_nets.json", "w"), indent=1)
print("parts", len(PARTS), "pins", len(EXPECT))
