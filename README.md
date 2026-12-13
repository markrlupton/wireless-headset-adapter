# Wireless Headset Adapter — Rev 0.1 (schematic start)

Battery-powered box that a single analog racing headset (TA5F plug, PCI / Rugged compatible) plugs into, with a 2.4 GHz link to the intercom.
Schematic only so far: no board outline or layout yet.

**Core:** Raytac MDBT53V-1M (nRF5340, pre-certified, chip antenna), TLV320AIC3204 codec, OPA2365 mic preamp.
**Power:** USB-C 5 V → BQ24072 power-path charger → VSYS → two LP5907 3.3 V LDOs (digital / analog).
**Programming:** Tag-Connect TC2030-NL or 10-pin Cortex SWD, plus USB-C serial (CH340C) for console and MCUboot recovery.

Regenerate with `python3 scripts/gen.py .` (writes the .kicad_sch, symbol lib, BOMs and `fab/expected_nets.json`). Built with KiCad 7 file format; opens in 8/9.

## Blocks
| Block | Parts | Notes |
|---|---|---|
| Headset jack J1 | Switchcraft TRAPC5MX | Same jack and pinout as intercom_pcb: 1 MIC+, 2 MIC−, 3 GND, 4 L, 5 R |
| Mic front end | FB1/FB2, C19–C21 RF filter, D6/D7 ESD, U3 OPA2365 | Balanced gain stage. G = 1 + 2·R22/Rg. **26 dB as built, bridge JP1 for 40 dB**. AIC3204 MICPGA adds up to 47.5 dB more |
| Direct-mic option | C32/C33 (DNP) | Fit them to feed the mic straight into IN3_L/IN3_R and A/B the external preamp against the codec's own PGA |
| Codec U2 | TLV320AIC3204 | IOVDD = +3V3D, LDOIN = +3V3A, internal AVDD/DVDD LDOs. Mic on MICPGA-L: IN1_L(+) / IN2_R(−) |
| Headset drive | AIC3204 HPL/HPR → 100 µF → 2.2 Ω → jack | AC coupled, 10k bleeders. ~100 Hz corner into 16 Ω |
| Sidetone | none extra | AIC3204 analog bypass (MICPGA → HP mixer, ~0 ms) or firmware path (~3–4 ms) |
| Charger U6 | BQ24072 | EN1 = H / EN2 = L → 500 mA USB input limit. ISET 1.8k → ~500 mA charge. TMR open → default safety timer. TS: 10k via JP2 (cut JP2 to use pack NTC on TP14) |
| Rails | U7 → +3V3D, U8 → +3V3A, U9 → +3V3U | SW1 turns U7/U8 off; charging still works. U9 runs only from USB and feeds only the CH340C |
| Battery | J3 JST-PH 2-pin + THT pads TP4 (BAT+), TP5 (BAT−), TP14 (NTC) | Use a protected 1S Li-ion. JST-PH pack polarity isn't standardized, so check before plugging in |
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
| P1.02 / P1.03 | I2C SDA / SCL (codec 0x18, 4.7k pull-ups) | P0.18, P0.02, P0.03, P0.05 | Spares on test pads (P0.02/03 are NFC pins: set UICR to use as GPIO) |

Buttons all switch to GND, so enable the internal pull-ups. The nRF5340's audio PLL gives exact 12.288 MHz MCK for 48 kHz / 16 kHz.

## Programming
1. **First flash** over SWD: J5 (10-pin 1.27 mm) takes the nRF5340 DK "Debug out" cable or a J-Link directly. J4 is a Tag-Connect TC2030-NL footprint (no part on the board).
2. Flash **MCUboot with serial recovery** enabled.
3. After that: USB-C → CH340C serial. Hold **BOOT**, tap **RESET**, then load images with `mcumgr` over serial. No probe needed. The same port is the console.

## Open items before layout
- [x] **MDBT53V footprint** (`lib/adapter.pretty/Raytac_MDBT53V.kicad_mod`), drawn from Raytac spec Ver.D sec. 2.2: 39 pads (0.55 × 0.4 mm; bottom row rotated), outline 7.8 × 12.4 mm. It includes a copper keep-out rule area over the 3.8 mm antenna end on **all layers**, extended 2 mm past each side (widen it on the board as far as you can), and the 1.5 × 1.15 mm top-layer no-ground area. Generator: `scripts/fp_mdbt53v.py`. **Check it against Raytac's own footprint package before ordering.**
- [x] **DC/DC parts** per Raytac ref 8.1.2 (normal-voltage mode): L1 10 µH DCC→DECR + C3 1 µF, L2 10 µH DCCD→DECD + C4 1 µF. Fitted. The module boots in LDO mode either way; turn DC/DC on in firmware (Zephyr: enable the nRF5340 DC/DC regulators for the app/net cores) for longer battery life. DCCH stays open (high-voltage mode only).
- [ ] Layout: Raytac asks for many GND vias around the module, especially at the four corners, and for the module at the board edge. They also offer a free layout review (sales@raytac.com, subject "Layout reviewing – MDBT53V – <company>").
- [ ] End-product label: "Contains FCC ID: SH6MDBT53V" / "Contains IC: 8017A-MDBT53V".
- [ ] Measure headset speaker impedance on the PCI and Rugged headsets. The AIC3204 HP drivers are fine for 16–300 Ω at voice levels; very low impedances may want a real amp.
- [ ] Choose ISET for the actual cell (ICHG ≈ 890 / RISET; aim for ~0.5C).
- [ ] Confirm the LCSC numbers at order time. Ones marked "choose" in the full BOM need a pick (BQ24072, OPA2365, ESD diodes, buttons, slide switch, TRAPC5MX jack, 10-pin SWD header, 249 Ω / 1.5k / 1.8k / 2.2 Ω / 470 pF / 100 µF).
- [ ] Alternates already noted in the BOM: TLV320AIC3254 (codec), AD8656 / OPA2350 (preamp), TPS7A2033 / RT9080-33 (LDOs).

## Checks done
- All 360 component pins match their intended nets: the KiCad netlist export was compared against `fab/expected_nets.json`, with 0 mismatches.
- No single-pin nets.
- KiCad 7's CLI has no ERC, so **run ERC in KiCad 8/9** on first open.
