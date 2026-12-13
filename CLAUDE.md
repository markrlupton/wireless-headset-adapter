# Wireless Headset Adapter — notes for Claude

RaceLink wireless headset adapter, Rev 0.1. The KiCad schematic is done; there's no PCB yet. The owner uses KiCad 10 on macOS
(`/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli`).

## What it is
A small battery box that one analog racing headset plugs into: a 5-pin mini-XLR, Switchcraft TRAPC5MX, with the same pinout as
markrlupton/intercom_pcb (1 MIC+, 2 MIC-, 3 GND, 4 L, 5 R). It links to the intercom over 2.4 GHz. Up to 4 adapters per
intercom (2 typical), 100 m range. 20-30 ms link latency is OK. **Sidetone must stay under 10 ms**: do it in the codec
(analog bypass) or the MCU, never through the radio or the LC3 encoder.

## Rules for this repo
- The schematic, symbol lib, BOMs and `fab/expected_nets.json` are **generated**. Edit `scripts/gen.py` and run
  `python3 scripts/gen.py .`; don't hand-edit the `.kicad_sch`.
- Part sourcing (LCSC <-> DigiKey/Mouser/Newark MPNs) lives in `scripts/sourcing.py`; gen.py imports it.
- `scripts/fp_mdbt53v.py` generates `lib/adapter.pretty/Raytac_MDBT53V.kicad_mod` from Raytac spec Ver.D sec 2.2
  (including the antenna keep-out zone).
- After regenerating, export the netlist and check that every pin matches `fab/expected_nets.json`, then run ERC.
- Assembly split (Rev 0.1 prototype): JLC places **Basic** library parts only; the owner hand-solders every Extended
  part plus J1 (status in `scripts/sourcing.py` JLC dict). The JLC BOM holds the Basic lines; the DigiKey/Mouser/Newark
  BOMs hold the hand-solder lines. U1 comes from Amazon/DigiKey.
- Parts: 0805/0603 preferred (0402 only if needed), every part on the JLC BOM (the owner marks hand-solder parts DNP),
  parts with easy alternates, no THAT Corp parts.

## Key design facts
- MDBT53V-1M (nRF5340) has **no USB pins**. USB-C is power plus CH340C serial only.
- Normal-voltage mode: VDD = VDDH = +3V3D. DC/DC parts per Raytac ref 8.1.2: L1 10uH DCC->DECR, L2 10uH DCCD->DECD,
  1uF on each. DCCH open. 32.768 kHz crystal on P0.00/P0.01 (internal load caps).
- TLV320AIC3204 at I2C 0x18. Mic into MICPGA-L: IN1_L(+)/IN2_R(-). IN3_L/R is a DNP direct-mic option. Headset is driven from
  HPL/HPR through 100uF AC coupling.
- OPA2365 balanced mic preamp: 26 dB, or 40 dB with JP1 bridged.
- Power: USB-C -> BQ24072 (EN1=H/EN2=L, 500 mA) -> VSYS -> LP5907-3.3 x2 (+3V3D, +3V3A). The third LP5907 runs from VBUS
  and feeds only the CH340C. SW1 cuts the 3.3 V LDOs while charging keeps working. Battery: JST-PH + THT pads (BAT+, BAT-, NTC).
- Programming: 10-pin 1.27 mm Cortex SWD (nRF5340 DK debug-out) + Tag-Connect TC2030-NL, then MCUboot serial recovery over
  the CH340C.
- README.md has the pin map and open items.

## Next steps
1. ~~Run ERC~~ done 2026-12-13: 0 violations, netlist matches expected_nets.json.
2. ~~Check the MDBT53V footprint against Raytac spec~~ done 2026-12-13: fixed column x (0.6/1.55/6.25/7.2). Raytac's CAD package is behind their Support page (not public), so only the spec drawing was checked.
3. ~~Pick LCSC numbers~~ done 2026-12-13. `scripts/sourcing.py` maps each LCSC part to a global MPN; gen.py writes
   `fab/*_BOM_{JLC,full,DigiKey,Mouser,Newark}.csv`. Still to verify: TL3342 LCSC C2918453 and MDBT53V stock (LCSC was out).
4. PCB started 2026-12-13: `scripts/pcb.py` (run with KiCad's python, see its docstring) writes a placed, unrouted
   50x70 mm 4-layer board: antenna top with full-width keep-out, J1/SW1/J2 on the bottom edge, J3 right edge,
   GND on all four layers, stitching vias round the module. **Once anyone hand-edits the .kicad_pcb in KiCad, stop
   running pcb.py: it rebuilds the board from scratch.** Placement tightened 2026-12-13 (DC/DC column
   at module pins, crystal under XL1/XL2, passives packed nearest their pins, battery pads under J3). Next: route
   (DC/DC + decoupling first, then I2S, codec analog, power), add GND vias round the module, then DRC.
