#!/usr/bin/env python3
"""Easyduino agreement check: the RP2040 design in wyred against the real board.

GATE-WIRED: ``run_gate.py`` runs this with the other board-agreement probes.
Also runnable by hand:

    python3 wyred-examples/easyduino_agreement.py

The designs live in ``easyduino_corpus/``, outside the main corpus, so this
script emits them itself into a temporary tree. Then:

  1. the harness gate and the audit must both accept the whole tree, which
     includes the ESP32-S3 version (it has no real board to agree with);
  2. ``easyduino_rp2040_reva`` must have the real board's circuit, read from
     Easyduino_RP2040.kicad_pcb: the same grouping of pins into nets, no pin
     wired on one side only, the same part values, and no component missing
     except those listed in ABSENT with a reason;
  3. broken copies must be REJECTED by the same test: one written in wyred
     source (``easyduino_rp2040_broken``, a legal circuit with two pins
     exchanged) and three made here by editing the emitted netlist.

The PCB and the schematic are separate files. The design was written from the
schematic; the PCB is what this check holds it to.
"""

from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import watchy_agreement as probe           # shared report + harness imports
from watchy_agreement import HARNESS, HERE, THIRD_PARTY, WORKSPACE

import kicad_adapter                       # noqa: E402  (path set by probe)
import schema                              # noqa: E402

BOARD_DIR = THIRD_PARTY / "easyduino" / "Raspberry Pi Pico 2040"
CORPUS = HERE / "easyduino_corpus"
ENGINE = WORKSPACE / "wyred"
KICAD_SRC = Path(os.environ.get("WYRED_KICAD_SRC") or WORKSPACE / "wyred-kicad")
PARTS = WORKSPACE / "wyred-parts"
AUDIT_SRC = WORKSPACE / "wyred-audit" / "src"

# On the real board, not in the design, and why.
ABSENT = {ref: "mounting hole: no pins, nothing is bought or placed"
          for ref in ("H1", "H2", "H3", "H4")}

# Recorded results; the check fails if any gets worse.
OVERLAP_FLOOR = 0.9385            # 61 of 65; the other 4 are ABSENT
MIN_SHARED_PINS = 224             # every wired pin of those 61 parts


# This board file is in the KiCad 10 format. The harness's own reader finds no
# nets in it, and then reports perfect agreement over zero shared pins; the
# reader in wyred-kicad knows the format. MIN_SHARED_PINS guards against both.
_READ_BOARD = """
import json, sys
from wyred_kicad import pcb_extract, schema
json.dump(schema.to_json(pcb_extract.extract_pcb(sys.argv[1])), sys.stdout)
"""


def _read_board(path):
    env = dict(os.environ, PYTHONPATH=str(KICAD_SRC))
    res = subprocess.run([sys.executable, "-c", _READ_BOARD, str(path)],
                         env=env, capture_output=True, text=True)
    if res.returncode != 0:
        raise SystemExit("cannot read %s:\n%s" % (path, res.stderr))
    return schema.from_json(json.loads(res.stdout))


def _tool(label, argv, src) -> int:
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(src)] + [p for p in [env.get("PYTHONPATH")] if p])
    with tempfile.TemporaryDirectory(prefix="wyred-easyduino-cwd.") as cwd:
        res = subprocess.run([sys.executable] + [str(a) for a in argv],
                             cwd=cwd, env=env, capture_output=True, text=True)
    print("[%s] %s" % ("ok" if res.returncode == 0 else "FAIL", label))
    if res.returncode != 0:
        print(res.stdout + res.stderr)
    return res.returncode


def _wired_pins(graph):
    """Every (refdes, pin) that shares a net with at least one other pin."""
    return {tuple(node) for net in graph.nets if len(net.nodes) > 1
            for node in net.nodes}


def problems(mine, board):
    """Every way ``mine`` fails to be the board's circuit. Empty == same."""
    out = []
    r = kicad_adapter.compare(mine, board)
    _rows, pairs = probe._mismatched_pairs(mine, board)
    if pairs:
        out.append("%d pin pair(s) joined on one side and not on the other"
                   % pairs)
    if "%.4f" % r["component_overlap"] < "%.4f" % OVERLAP_FLOOR:
        out.append("component overlap %.4f is below the recorded %.4f"
                   % (r["component_overlap"], OVERLAP_FLOOR))
    if r["shared_node_count"] < MIN_SHARED_PINS:
        out.append("%d shared pins, recorded %d"
                   % (r["shared_node_count"], MIN_SHARED_PINS))
    for ref in r["components_only_in_a"]:
        out.append("%s is not on the board" % ref)
    for ref in r["components_only_in_b"]:
        if ref not in ABSENT:
            out.append("%s is on the board, not in the design, and has no "
                       "reason listed" % ref)
    values = {c.refdes: c.value for c in board.components}
    kinds = {c.refdes: c.kind for c in mine.components}
    wired_a, wired_b = _wired_pins(mine), _wired_pins(board)
    for ref, pin in sorted(wired_a - wired_b):
        if ref in values:
            out.append("%s.%s is wired in the design only" % (ref, pin))
    for ref, pin in sorted(wired_b - wired_a):
        if ref in kinds:
            out.append("%s.%s is wired on the board only" % (ref, pin))
    for c in mine.components:
        # the board's test pads carry no value text
        if c.refdes in values and c.kind != "test_point" \
                and c.value != values[c.refdes]:
            out.append("%s is %r in the design, %r on the board"
                       % (c.refdes, c.value, values[c.refdes]))
    return out


