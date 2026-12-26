#!/usr/bin/env python3
"""Check the ESP32-C5 and ESP32-S31 boards: circuit, parts and finished copper.

    ../wyred-3d/.venv/bin/python run_radio_board_tests.py

Builds both from wyred source and the saved layouts, and reads the finished boards back with
KiCad. What a board must be comes from Espressif's documents, typed in here a second time, so
a mistake in the source does not hide itself. Needs what ``run_board_tests.py`` needs.
"""

from __future__ import annotations

import copy
import json
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import run_board_tests as tools
from run_board_tests import HERE, WORKSPACE, differences, ok, run

DB = WORKSPACE / "wyred-parts/db"
# ESP32-C5-DevKitC-1 schematic V1.2, page 2, J1 and J3; "-" is not connected there.
DEVKIT_C5 = {"left": "3V3 EN IO2 IO3 IO0 IO1 IO6 IO7 IO8 IO9 IO10 IO26 IO25 5V GND -".split(),
             "right": "GND TX0 RX0 IO24 IO23 IO15 IO27 IO4 IO5 - IO28 GND IO14 IO13 GND -".split()}
# What this board leaves open although the DevKitC-1 has a signal there: IO15 cannot be used
# with PSRAM, and wires on the USB lines would disturb the socket.
OPEN_C5 = {"IO15", "IO13", "IO14"}
#: class, circuit, module entry, start-up pins (table 4-1), boot pin, USB (D-, D+), aerial (mm)
BOARDS = {
    "esp32_c5": ("Esp32C5", "esp32_c5_board", "esp32-c5-wroom-1-n8r8",
                 "IO2 IO3 IO7 IO25 IO26 IO27 IO28", "IO28", ("IO13", "IO14"), 6.5),
    "esp32_s31": ("Esp32S31", "esp32_s31_board", "esp32-s31-wroom-1-n16r8v",
                  "IO36 IO37 IO60 IO61", "IO61", ("IO33", "IO34"), 6.0)}

NO_BODY = {"wyred:testpoint_pad"}                      # bare copper, nothing to draw

_READ = """
import json, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
b.BuildConnectivity()
at = lambda q: [pcbnew.ToMM(q.x), pcbnew.ToMM(q.y)]
prints = {f.GetReference(): f for f in b.GetFootprints()}
module = prints[sys.argv[2]]
edge = b.GetBoardEdgesBoundingBox()
copper = [t.GetBoundingBox() for t in b.GetTracks()]
print("PADS " + json.dumps({
    "pads": [(r, p.GetNumber(), p.GetNetname()) for r, f in prints.items() for p in f.Pads()],
    "open": b.GetConnectivity().GetUnconnectedCount(False),
    "widths": sorted({(t.GetNetname(), round(pcbnew.ToMM(t.GetWidth()), 3))
                      for t in b.GetTracks() if t.GetClass() == "PCB_TRACK"}),
    "ground_vias": sum(p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for p in module.Pads()),
    "module_top": min(at(q)[1] for g in module.GraphicalItems() if g.GetLayer() == pcbnew.F_Fab
                      and g.GetClass() == "PCB_SHAPE" for q in [g.GetBoundingBox().GetOrigin()]),
    "first_pad": min(at(p.GetBoundingBox().GetOrigin())[1] for p in module.Pads()),
    "edge_top": pcbnew.ToMM(edge.GetTop()),
    "copper_top": min(pcbnew.ToMM(c.GetTop()) for c in copper),
    "rows": {r: [[p.GetNumber(), p.GetNetname(), *at(p.GetPosition())] for p in prints[r].Pads()]
             for r in sys.argv[3:]},
    "texts": [[t.GetText(), *at(t.GetBoundingBox().GetCenter())] for t in b.GetDrawings()
              if t.GetClass() == "PCB_TEXT" and t.GetLayer() == pcbnew.B_SilkS]}))
"""


def joined(circuit):
    """{(path, pin number): net name}, and every net as [(path, pin function or number)]."""
    path = {c["refdes"]: c["path"] for c in circuit["components"]}
    name = {(c["path"], str(t["name"])): t.get("function") or str(t["name"])
            for c in circuit["components"] for t in c["terminals"]}
    of = {(path[r], str(p)): n["name"] for n in circuit["nets"] for r, p in n["nodes"]}
    return of, {n["name"]: [(path[r], name[path[r], str(p)]) for r, p in n["nodes"]]
                for n in circuit["nets"]}


