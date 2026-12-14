#!/usr/bin/env python3
"""Fab outputs for JLCPCB from the routed board.

Run after any board change (plain python3, it only calls kicad-cli):
    python3 scripts/fab.py .

Writes under fab/:
  gerbers/                        Gerbers and Excellon drills, set up as JLC's KiCad guide asks: Protel extensions,
                                  no X2 or netlist attributes, soldermask subtracted from silk; drills in mm, decimal,
                                  PTH and NPTH in separate files, J2's slots in alternate drill mode, Gerber X2 map
  <proj>_gerbers.zip              the gerbers/ folder, zipped for upload
  <proj>_CPL_JLC.csv              placement for the parts on <proj>_BOM_JLC.csv (the Basic parts JLC fits)
  <proj>_assembly_top.pdf         fab layer: outlines, pads and refs at 1.8:1 (fits A4), for hand-soldering
  <proj>_assembly_bottom.pdf      the same for the back, mirrored (seen from the back)

It stops before writing anything if DRC finds unconnected items or any violation other than silkscreen notes and
the starved thermals on the QFN thermal vias. Everything uses KiCad's absolute origin, so the Gerbers, drills and
CPL line up.
"""
import csv, json, os, shutil, subprocess, sys, tempfile, zipfile

CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
PROJ = "wireless_headset_adapter"
PCB = f"{ROOT}/{PROJ}.kicad_pcb"
FAB = f"{ROOT}/fab"
GER = f"{FAB}/gerbers"
LAYERS = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"
# DRC findings that don't stop a fab run: silkscreen cosmetics, and the thermal reliefs KiCad can't fit round the
# 0.2 mm vias in the QFN thermal pads (those pads are solid to GND anyway)
ALLOWED = {"silk_edge_clearance", "silk_overlap", "silk_over_copper", "starved_thermal"}
# JLC's library footprints sometimes sit at a different rotation from KiCad's. Add a footprint here (degrees added
# to KiCad's rotation) only after JLC's placement preview shows it wrong. None needed so far: R/C have no
# orientation, and D3 (LED) is the only polarized JLC part.
ROT_FIX = {}


def run(*args):
    r = subprocess.run([CLI, *args], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"kicad-cli {args[0]} {args[1]} {args[2]} failed:\n{r.stdout}\n{r.stderr}")
    return r.stdout


tmp = tempfile.mkdtemp()

# --- DRC gate ---
run("pcb", "drc", "--format", "json", "--severity-all", "--refill-zones", "-o", f"{tmp}/drc.json", PCB)
drc = json.load(open(f"{tmp}/drc.json"))
counts = {}
for v in drc["violations"]:
    counts[v["type"]] = counts.get(v["type"], 0) + 1
bad = {k: n for k, n in counts.items() if k not in ALLOWED}
print("DRC:", len(drc["unconnected_items"]), "unconnected;", counts or "clean")
if drc["unconnected_items"] or bad:
    sys.exit(f"DRC must be clean before fab outputs (blocking: {bad or ''} {len(drc['unconnected_items'])} unconnected)")

# --- Gerbers and drills ---
shutil.rmtree(GER, ignore_errors=True)
os.makedirs(GER)
run("pcb", "export", "gerbers", "-o", GER + "/", "-l", LAYERS, "--no-x2", "--no-netlist", "--subtract-soldermask",
    "--check-zones", PCB)
run("pcb", "export", "drill", "-o", GER + "/", "--format", "excellon", "--drill-origin", "absolute",
    "--excellon-units", "mm", "--excellon-zeros-format", "decimal", "--excellon-oval-format", "alternate",
    "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2", PCB)
for f in os.listdir(GER):
    if f.endswith(".gbrjob"): os.remove(f"{GER}/{f}")      # JLC doesn't use the job file
files = sorted(os.listdir(GER))
zpath = f"{FAB}/{PROJ}_gerbers.zip"
with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
    for f in files:
        z.write(f"{GER}/{f}", f)
print(f"gerbers: {len(files)} files -> {os.path.relpath(zpath, ROOT)}")

# --- CPL for the JLC-placed parts ---
jlc = []
for row in csv.DictReader(open(f"{FAB}/{PROJ}_BOM_JLC.csv")):
    jlc += [d.strip() for d in row["Designator"].split(",")]
run("pcb", "export", "pos", "-o", f"{tmp}/pos.csv", "--format", "csv", "--units", "mm", "--side", "both", PCB)
pos = {r["Ref"]: r for r in csv.DictReader(open(f"{tmp}/pos.csv"))}
missing = [d for d in jlc if d not in pos]
if missing:
    sys.exit(f"JLC BOM parts not on the board: {missing}")
cpl = f"{FAB}/{PROJ}_CPL_JLC.csv"
with open(cpl, "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for d in sorted(jlc, key=lambda s: (s.rstrip("0123456789"), int(s[len(s.rstrip("0123456789")):]))):
        p = pos[d]
        rot = (float(p["Rot"]) + ROT_FIX.get(p["Package"], 0)) % 360
        w.writerow([d, f'{float(p["PosX"]):.4f}mm', f'{float(p["PosY"]):.4f}mm',
                    "Top" if p["Side"] == "top" else "Bottom", f"{rot:g}"])
print(f"CPL: {len(jlc)} parts -> {os.path.relpath(cpl, ROOT)}")

# --- assembly drawings for hand-soldering ---
for side, layer, extra in (("top", "F.Fab", []), ("bottom", "B.Fab", ["--mirror"])):
    out = f"{FAB}/{PROJ}_assembly_{side}.pdf"
    # values left off: long part numbers (OPA1622IDRCR, TLV320AIC3204IRHBR) cover the parts; refs are inside each outline
    run("pcb", "export", "pdf", "--mode-single", "-o", out, "-l", f"{layer},Edge.Cuts", "--sp", "--ev", "--scale", "1.8",
        "--black-and-white", *extra, PCB)
    print("assembly:", os.path.relpath(out, ROOT))

shutil.rmtree(tmp)
