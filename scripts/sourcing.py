"""Sourcing data for the distributor BOMs written by gen.py.

LCSC is the primary source (JLC assembly). For DigiKey / Mouser / Newark each LCSC line maps to a
(manufacturer, MPN) those distributors stock. Where the LCSC part is already a global brand the MPN is
the same; JLC "basic" generics (UNI-ROYAL resistors, KENTO/Everlight LEDs) map to Yageo / Lite-On equivalents.
All three distributors' BOM upload tools match on manufacturer + MPN, so distributor part numbers are only
filled in where they were checked (2026-12-13); the rest are left blank for the upload tool to match.
"""

# LCSC number -> (LCSC manufacturer, LCSC MPN, global manufacturer, global MPN)
LCSC = {
    # capacitors
    "C15850":  ("Samsung", "CL21A106KAYNNNE", "Samsung Electro-Mechanics", "CL21A106KAYNNNE"),   # 10uF 25V X5R 0805
    "C14663":  ("YAGEO", "CC0603KRX7R9BB104", "YAGEO", "CC0603KRX7R9BB104"),                    # 100nF 50V X7R 0603
    "C15849":  ("Samsung", "CL10A105KB8NNNC", "Samsung Electro-Mechanics", "CL10A105KB8NNNC"),   # 1uF 50V X5R 0603
    "C14858":  ("Samsung", "CL10C101JB8NNNC", "Samsung Electro-Mechanics", "CL10C101JB8NNNC"),   # 100pF 50V C0G 0603
    "C149620": ("YAGEO", "AC0603KRX7R9BB104", "YAGEO", "AC0603KRX7R9BB104"),   # LCSC-order stand-in for C14663
    "C112307": ("YAGEO", "RC0603FR-072R2L", "YAGEO", "RC0603FR-072R2L"),       # LCSC-order stand-in for C22939
    "C106211": ("YAGEO", "CC0603JRNPO9BN471", "YAGEO", "CC0603JRNPO9BN471"),   # 470pF 50V C0G 0603 (replaces C27694, 0 LCSC stock 2026-12-14)
    "C1779":   ("Samsung", "CL21A475KAQNNNE", "Samsung Electro-Mechanics", "CL21A475KAQNNNE"),   # 4.7uF 25V X5R 0805
    "C45783":  ("Samsung", "CL21A226MAQNNNE", "Samsung Electro-Mechanics", "CL21A226MAQNNNE"),   # 22uF 25V X5R 0805
    # resistors, 0603 1%
    "C23162":  ("UNI-ROYAL", "0603WAF4701T5E", "YAGEO", "RC0603FR-074K7L"),
    "C22935":  ("UNI-ROYAL", "0603WAF1004T5E", "YAGEO", "RC0603FR-071ML"),
    "C21190":  ("UNI-ROYAL", "0603WAF1001T5E", "YAGEO", "RC0603FR-071KL"),
    "C4190":   ("UNI-ROYAL", "0603WAF2201T5E", "YAGEO", "RC0603FR-072K2L"),
    "C25803":  ("UNI-ROYAL", "0603WAF1003T5E", "YAGEO", "RC0603FR-07100KL"),
    "C23140":  ("UNI-ROYAL", "0603WAF330JT5E", "YAGEO", "RC0603FR-0733RL"),
    "C22967":  ("UNI-ROYAL", "0603WAF2702T5E", "YAGEO", "RC0603FR-0727KL"),
    "C23024":  ("UNI-ROYAL", "0603WAF3003T5E", "YAGEO", "RC0603FR-07300KL"),
    "C23048":  ("UNI-ROYAL", "0603WAF4023T5E", "YAGEO", "RC0603FR-07402KL"),
    "C22939":  ("UNI-ROYAL", "0603WAF220KT5E", "YAGEO", "RC0603FR-072R2L"),
    "C25804":  ("UNI-ROYAL", "0603WAF1002T5E", "YAGEO", "RC0603FR-0710KL"),
    "C31850":  ("UNI-ROYAL", "0603WAF2202T5E", "YAGEO", "RC0603FR-0722KL"),
    "C22919":  ("UNI-ROYAL", "0603WAF2490T5E", "YAGEO", "RC0603FR-07249RL"),
    "C4177":   ("UNI-ROYAL", "0603WAF1801T5E", "YAGEO", "RC0603FR-071K8L"),
    "C22843":  ("UNI-ROYAL", "0603WAF1501T5E", "YAGEO", "RC0603FR-071K5L"),
    "C23186":  ("UNI-ROYAL", "0603WAF5101T5E", "YAGEO", "RC0603FR-075K1L"),
    # inductors, beads
    "C713281": ("Murata", "LQM18DN100M70L", "Murata Electronics", "LQM18DN100M70L"),            # 10uH 300mA 0603
    "C85833":  ("Murata", "BLM18KG601SN1D", "Murata Electronics", "BLM18KG601SN1D"),            # 600R@100MHz 0603
    # discretes
    "C72043":  ("Everlight", "19-217/GHC-YR1S2/3T", "Lite-On", "LTST-C191KGKT"),
    "C2287":   ("Hubei KENTO", "KT-0603Y", "Lite-On", "LTST-C191KSKT"),   # yellow 590 nm (replaces C72038, 0 LCSC stock 2026-12-14)
    "C2286":   ("Hubei KENTO", "KT-0603R", "Lite-On", "LTST-C191KRKT"),
    "C2289":   ("Hubei KENTO", "KT-0603YG", "Lite-On", "LTST-C191KGKT"),   # yellow-green 570 nm, Vf ~2.0 V (replaces C72043, 0 stock)
    "C97640":  ("Nexperia", "PESD5V0S1BB,115", "Nexperia", "PESD5V0S1BB,115"),
    "C409342": ("TXC", "9H03200033", "TXC", "9H03200033"),                                     # 32.768k 9pF 3215
    # ICs / module
    "C6300378": ("Raytac", "MDBT53V-1M", "Raytac", "MDBT53V-1M"),
    "C24109":  ("TI", "TLV320AIC3204IRHBR", "Texas Instruments", "TLV320AIC3204IRHBR"),
    "C130011": ("TI", "OPA2365AIDR", "Texas Instruments", "OPA2365AIDR"),
    "C7519":   ("ST", "USBLC6-2SC6", "STMicroelectronics", "USBLC6-2SC6"),
    "C84681":  ("WCH", "CH340C", "WCH", "CH340C"),
    "C140288": ("TI", "BQ24072RGTR", "Texas Instruments", "BQ24072RGTR"),
    "C80670":  ("TI", "LP5907MFX-3.3/NOPB", "Texas Instruments", "LP5907MFX-3.3/NOPB"),
    # electromechanical
    "C165948": ("HRO", "TYPE-C-31-M-12", "Korean Hroparts Elec", "TYPE-C-31-M-12"),
    "C54582899": ("XYECONN", "XY-S2B-PH-SM4-TB", "JST", "S2B-PH-SM4-TB(LF)(SN)"),   # JST PH clone (replaces C295747, 0 LCSC stock 2026-12-14)
    "C5155080": ("Samtec", "FTSH-105-01-L-DV-K", "Samtec", "FTSH-105-01-L-DV-K"),
    "C221841": ("C&K", "PCM12SMTR", "C&K", "PCM12SMTR"),
    "C2886894": ("E-Switch", "TL3342F260QG", "E-Switch", "TL3342F260QG"),   # 2.6 N (replaces F160QG/TR C2918453, 0 LCSC stock 2026-12-14)
}