def header(nets, of, side, count):
    """What each position of a header reaches, by the module's own pin name."""
    out = []
    for n in range(1, count + 1):
        net = of.get((side, str(n)))
        reach = [p for path, p in nets.get(net, []) if path == "core/module"]
        out.append("-" if net is None else {"GND": "GND", "+3V3": "3V3", "VSYS": "5V"}.get(net)
                   or (reach[0] if len(reach) == 1 else "?"))
    return out


def circuit_faults(circuit, startup, boot, usb):
    """What an engineer would look for on the schematic of a radio module."""
    of, nets = joined(circuit)
    value = {c["path"]: c["value"] for c in circuit["components"]}
    pin = {p: net for net, ends in nets.items() for path, p in ends if path == "core/module"}
    bad = []

    def between(a, b, kind):
        """Parts of this value with one end on each of two signals."""
        return sorted(path for path in value if value[path] == kind
                      and {of.get((path, "1")), of.get((path, "2"))} == {a, b})

    if len(between(pin["EN"], "+3V3", "10k")) != 1 or len(between(pin["EN"], "GND", "1uF")) != 1:
        bad.append("EN has not its 10k and 1uF")
    if len(between(pin[boot], "+3V3", "10k")) != 1:
        bad.append("the boot pin has no pull-up")
    for button, net in (("boot_button", pin[boot]), ("reset_button", pin["EN"])):
        if {of.get((button, "1")), of.get((button, "2"))} != {"GND", net}:
            bad.append("%s does not pull its pin to ground" % button)
    for wire, ends in zip(usb, ("D-", "D+")):
        line = [of[path, "2"] for path in value if value[path] == "33R" and of[path, "1"] == pin[wire]]
        if len(line) != 1 or {p for path, p in nets[line[0]] if path == "usb"} != {ends}:
            bad.append("%s does not reach the socket's %s through 33 ohm" % (wire, ends))
        elif len(between(line[0], "GND", "LESD5D5.0CT1G")) != 1:
            bad.append("%s has no surge diode" % ends)
    if len(between("VBUS", "GND", "LESD5D5.0CT1G")) != 1:
        bad.append("VBUS has no surge diode")
    for p in startup.split():
        extra = {path for path, _ in nets.get(pin.get(p), [])} - {"core/module", "left", "right"}
        if p == boot:
            extra -= {"boot_button", "core/module/r_boot"}
        if extra:
            bad.append("%s is read at start-up, but %s is on it" % (p, ", ".join(sorted(extra))))
    want = {"22uF": 1, "100nF": 1}
    for kind, least in want.items():
        if len([p for p in between("+3V3", "GND", kind) if p.startswith("core/")]) < least:
            bad.append("the module has no %s" % kind)
    return bad


def supply_faults(circuit, module):
    """The regulator gives the module's voltage and current, by the records of the parts."""
    def limits(link):
        maker, name = link.split("/")
        file = next((DB / "components" / maker).glob("*/%s.json" % name))
        return {r["name"]: r["value"] for r in json.loads(file.read_text())["limits"]}

    part = {c["path"]: c for c in circuit["components"]}
    ohms = {"100k": 100e3, "22.1k": 22.1e3}
    chip, coil, load = (limits(x) for x in (part["reg"]["part"], part["reg/coil"]["part"],
                                            "espressif/" + module))
    volts = chip["feedback_voltage"] * (1 + ohms[part["reg/r_top"]["value"]]
                                        / ohms[part["reg/r_low"]["value"]])
    # ripple in the coil at the highest input, 1.5 MHz: TI's equation in section 8.2.2.4
    ripple = volts * (1 - volts / 5.25) / (coil["inductance"] * 1.5e6)
    bad = []
    if not (load["supply_voltage_min"] < volts < load["supply_voltage_max"] and abs(volts - 3.3) < 0.05):
        bad.append("the supply is %.2f V" % volts)
    if min(chip["output_current"], coil["current_rating"]) < load["supply_current"]:
        bad.append("the regulator is too small")
    if load["supply_current"] + ripple / 2 > coil["saturation_current"] / 1.2:
        bad.append("the coil saturates")
    if not chip["input_voltage_min"] < 4.7 < 5.25 < chip["input_voltage_max"]:
        bad.append("the input voltage is out of range")
    return volts, bad


