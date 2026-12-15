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
  part plus J1 (status in `scripts/sourcing.py` JLC dict). `*_BOM_JLC_basic.csv` holds the Basic lines; the DigiKey/Mouser/Newark
  BOMs hold the hand-solder lines, and `*_BOM_{DigiKey,Mouser,Newark}_all.csv` every fitted part (both written by
  `sourcing.write_dist_boms`, which the test hub uses too; distributor stock is not checked, added 2026-12-15). U1 comes from Amazon/DigiKey.
- Parts: 0805/0603 preferred (0402 only if needed), every part on the JLC BOM (the owner marks hand-solder parts DNP),
  parts with easy alternates, no THAT Corp parts.

## Key design facts
- MDBT53V-1M (nRF5340) has **no USB pins**. USB-C is power plus CH340C serial only.
- Normal-voltage mode: VDD = VDDH = +3V3D. DC/DC parts per Raytac ref 8.1.2: L1 10uH DCC->DECR, L2 10uH DCCD->DECD,
  1uF on each. DCCH open. 32.768 kHz crystal on P0.00/P0.01 (internal load caps).
- TLV320AIC3204 at I2C 0x18. Mic into MICPGA-L: IN1_L(+)/IN2_R(-). IN3_L/R is a DNP direct-mic option. Headset is driven by an
  OPA1622 (inverting, gain -2.7, DC coupled) from codec LOL/LOR; HPL/HPR unused. OPA1622 EN = P0.18 (100k pull-down).
  Its +-5 V rail is a TPS65135 (single inductor, 80 mA per rail) on VSYS, enabled with the LDO by SW1.
- OPA2365 balanced mic preamp: 26 dB, or 40 dB with JP1 bridged.
- Power: USB-C -> BQ24072 (EN1=H/EN2=L, 500 mA) -> VSYS -> one LP5907-3.3 (+3V3D; +3V3A through ferrite FB3) and the
  TPS65135. The second LP5907 runs from VBUS and feeds only the CH340C. SW1 cuts the LDO and the +-5 V while charging keeps
  working. Battery: one protected button-top 18650, 65-68 mm long, in BT1 (MPD BH-18650-PC holder on the back; pcb.py drills its pins 2.0 mm), or JST-PH J3 / THT pads (BAT+, BAT-, NTC).
- Programming: 10-pin 1.27 mm Cortex SWD (nRF5340 DK debug-out) + Tag-Connect TC2030-NL, then MCUboot serial recovery over
  the CH340C.
- PDM mic breakout J6 (added 2026-12-14): 1x4 2.54 mm header, 3V3/GND/CLK/DATA. CLK = P0.05 via R41 33R, DATA = P0.02
  (NFC pin, UICR). TP7/TP9 removed; P0.03 stays spare on TP8.
- README.md has the pin map and open items.

## Next steps
1. ~~Run ERC~~ done 2026-12-13: 0 violations, netlist matches expected_nets.json.
2. ~~Check the MDBT53V footprint against Raytac spec~~ done 2026-12-13: fixed column x (0.6/1.55/6.25/7.2). Raytac's CAD package is behind their Support page (not public), so only the spec drawing was checked.
3. ~~Pick LCSC numbers~~ done 2026-12-13. `scripts/sourcing.py` maps each LCSC part to a global MPN; gen.py writes
   `fab/*_BOM_{JLC_basic,JLC_all,full,LCSC,DigiKey,Mouser,Newark}.csv` (LCSC = every fitted LCSC part with a per-board
   quantity, for an LCSC parts order). LCSC stock and MOQ checked 2026-12-14: all MOQs <= 100; out-of-stock lines swapped to same-footprint parts (C21 470pF C106211, D2 KT-0603Y C2287, J3 XYECONN PH clone C54582899, SW2-6 TL3342F260QG C2886894). Still out at LCSC: MDBT53V, BT1 holder (buy from DigiKey), and Basic C14663/C22939 (JLC itself has stock; the LCSC order BOM buys C149620/C112307 instead, via sourcing.LCSC_ORDER_SUB).