# headphone amp and its +-5 V converter
LCSC.update({
    "C2876559": ("TI", "OPA1622IDRCR", "Texas Instruments", "OPA1622IDRCR"),
    "C57950":   ("TI", "TPS65135RTER", "Texas Instruments", "TPS65135RTER"),
    "C79317":   ("Murata", "DFE201612P-2R2M=P2", "Murata Electronics", "DFE201612P-2R2M=P2"),   # 2.2uH 2016
    "C5339083": ("MPD", "BH-18650-PC", "MPD (Memory Protection Devices)", "BH-18650-PC"),   # 18650 holder, THT
    "C492407":  ("XFCN", "PZ254V-11-08P", "Sullins Connector Solutions", "PRPC008SAAN-RC"),   # 1x8 2.54 mm male header (test hub J3)
    "C2691448": ("XFCN", "PZ254V-11-04P", "Sullins Connector Solutions", "PRPC004SAAN-RC"),   # 1x4 2.54 mm male header (adapter J6, test hub J4/J5)
})

# Parts not bought from LCSC (hand-solder), keyed by MPN in gen.py -> (global manufacturer, global MPN)
NO_LCSC = {
    "Switchcraft TRAPC5MX": ("Switchcraft", "TRAPC5MX"),
}

# Distributor part numbers that were checked. Blank = let the BOM tool match on MPN.
DIST = {
    "TRAPC5MX":   {"digikey": "SC2056-ND", "mouser": "502-TRAPC5MX", "newark": "81R0195"},
    "MDBT53V-1M": {"digikey": "3271-MDBT53V-1M-ND"},   # DigiKey marketplace (ships from Raytac, ~14 days)
}