def light_on_start_up_pin(tmp):
    """Asking for it by name must be refused by the engine."""
    corpus = tmp / "corpus" / "easyduino_corpus"
    shutil.copytree(HERE / "easyduino_corpus", corpus, ignore=shutil.ignore_patterns("__pycache__"))
    (tmp / "wyred-parts").symlink_to(WORKSPACE / "wyred-parts")
    (corpus / "bad_light.py").write_text('''
from wyred import pin, Refinement, use
from easyduino_corpus.lib_board import Led
from easyduino_corpus.esp32_c5_board import RadioBoard
from easyduino_corpus.lib_esp32c5 import Esp32C5Core


class BadLight(RadioBoard, intent="bad_light"):
    core = use(Esp32C5Core)
    light = use(Led)


class BadLightChosen(Refinement, of="bad_light", emits="bad_light_chosen"):
    ops = (pin("light.drive", unit=5, pool_name="%s"),)
''' % "core.module.startup")
    done = run([sys.executable, "-m", "wyred.emit", "--corpus-dir", corpus, "--out", tmp / "bad",
                "--parts-db", DB])
    return done.returncode != 0 and "PIN_CONCEPT_REJECTED" in done.stdout, done.stdout[-600:]


def names(circuit, rows, texts):
    """Every header pin has its own name beside it: (how many, what is wrong)."""
    _, nets = joined(circuit)
    wrong, count = [], 0
    for ref, pins in rows.items():
        for number, net, x, y in pins:
            reach = [p for path, p in nets.get(net, []) if path == "core/module"]
            want = {"GND": "GND", "+3V3": "3.3V", "VSYS": "5V"}.get(net) or (reach[0] if reach else "NC")
            near = min((t for t in texts if abs(t[1] - x) < 6 and abs(t[2] - y) < 1.27),
                       key=lambda t: abs(t[2] - y), default=["nothing"])
            count += 1
            if near[0] != want:
                wrong.append("%s.%s: %s, not %s" % (ref, number, near[0], want))
    return count, wrong


def without_shape(made):
    """Footprints on a finished board that the 3D model can only draw as a plain box."""
    from wyred_3d import generate, models
    found = {p["library"] for p in made["footprints"].values()}
    scene = {"components": [{"id": n, "ref": n, "footprint": n} for n in found]}
    return found - set(models.choose(scene, generate.part_models()))


