# Wireless Headset Adapter — Rev 0.1

Battery-powered box that a single analog racing headset (TA5F plug, PCI / Rugged compatible) plugs into, with a 2.4 GHz link to the intercom.
Schematic done; board placed, autorouted and silkscreened (`scripts/pcb.py`, `scripts/route.py`, `scripts/silk.py`): 50 × 98 mm (1.97 × 3.86 in), 4 layers, with an 18650 holder on the back.

**Core:** Raytac MDBT53V-1M (nRF5340, pre-certified, chip antenna), TLV320AIC3204 codec, OPA2365 mic preamp, OPA1622 headphone amp on a ±5 V TPS65135 rail.
**Power:** USB-C 5 V → BQ24072 power-path charger → VSYS → one LP5907 3.3 V LDO (+3V3D, with +3V3A split off through ferrite FB3) and the TPS65135 ±5 V converter. One 18650 cell.
**Programming:** Tag-Connect TC2030-NL or 10-pin Cortex SWD, plus USB-C serial (CH340C) for console and MCUboot recovery.

Regenerate with `python3 scripts/gen.py .` (writes the .kicad_sch, symbol lib, BOMs and `fab/expected_nets.json`). Built with KiCad 7 file format; opens in 8/9.

Fab outputs: `python3 scripts/fab.py .` writes the JLC upload set to `fab/`: `wireless_headset_adapter_gerbers.zip` (Gerbers and drills, also unzipped in `fab/gerbers/`), two JLC assembly options, each a BOM plus a matching CPL, and top and bottom assembly drawings (PDF) for the hand-soldered parts. It stops if DRC finds anything other than silkscreen notes and the QFN starved thermals. Order 4 layers, 1.6 mm.

| Option | Upload | JLC places | You hand-solder |
|---|---|---|---|
| Basic only | `wireless_headset_adapter_BOM_JLC_basic.csv` + `wireless_headset_adapter_CPL_JLC_basic.csv` | 82 Basic parts (R, C, D3), no Extended setup fees | everything else; order it from the DigiKey/Mouser/Newark BOMs |
| All parts | `wireless_headset_adapter_BOM_JLC_all.csv` + `wireless_headset_adapter_CPL_JLC_all.csv` | 118 parts: every fitted part with an LCSC number, including BT1 on the back (through-hole) | J1 only (no LCSC part) |

In the all-parts option, each of the 29 Extended lines adds JLC's setup fee. On 2026-12-13 these had no JLC stock: BT1, D1, D2, J3, SW2–SW6 and U1 (MDBT53V); U5 (CH340C) was unknown. Either source them through JLC's global sourcing, send your own, or tell JLC not to place them and solder them yourself. Both CPLs use KiCad's rotations: in JLC's placement preview check D3 (basic), or every IC, LED, connector and BT1's polarity (all).

Parts order from DigiKey / Mouser / Newark: `fab/wireless_headset_adapter_BOM_<DigiKey|Mouser|Newark>.csv` holds the hand-solder parts for the Basic-only plan; `..._all.csv` holds every fitted part (Basic lines noted), for buying a whole board. Quantity is per board; the upload tools match on manufacturer + MPN. Stock at those distributors wasn't checked; CH340C and the USB-C jack are LCSC-only.