def _wrong_parts(l2):
    """The database records the design names, against those that wyred-parts
    found on the real board (imports/easyduino-rp2040.map.json)."""
    real = json.loads((PARTS / "imports" / "easyduino-rp2040.map.json")
                      .read_text())["parts"]
    out = []
    for c in l2["components"]:
        want = real[c["refdes"]]
        if c.get("part") != want["part"]:
            out.append("%s is %s in the design, %s on the board"
                       % (c["path"], c.get("part"), want["part"]))
        if c.get("footprint", want["footprint"]) != want["footprint"]:
            out.append("%s has footprint %s, the board %s"
                       % (c["path"], c["footprint"], want["footprint"]))
        if not c.get("part") and not c.get("footprint"):
            out.append("%s names neither a part nor a footprint" % c["path"])
    return out


def _swap(graph, a, b):
    g = copy.deepcopy(graph)
    for net in g.nets:
        net.nodes = [b if tuple(n) == a else a if tuple(n) == b else n
                     for n in net.nodes]
    return g


def _broken_copies(mine):
    yield "USB data pair crossed at the chip's resistors", _swap(
        mine, ("R4", "2"), ("R5", "2"))
    g = copy.deepcopy(mine)
    for net in g.nets:
        net.nodes = [n for n in net.nodes if tuple(n) != ("U2", "19")]
    yield "one ground pin (TESTEN) left open", g
    g = copy.deepcopy(mine)
    g.components = [c for c in g.components if c.refdes != "C12"]
    for net in g.nets:
        net.nodes = [n for n in net.nodes if n[0] != "C12"]
    yield "one capacitor missing", g


def main() -> int:
    bad = 0
    with tempfile.TemporaryDirectory(prefix="wyred-easyduino.") as tmp:
        out = Path(tmp) / "out"
        print("== easyduino_corpus: emit, then the existing checks ==")
        rc = _tool("emit", ["-m", "wyred.emit", "--corpus-dir", CORPUS,
                            "--out", out, "--parts-db", PARTS / "db"],
                   ENGINE / "src")
        if rc != 0:
            print("AGREEMENT GATE: FAIL (nothing emitted)")
            return 1
        bad += _tool("harness gate", [
            HARNESS / "gate.py", "--tree", out, "--corpus-dir", CORPUS,
            "--engine-src", ENGINE / "src"], HARNESS) != 0
        bad += _tool("audit", [
            "-m", "wyred_audit", "--tree", out, "--corpus-dir", CORPUS,
            "--engine-src", ENGINE, "--parts-db", PARTS / "db"],
            AUDIT_SRC) != 0
        print()
        probe.OUT = out
        mine = probe._load_emitted("easyduino_rp2040_reva")
        broken = probe._load_emitted("easyduino_rp2040_broken")
        wrong_parts = _wrong_parts(json.loads(
            (out / "easyduino_rp2040_reva.l2.json").read_text()))

        board = _read_board(BOARD_DIR / "Easyduino_RP2040.kicad_pcb")
        probe._report("board (wyred-kicad, Easyduino_RP2040.kicad_pcb)",
                      mine, board)
        cli = kicad_adapter.find_kicad_cli()
        if cli is None:
            print("== schematic (kicad-cli) ==\n  %s\n"
                  % kicad_adapter.UNAVAILABLE_NOTE)
        else:
            sch = kicad_adapter.sch_netlist(
                str(BOARD_DIR / "Easyduino_RP2040.kicad_sch"), kicad_cli=cli)
            probe._report("schematic (kicad-cli sch export netlist)",
                          mine, sch)

        sources = ["easyduino_corpus/%s.py" % n for n in (
            "easyduino_rp2040", "lib_board", "lib_rp2040", "kit", "refdes")]
        probe._efficiency("Easyduino RP2040, all source", sources,
                          "easyduino_rp2040_reva")
        probe._efficiency("Easyduino RP2040, board file only", sources[:1],
                          "easyduino_rp2040_reva")
        probe._efficiency("ESP32-S3 version, what it adds",
                          ["easyduino_corpus/easyduino_esp32s3.py",
                           "easyduino_corpus/lib_esp32s3.py"],
                          "easyduino_esp32s3")

    print("== absent from the design, with the reason ==")
    for ref, why in sorted(ABSENT.items()):
        print("  %s: %s" % (ref, why))

    found = problems(mine, board) + wrong_parts
    print("\n== differences from the board: %d ==" % len(found))
    for f in found:
        print("  %s" % f)
    bad += bool(found)

    print("\n== broken copies, each must be rejected ==")
    copies = [("easyduino_rp2040_broken (wyred source)", broken)]
    copies += list(_broken_copies(mine))
    for what, graph in copies:
        why = problems(graph, board)
        print("  [%s] %s -> %s" % ("ok" if why else "FAIL", what,
                                   why[0] if why else "ACCEPTED"))
        bad += not why

    print("AGREEMENT GATE: %s" % ("FAIL" if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