def one_board(python, source, emit, tmp):
    """Build and read one board. Everything it finds, for the caller to print in order."""
    name, circuit_name, module, startup, boot, usb, aerial = BOARDS[source]
    out = tmp / source
    done = run([sys.executable, "-W", "ignore", "-m", "wyred_layout", HERE / "boards" / (source + ".py"),
                "--circuit", emit / (circuit_name + ".l2.json"), "--parts-db", DB, "--out", out,
                "--saved", HERE / "boards/saved"])
    told = [(done.returncode == 0, "the board builds, with no error in KiCad\n     "
             + done.stdout.strip().replace("\n", "\n     "))]
    if done.returncode:
        return told
    circuit = json.loads((emit / (circuit_name + ".l2.json")).read_text())
    ref = {c["path"]: c["refdes"] for c in circuit["components"]}
    text = run([python, "-c", _READ, out / (name + ".kicad_pcb"), ref["core/module"], ref["left"],
                ref["right"]]).stdout
    found = json.loads(next(line for line in text.splitlines() if line.startswith("PADS "))[5:])
    count, bad = differences(circuit, found)
    told += [(not bad, "all %d connected pins are on the circuit's signals %s" % (count, bad or "")),
             (found["open"] == 0, "nothing is left unconnected (%d)" % found["open"])]
    supplies = {"VBUS", "VSYS", "+3V3", "reg.SW"}
    thin = [w for w in found["widths"] if w[1] < (0.5 if w[0] in supplies else 0.2)]
    told += [(not thin, "supply tracks are 0.5 mm wide or more, the others 0.2 %s" % (thin or "")),
             (found["ground_vias"] == 12, "the module's ground pads have 12 vias (%d)" % found["ground_vias"])]
    past = found["edge_top"] - found["module_top"]
    told.append((abs(past - aerial) < 0.15 and found["first_pad"] > found["edge_top"] + 0.5
                 and found["copper_top"] > found["edge_top"],
                 "the aerial's %.1f mm hang past the edge, with no copper there" % aerial))
    count, wrong = names(circuit, found["rows"], found["texts"])
    told.append((not wrong, "all %d header pins have their own name beside them %s" % (count, wrong or "")))
    faults = circuit_faults(circuit, startup, boot, usb)
    told.append((not faults, "reset, boot, USB, surge diodes and start-up pins are as Espressif asks %s"
                 % (faults or "")))
    boxes = without_shape(json.loads((out / (name + ".footprints.json")).read_text()))
    told.append((boxes <= NO_BODY, "every part has a shape in the 3D model %s"
                 % (sorted(boxes - NO_BODY) or "")))
    volts, bad = supply_faults(circuit, module)
    told.append((not bad, "the supply gives %.2f V, and enough current %s" % (volts, bad or "")))

    of, nets = joined(circuit)
    if source == "esp32_c5":
        want = {s: ["-" if p in OPEN_C5 else p for p in row] for s, row in DEVKIT_C5.items()}
        have = {s: header(nets, of, s, 16) for s in want}
        told.append((have == want, "both headers are in the order of Espressif's DevKitC-1"))
    else:
        have = header(nets, of, "left", 20) + header(nets, of, "right", 20)
        pins = [p["name"] for p in json.loads(
            (DB / ("components/espressif/esp/%s.json" % module)).read_text())["pins"][:40]]
        lost = set(pins) - set(have) - {"GND", "IO33", "IO34", "IO36"}
        told.append((not lost and "?" not in have and have.count("GND") == 4
                     and len(set(have)) == 37, "every pin at the module's edge is on a header once, but for "
                     "USB and IO36 %s" % (sorted(lost) or "")))

    # The checks above must be able to fail.
    def broken(change):
        other = copy.deepcopy(circuit)
        change(other)
        return other

    def swap(c):
        r = {x["path"]: x["refdes"] for x in c["components"]}
        a, b = [r["core/module/r_dp"], "2"], [r["core/module/r_dm"], "2"]
        for net in c["nets"]:
            net["nodes"] = [b if list(n) == a else a if list(n) == b else n for n in net["nodes"]]

    def load(c):
        r = {x["path"]: x["refdes"] for x in c["components"]}
        first = next(p for p in startup.split() if p != "IO36")
        net = next(n["name"] for n in c["nets"] if (("core/module", first) in nets[n["name"]]))
        for n in c["nets"]:
            n["nodes"] = [x for x in n["nodes"] if list(x) != [r["status_led/r"], "1"]]
            if n["name"] == net:
                n["nodes"].append([r["status_led/r"], "1"])

    def weak(c):
        next(x for x in c["components"] if x["path"] == "reg/r_low").update(value="100k")
    told += [(bool(circuit_faults(broken(swap), startup, boot, usb)), "crossed USB lines are caught"),
             (bool(circuit_faults(broken(load), startup, boot, usb)), "a light on a start-up pin is caught"),
             (bool(supply_faults(broken(weak), module)[1]), "a wrong feedback resistor is caught")]
    return told


def main() -> int:
    sys.path.insert(0, str(WORKSPACE / "wyred-kicad"))
    from wyred_kicad.boardbuild import find_bundled_python
    python = find_bundled_python()
    if python is None:
        print("!!! SKIPPED: KiCad is not installed, so no board was built or checked")
        return 0
    with tempfile.TemporaryDirectory(prefix="wyred-radio.") as tmp:
        tmp = Path(tmp)
        made = run([sys.executable, "-m", "wyred.emit", "--corpus-dir", "easyduino_corpus", "--out",
                    tmp / "emit", "--parts-db", DB])
        ok(made.returncode == 0, "the circuits compile")
        with ThreadPoolExecutor(3) as pool:
            light = pool.submit(light_on_start_up_pin, tmp)
            boards = {s: pool.submit(one_board, python, s, tmp / "emit", tmp) for s in BOARDS}
            for source, result in boards.items():
                print("== %s ==" % source)
                for good, what in result.result():
                    ok(good, what)
            good, text = light.result()
            ok(good, "asking for a light on a start-up pin is refused %s" % ("" if good else text))
    print("%s: %d failed" % ("FAIL" if tools.FAILED else "PASS", len(tools.FAILED)))
    return 1 if tools.FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