# LCSC parts order only: JLC Basic parts that JLC stocks (and places) but LCSC's own shelf is out of.
# The JLC BOMs keep the Basic part; the LCSC order BOM buys this equivalent instead (checked 2026-12-14).
LCSC_ORDER_SUB = {
    "C14663": "C149620",   # 100nF 50V X7R 0603: YAGEO CC -> AC (automotive grade of the same part)
    "C22939": "C112307",   # 2.2R 1% 0603: UNI-ROYAL -> YAGEO RC0603FR-072R2L (the global MPN already used)
}

# Board lines with no single distributor part: what to buy instead, as (manufacturer, MPN, qty per line, note).
KITS = {
    "PJRC Teensy 4.1 + 2x Samtec SSW-124-01-G-S (1x24 socket)": [
        ("Samtec", "SSW-124-01-G-S", 2, "Teensy socket strips"),
        ("PJRC", "TEENSY41", 1, "Not a DigiKey/Mouser/Newark line - buy the Teensy 4.1 from PJRC (pjrc.com)"),
    ],
}

# Not stocked by DigiKey / Mouser / Newark: buy these few from LCSC even for a western order.
LCSC_ONLY = {"CH340C", "TYPE-C-31-M-12"}

# JLCPCB assembly library status and stock, read from jlcpcb.com/partdetail/<C#> on 2026-12-13.
# Extended parts cost a per-order setup fee each; stock is a snapshot (None = page showed none).
JLC_DATE = "2026-12-13"  # replacement parts added 2026-12-14 with that day's JLC stock
JLC = {
    "C15850": ("Basic", 9368336), "C14663": ("Basic", 37328618), "C15849": ("Basic", 15016569),
    "C14858": ("Basic", 5785673), "C106211": ("Extended", 398198),
    "C1779": ("Basic", 2019487), "C45783": ("Basic", 4178855),
    "C23162": ("Basic", 18560519), "C22935": ("Basic", 5751413), "C21190": ("Basic", 34953587),
    "C4190": ("Basic", 5431220), "C25803": ("Basic", 18242331), "C23140": ("Basic", 3857253),
    "C22939": ("Basic", 196037), "C25804": ("Basic", 45629851), "C31850": ("Basic", 2354118),
    "C22919": ("Extended", 79347), "C4177": ("Basic", 525491), "C22843": ("Basic", 2850009),
    "C23186": ("Basic", 14016781),
    "C713281": ("Extended", 7589), "C85833": ("Extended", 1449327),
    "C72043": ("Extended", 0), "C2287": ("Extended", 96612), "C2286": ("Basic", 10114786), "C2289": ("Extended", 81568),
    "C97640": ("Extended", 22382), "C409342": ("Extended", 8705),
    "C6300378": ("Extended", 0), "C24109": ("Extended", 404), "C130011": ("Extended", 8328),
    "C7519": ("Extended", 4505), "C84681": ("Extended", None), "C140288": ("Extended", 5400),
    "C80670": ("Extended", 40176),
    "C165948": ("Extended", 189092), "C54582899": ("Extended", 1591), "C5155080": ("Extended", 5464),
    "C221841": ("Extended", 6355), "C2886894": ("Extended", 3781),
    "C22967": ("Basic", 543223), "C23024": ("Basic", 52032), "C23048": ("Extended", 74),
    "C2876559": ("Extended", 2726), "C57950": ("Extended", 6383), "C79317": ("Extended", 5726),
    "C5339083": ("Extended", 0),
    "C492407": ("Extended", 278710),   # JLC stock 2026-12-15 (test hub J3)
    "C2691448": ("Extended", 853536),  # JLC stock 2026-12-15 (adapter J6, test hub J4/J5)
}


