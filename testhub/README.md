# RaceLink test hub (Rev 0.1)

The test hub is a Teensy 4.1 carrier with two Raytac MDBT53V-1M (nRF5340) radios, A and B. Each radio can run intercom
firmware or adapter firmware, so the hub can stand in for either end of the wireless headset link. The Teensy sends
and receives audio on each radio over I2S, controls the radios over UART and GPIO, and carries audio to and from the
intercom over **Ethernet** (PJRC MagJack kit on the Teensy's own 6-pin PHY header; no edge pins are used for it).

The schematic is generated: edit `scripts/gen.py` and run `python3 testhub/scripts/gen.py testhub` from the repo root.
gen.py reuses the adapter's symbol code (`../scripts/gen.py`, up to its design-data section) and `../scripts/sourcing.py`,
and the MDBT53V footprint comes from `../lib/adapter.pretty`. After regenerating, export the netlist and check it
against `fab/expected_nets.json`, then run ERC. 2026-12-14: 0 ERC violations, 252/252 pins match (with the PDM headers).

## Board (started 2026-12-14)
100 x 70 mm, 4 layers (In1 solid GND plane). The Teensy is socketed in the middle with its USB on the top edge.
Radio A is on the left edge and radio B on the right, each antenna off its own edge with a full-height keep-out strip
(antennas ~85 mm apart). Each radio's decoupling, DC/DC inductors and crystal are pinned to its pins; its LDO sits
below it and its SWD header above. The 33R / 1k series resistors go between the Teensy socket rows (under the Teensy,
which sits ~8.5 mm up). There's an M3 hole in each corner.

Run order (KP = KiCad's python, `/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3`):

    python3 testhub/scripts/gen.py testhub
    $KP testhub/scripts/pcb.py testhub
    $KP testhub/scripts/route.py testhub /path/to/freerouting-cli    # v2.6.0, ~1 min here
    $KP testhub/scripts/silk.py testhub
    python3 testhub/scripts/fab.py testhub

route.py is the adapter's with three additions. It pre-routes each radio's DCC switch node as one locked top-layer
track. Afterwards, `_dedupe.py` removes the duplicate and zero-length segments and the stray one-layer vias that
Freerouting's repeated rounds leave behind. **Once the .kicad_pcb is hand-edited, stop running pcb.py and route.py.**
silk.py and fab.py are the adapter's with this board's labels and project name. silk.py only touches silk (stop
running it once the silk is hand-tuned). It leaves 30 references off, mostly the series resistors under the Teensy,
which can't be seen once the Teensy is fitted; they're all on the assembly PDFs. The pointer silhouette goes on the
front left of the Teensy, 24 mm wide (`../scripts/silk_art.py`, shared with the adapter). fab.py gates on DRC and writes
`fab/gerbers/`, `fab/racelink_testhub_gerbers.zip`, a CPL for each JLC BOM (basic: 46 parts, all: 61) and top/bottom
assembly PDFs. Re-run fab.py after any board change, including hand edits.

DRC 2026-12-14: 0 unconnected; no clearance, width or dangling-track errors; board pads match expected_nets.json
(252/252). The only DRC item is one starved thermal on a Teensy GND socket pin (A1 pad 34), which the
In1 GND plane connects anyway; fab.py accepts it.

DC/DC (2026-12-14): pcb.py places each radio's inductors and DECR/DECD caps before its supply caps. Every
DCC/DECR/DCCD/DECD net is on the top layer with no vias: DCC 1.75 mm, DECR 3.5, DCCD 3.7-4.0, DECD 4.7 (the
adapter is 2.7 / 5.6 / 2.6 / 6.1). Freerouting reports 4 GND connections it can't route;
the pours and stitching vias make them, and DRC confirms.

## Pin map

| Function | Radio A (Teensy) | Radio B (Teensy) | nRF5340 pin (same as adapter) | Series R |
|---|---|---|---|---|
| I2S MCK | 23 MCLK1 | 33 MCLK2 | P0.12 | 33R |
| I2S BCLK | 21 BCLK1 | 4 BCLK2 | P0.11 | 33R |
| I2S LRCK | 20 LRCLK1 | 3 LRCLK2 | P0.10 | 33R |
| Teensy -> radio audio | 7 OUT1A | 2 OUT2 | P0.08 (SDIN) | 33R |
| Radio -> Teensy audio | 8 IN1 | 5 IN2 | P0.09 (SDOUT) | 33R |
| UART (Teensy TX -> radio RX) | 1 TX1 | 14 TX3 | P0.26 | 1k |
| UART (radio TX -> Teensy RX) | 0 RX1 | 15 RX3 | P0.25 | 1k |
| nRESET (drive low / hi-Z) | 26 | 36 | RESET | 1k |
| BOOT (low at reset = MCUboot recovery) | 27 | 37 | P0.15 | 1k |
| PTT (simulated button) | 28 | 38 | P0.14 | 1k |
| SYNC (latency marker) | 29 | 39 | P0.13 | 1k |
| LDO enable (100k pull-up, radio on by default) | 30 | 40 | — | — |

Each radio also has a PDM mic header, J4 (radio A) and J5 (radio B): a 1x4 2.54 mm header with 3V3 (that radio's
own rail, so the mic power-cycles with it), CLK, DAT and GND, in the pin order of common PDM mic breakouts. CLK is
nRF5340 P0.16 through a 33R (R35 / R40), DAT is P0.17. The Teensy isn't connected to them. Set the mic's L/R select
on the mic board, and configure the nRF5340 PDM peripheral on P0.16 / P0.17.

On each radio, LEDs sit on P0.31 (green, status) and P1.11 (red, link), and each radio has its own 10-pin Cortex SWD
header (J1, J2). The I2S and UART pins match the adapter, so adapter firmware runs here with a board overlay.

J3 is an expansion header: +3V3T, I2C (Wire SDA 18 / SCL 19, 4.7k pull-ups), Serial4 (RX4 16 / TX4 17), D22, D41 and GND.
It's for a later codec or INA226 add-on.

## Power
- The Teensy is powered from its USB and feeds the hub from VIN (leave the VUSB-VIN pad joined).
- Each radio has its own LP5907-3.3 running from VIN (U2, U4). To measure a radio's current, cut its solder jumper
  (JP1 for A, JP2 for B) and connect a PPK2 or ammeter between the THT pads (TP1/TP2 for A, TP3/TP4 for B).
- The Teensy power-cycles a radio by pulling its EN pin low. **First set that radio's Teensy pins to inputs**: the
  series resistors limit back-powering, but don't rely on them.

## Open items
- In the JLC order, make sure vias are tented: about 15 vias per radio sit under the module's LGA pads (the adapter
  has the same).
- Decide in firmware which side is the I2S master (either side can drive MCK).
- The Teensy socket footprint (`lib/testhub.pretty/Teensy41_Socket`) is generated from the PJRC pinout (0.6 in row
  spacing). Check it against a real Teensy before ordering.
  MDBT53V (C6300378) and the green LED (C72043) show 0 JLC stock, so on the "all" BOM they need global sourcing or
  hand-soldering, as on the adapter.
- The Teensy itself and its two 1x24 sockets aren't on any JLC BOM: buy them from PJRC/DigiKey and hand-solder the sockets.
- DigiKey / Mouser / Newark BOMs: `fab/racelink_testhub_BOM_<DigiKey|Mouser|Newark>.csv` (hand-solder parts, including the two
  Samtec SSW-124-01-G-S sockets and a Teensy 4.1 line to buy from PJRC) and `..._all.csv` (every fitted part). Quantity per
  board; distributor stock not checked.