4. PCB started 2026-12-13: `scripts/pcb.py` (run with KiCad's python, see its docstring) writes a placed, unrouted
   50x98 mm 4-layer board: antenna top with full-width keep-out, J1 (nose sticking 7 mm past the edge for the panel
   nut)/SW1/J2 on the bottom edge, J3 right edge, BT1 18650 holder on the back (no through-holes under its body),
   GND on all four layers, stitching vias round the module. `scripts/route.py` then sets net classes, autoroutes with
   Freerouting (CLI v2.6.0, not in the repo), adds GND stitching vias and refills. `scripts/silk.py` (KiCad's python)
   then lays out the silkscreen. Run order: gen.py, pcb.py, route.py, silk.py, then `python3 scripts/fab.py .` for the JLC files.
   **Once anyone hand-edits the .kicad_pcb in KiCad, stop running pcb.py and route.py: they rebuild the board.**
   silk.py only touches silk, so it is safe after copper edits, but stop running it once the silk is hand-tuned.
   2026-12-13 respin: OPA1622 amp + TPS65135 added, headset DC coupled, +3V3A LDO merged into +3V3D (FB3), 18650 holder.
   Critical-net review done 2026-12-13: pcb.py now pins every decoupling cap, converter inductor, feedback/gain
   resistor and jack ESD part to its IC pin (ANCHORS), keeps fan-out lanes clear in front of the codec's I2S pins
   and pins 30-31 and the OPA1622's EN pin, and Y1 is turned so XL1/XL2 don't cross. route.py runs Freerouting with
   its fallback off and neck width 0.3 mm (the default fallback necked VSYS/+3V3D to 0.15 mm), re-runs up to 3
   rounds, then widens any thin supply track. Audio class is 0.2 mm; DVDD is in the default class.
   Added C49/C50 (100 nF at OPA1622 V+/V-); dropped DNP crystal caps C5/C6. J2's shield pin is now SH (was S1, which
   matched no pad, so the USB-C shell had no net). gen.py no longer overwrites an existing .kicad_pro (that wiped
   the board rules and net classes). DRC: 0 unconnected, no clearance/width errors; board pads match
   expected_nets.json (405/405).
5. Fab outputs done 2026-12-14: `scripts/fab.py` (plain python3, kicad-cli only) gates on DRC, then writes
   `fab/gerbers/` + `*_gerbers.zip` (JLC's KiCad settings: Protel ext, no X2, mask subtracted from silk; Excellon mm,
   PTH/NPTH split, alternate mode for J2's slots), a CPL per JLC BOM (`*_CPL_JLC_basic.csv`,
   `*_CPL_JLC_all.csv`), and top/bottom assembly PDFs. gen.py writes two JLC BOMs: basic (Basic parts only, the plan
   above) and all (every fitted part with an LCSC number; J1 stays hand-soldered), so the owner can pick at order time.
   Absolute origin throughout. Re-run it after any board change, including hand edits (it doesn't rebuild the board).
   BT1 pins drilled 2.0 mm (KiCad's 1.57 mm stock drill equals the flat pin's diagonal).
   Still open: the 6 starved-thermal notes on the QFN thermal vias (hand-review in KiCad).
6. Silkscreen done 2026-12-14: `scripts/silk.py` places every label at 1.0 mm / 0.15 mm (JLC's minimum legible size)
   beside its own part, clear of pads, holes, other silk and part bodies, and never where it could be read as a
   look-alike neighbour's (two-pad parts all look alike; ICs, buttons and connectors don't). Buttons and test points
   show their function (PTT, VOL+, TX, BAT+ ...); connectors, LEDs and SW1 get function labels; J3/BT1 get +/- marks;
   BT1 gets the 65-68 mm cell note; title and rev on the front. The owner's pointer silhouette
   (`lib/art/pointer_dog.json`, traced from their photo, from preamp-bench) goes on the front of both boards via
   `scripts/silk_art.py`: largest size that fits clear of parts near the title, a filled polygon in group "Pointer dog". Labels are footprint fields named "Silk ...".
   19 references in the densest clusters have no unambiguous spot and are left off the silk (they stay on the
   assembly PDFs); the script lists them. DRC silk notes went from 219 to 2: the pin-1 triangles of U6 and U11
   touch the pad of the cap anchored beside them (C36, C45). The fab export trims them, and moving them would
   point them at the wrong pin.

## Test hub (testhub/)
A Teensy 4.1 carrier with two MDBT53V radios, used as a test hub for the adapter. Audio to the intercom goes over
Teensy Ethernet. Generated by `python3 testhub/scripts/gen.py testhub`, which reuses this repo's symbol code,
sourcing.py and the MDBT53V footprint, so check that it still runs after editing scripts/gen.py above its design-data
section. Board placed, routed, silked and fab outputs written 2026-12-14 (testhub/scripts/pcb.py, route.py, silk.py, fab.py); DRC clean. See testhub/README.md.