# ---------------------------------------------------------------- distributor BOMs (shared by both boards)
DIST_FMT = {
    "DigiKey": ("digikey", ["Digi-Key Part Number", "Manufacturer", "Manufacturer Part Number", "Quantity", "Customer Reference", "Note"]),
    "Mouser":  ("mouser",  ["Mouser Part Number", "Manufacturer", "Manufacturer Part Number", "Quantity", "Customer Part Number", "Note"]),
    "Newark":  ("newark",  ["Newark Part Number", "Manufacturer", "Manufacturer Part Number", "Quantity", "Line Note", "Note"]),
}


def write_dist_boms(path_prefix, lines, refkey):
    """Write <prefix>_BOM_<Dist>.csv (hand-solder parts only: JLC places the Basic ones) and <prefix>_BOM_<Dist>_all.csv
    (every fitted part, for buying a whole board) for DigiKey, Mouser and Newark. Quantity is per board.
    lines: (refs, mpn, lcsc, jlc_places) per fitted BOM line. Lines with the same global MPN are merged.
    Distributor stock is not checked here; the upload tools match on manufacturer + MPN."""
    import csv
    for suffix, keep in (("", lambda jlc: not jlc), ("_all", lambda jlc: True)):
        merged = {}
        for refs, mpn, lcsc, jlc in lines:
            if not keep(jlc): continue
            if lcsc: buys = [(*LCSC[lcsc][2:], 1, "")]
            elif mpn in NO_LCSC: buys = [(*NO_LCSC[mpn], 1, "")]
            elif mpn in KITS: buys = KITS[mpn]
            else: raise SystemExit(f"no distributor MPN for {refs} ({mpn})")
            for mfr, gm, per, note in buys:
                m = merged.setdefault(gm, dict(mfr=mfr, refs=[], qty=0, notes=set(), lcsc=lcsc))
                m["refs"] += refs; m["qty"] += per * len(refs)
                if note: m["notes"].add(note)
                if gm in LCSC_ONLY: m["notes"].add(f"Not stocked here - buy from LCSC {lcsc}")
                if jlc and suffix: m["notes"].add("JLC places this in the Basic-only plan")
        for dist, (key, hdr) in DIST_FMT.items():
            with open(f"{path_prefix}_BOM_{dist}{suffix}.csv", "w", newline="") as f:
                w = csv.writer(f); w.writerow(hdr)
                for gm, m in sorted(merged.items(), key=lambda kv: refkey(min(kv[1]["refs"], key=refkey))):
                    w.writerow([DIST.get(gm, {}).get(key, ""), m["mfr"], gm, m["qty"],
                                ",".join(sorted(set(m["refs"]), key=refkey)), "; ".join(sorted(m["notes"]))])