Parts order from LCSC: `gen.py` also writes `fab/wireless_headset_adapter_BOM_LCSC.csv`, every fitted part with an LCSC number (118 parts on 46 lines, one line per LCSC number, quantity per board). Upload it at [lcsc.com/bom](https://www.lcsc.com/bom), map Quantity and LCSC Part Number, and set the Quantity Multiple to the number of boards. Many LCSC passives have a minimum order of 50 or 100, so the cart may show more than the BOM asks for. J1 (TRAPC5MX) isn't sold by LCSC; order it from the DigiKey/Mouser/Newark BOMs. Check stock at order time: on 2026-12-13 U1 (MDBT53V) was out at LCSC.

## Blocks
| Block | Parts | Notes |
|---|---|---|
| Headset jack J1 | Switchcraft TRAPC5MX | Same jack and pinout as intercom_pcb: 1 MIC+, 2 MIC−, 3 GND, 4 L, 5 R |
| Mic front end | FB1/FB2, C19–C21 RF filter, D6/D7 ESD, U3 OPA2365 | Balanced gain stage. G = 1 + 2·R22/Rg. **26 dB as built, bridge JP1 for 40 dB**. AIC3204 MICPGA adds up to 47.5 dB more |
| Direct-mic option | C32/C33 (DNP) | Fit them to feed the mic straight into IN3_L/IN3_R and A/B the external preamp against the codec's own PGA |
| Codec U2 | TLV320AIC3204 | IOVDD = +3V3D, LDOIN = +3V3A, internal AVDD/DVDD LDOs. Mic on MICPGA-L: IN1_L(+) / IN2_R(−) |
| Headset drive | AIC3204 LOL/LOR → 1 µF → OPA1622 U10 (inverting, gain −2.7: R35 27k / R18 10k) → 2.2 Ω → jack | DC coupled from ±5 V, about 2.9 Vrms per side before clipping. 16 Hz input corner. AIC3204 HPL/HPR unused. Input bias current gives up to about 50 mV DC offset at the jack (harmless to the speakers). Amp EN on P0.18, held off by R40 until firmware drives it high |
| Amp supply U11 | TPS65135 single-inductor ±5 V (L3 2.2 µH) | VPOS = 1.24·(1 + R37/R38) = +4.96 V, VNEG = −1.24·R39/R38 = −4.98 V. 80 mA per rail: with 32 Ω speakers, cap the volume in firmware (full swing would exceed their 250 mW rating). On with SW1 |
| Sidetone | none extra | AIC3204 analog bypass (MICPGA → line-out mixer, ~0 ms) or firmware path (~3–4 ms) |
| Charger U6 | BQ24072 | EN1 = H / EN2 = L → 500 mA USB input limit. ISET 1.8k → ~500 mA charge. TMR open → default safety timer. TS: 10k via JP2 (cut JP2 to use pack NTC on TP14) |
| Rails | U7 → +3V3D → FB3 → +3V3A, U11 → ±5 V, U9 → +3V3U | SW1 turns U7 and U11 off; charging still works. U9 runs only from USB and feeds only the CH340C |
| Battery | BT1 18650 holder (MPD BH-18650-PC, back of board); J3 JST-PH 2-pin and THT pads TP4 (BAT+), TP5 (BAT−), TP14 (NTC) as alternatives | Use a protected button-top 18650 no longer than 68 mm: MPD rates the holder for 65–68 mm cells, and many protected cells are 69–70 mm. Pin holes are 2.0 mm (KiCad's stock 1.57 mm leaves no clearance on the flat pins). Fit only one battery. JST-PH pack polarity isn't standardized, so check before plugging in |
| USB-C J2 | HRO TYPE-C-31-M-12, USBLC6-2SC6, CH340C | 5.1k CC = 5 V sink. **The MDBT53V has no USB pins**, so USB is power + serial only |

## nRF5340 pin map
| Pin | Function | Pin | Function |
|---|---|---|---|
| P0.00 / P0.01 | 32.768 kHz crystal (internal load caps) | P0.14 | PTT button (+ TP10 for external PTT) |
| P0.04 (AIN0) | VBAT / 2 | P0.15 | BOOT button (MCUboot serial recovery) |
| P0.08 | I2S SDIN ← codec DOUT | P0.16 / P0.17 | VOL+ / VOL− |
| P0.09 | I2S SDOUT → codec DIN | P0.25 / P0.26 | UART TX / RX → CH340C |
| P0.10 | I2S LRCK → WCLK | P0.31 | Status LED (green) |
| P0.11 | I2S SCK → BCLK | P1.11 | Link LED (amber) |
| P0.12 | I2S MCK → MCLK | P1.12 | Charger ~CHG (open drain, use pull-up) |
| P0.13 | Codec ~RESET (100k pull-down) | P1.13 | Charger ~PGOOD (open drain, use pull-up) |
| P1.02 / P1.03 | I2C SDA / SCL (codec 0x18, 4.7k pull-ups) | P0.18 | Headphone amp enable (high = on, 100k pull-down) |
| P0.05 | PDM CLK → R41 33 Ω → J6 pin 3 | P0.02 | PDM DATA ← J6 pin 4 (NFC pin: set UICR NFCPINS to GPIO) |
| | | P0.03 | Spare on TP8 (NFC pin: set UICR to use as GPIO) |

Buttons all switch to GND, so enable the internal pull-ups. The nRF5340's audio PLL gives exact 12.288 MHz MCK for 48 kHz / 16 kHz.

## Programming
1. **First flash** over SWD: J5 (10-pin 1.27 mm) takes the nRF5340 DK "Debug out" cable or a J-Link directly. J4 is a Tag-Connect TC2030-NL footprint (no part on the board).
2. Flash **MCUboot with serial recovery** enabled.
3. After that: USB-C → CH340C serial. Hold **BOOT**, tap **RESET**, then load images with `mcumgr` over serial. No probe needed. The same port is the console.

**PDM mic breakout (J6):** a 1x4 2.54 mm header on the left edge, below the SWD header: 1 3V3, 2 GND, 3 CLK, 4 DATA, for testing digital MEMS mics on the nRF5340's PDM block. For one mic, tie its L/R select pin to GND or 3V3. For two mics, wire both to CLK and DATA, with one select pin to GND and the other to 3V3. The codec path is unchanged; J6 can stay unfitted.

## Open items before layout
- [x] **MDBT53V footprint** (`lib/adapter.pretty/Raytac_MDBT53V.kicad_mod`), drawn from Raytac spec Ver.D sec. 2.2: 39 pads (0.55 × 0.4 mm; bottom row rotated), outline 7.8 × 12.4 mm. It includes a copper keep-out rule area over the 3.8 mm antenna end on **all layers**, extended 2 mm past each side (widen it on the board as far as you can), and the 1.5 × 1.15 mm top-layer no-ground area. Generator: `scripts/fp_mdbt53v.py`. **Check it against Raytac's own footprint package before ordering.**
- [x] **DC/DC parts** per Raytac ref 8.1.2 (normal-voltage mode): L1 10 µH DCC→DECR + C3 1 µF, L2 10 µH DCCD→DECD + C4 1 µF. Fitted. The module boots in LDO mode either way; turn DC/DC on in firmware (Zephyr: enable the nRF5340 DC/DC regulators for the app/net cores) for longer battery life. DCCH stays open (high-voltage mode only).
- [ ] Layout: Raytac asks for many GND vias around the module, especially at the four corners, and for the module at the board edge. They also offer a free layout review (sales@raytac.com, subject "Layout reviewing – MDBT53V – <company>").
- [ ] End-product label: "Contains FCC ID: SH6MDBT53V" / "Contains IC: 8017A-MDBT53V".
- [ ] Measure headset speaker impedance on the PCI and Rugged headsets (32 Ω and 300 Ω versions exist) and set the firmware volume cap for 32 Ω.
- [ ] Choose ISET for the actual cell (ICHG ≈ 890 / RISET). As built, about 500 mA: a 3000 mAh 18650 charges in about 6–7 h.
- [ ] Confirm the LCSC numbers at order time. Ones marked "choose" in the full BOM need a pick (BQ24072, OPA2365, ESD diodes, buttons, slide switch, TRAPC5MX jack, 10-pin SWD header, 249 Ω / 1.5k / 1.8k / 2.2 Ω / 470 pF / 100 µF).
- [x] Silkscreen (`scripts/silk.py`): every label is 1.0 mm (JLC's minimum legible size) and sits beside its own part, never over a pad or where it could be read as a neighbour's. Buttons and test points are labelled by function (PTT, BOOT, VOL+, VOL−, RESET; TX, RX, VSYS …), the battery wire pads read + / − / NTC on the front and BAT+ / BAT− / NTC on the back, and the jack, battery connector, SWD header, power switch and LEDs (STAT, LINK, CHG) are named. The pointer silhouette (`lib/art/pointer_dog.json`) sits on the front, top left, 22 mm wide; `scripts/silk_art.py` places it on both boards. In the densest clusters 19 references have no clear spot and are left off the silk: C2, C4, C7, C12, C14, C16, C25, C26, C27, C31, D6, D7, FB1, R1, R20, R21, R22, R23, R29. Use the assembly PDFs for those. DRC has 2 silk notes left: the pin-1 triangles of U6 and U11 touch the next capacitor's pad. The Gerber export trims them, so they print fine.
- [ ] Alternates already noted in the BOM: TLV320AIC3254 (codec), AD8656 / OPA2350 (preamp), TPS7A2033 / RT9080-33 (LDO).

## Checks done
- All 405 component pins match their intended nets, on the schematic and on the board: the KiCad netlist export was compared against `fab/expected_nets.json`, with 0 mismatches.
- No single-pin nets.
- ERC (KiCad 10): 0 violations. DRC: 0 unconnected, no clearance, width or hole errors.
