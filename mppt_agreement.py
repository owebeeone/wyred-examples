#!/usr/bin/env python3
"""MPPT 2420 HC encoding agreement + efficiency measurement (M4 probe).

GATE-WIRED (the R16/R25 lesson: out-of-gate probes are where defects
live): `run_gate.py` runs this script as stage 4 whenever the
third-party tree is present, and the run FAILS unless the measured
board agreement meets the recorded floors (component overlap >=
MPPT_OVERLAP_FLOOR, net-partition similarity printing as 1.000000,
zero disagreeing shared-node pairs). Also runnable manually:

    python3 wyred-examples/mppt_agreement.py

It compares out/mppt_2420_hc_reva.l2.json (the frozen rev-A emit — the
board-pinned artifact) against the board's TWO independent denotations:

  1. the LVS GOLDEN: pcb_extract on
     third-party/libre-solar-mppt-2420-hc/kicad/mppt-2420-hc.kicad_pcb, via
     kicad_adapter.compare (component-overlap Jaccard + net-partition Rand
     index over SHARED (refdes, pin) nodes). There is NO schematic engine
     for this board: the sheets are legacy EESchema v4 text, which kicad-cli
     cannot netlist headlessly (kicad_adapter refuses .sch by design), so
     the PCB extraction is the one machine-readable connectivity reference;
  2. the SHIPPED BOM CSVs (build/mppt-2420-hc_bom_*.csv) — a second,
     independently-authored component-set denotation: refdes-set agreement
     and per-refdes value agreement, with every exclusion and discrepancy
     enumerated verbatim (never netted off silently).

It then prints the encoding-efficiency numbers (authored L1+L2 lines /
tokens vs emitted netlist size, % generated).
"""

from __future__ import annotations

import csv
import io
import json
import os
import sys
import tokenize
from pathlib import Path

HERE = Path(__file__).resolve().parent          # wyred-examples/
WORKSPACE = HERE.parent                          # wyred-wz/

# Third-party ground-truth trees: WYRED_THIRD_PARTY env override, else the
# workspace tree (same pattern as wyred-harness/harness/pcb_extract.py).
THIRD_PARTY = Path(os.environ.get("WYRED_THIRD_PARTY")
                   or WORKSPACE / "third-party")
MPPT = THIRD_PARTY / "libre-solar-mppt-2420-hc"

# Harness adapters (kicad_adapter, pcb_extract, schema): flat modules on
# sys.path, ga019-style; WYRED_HARNESS_SRC override, else sibling checkout.
HARNESS = Path(os.environ.get("WYRED_HARNESS_SRC")
               or WORKSPACE / "wyred-harness" / "harness")

# Emitted artifacts (run_gate.py stage-1 output): WYRED_OUT_DIR override,
# else ./out .
OUT = Path(os.environ.get("WYRED_OUT_DIR") or HERE / "out")

sys.path.insert(0, str(HARNESS))

import kicad_adapter                      # noqa: E402
import pcb_extract                        # noqa: E402
import schema                             # noqa: E402

# Recorded agreement floors (gate-wired): the values this probe itself
# measured and printed for the frozen rev-A emit vs the LVS golden (the
# board PCB). The floors are the PRINTED figures (component_overlap at
# %.4f — the raw Jaccard is 169/172 = 0.98255..., which prints as 0.9826
# — and net_partition_similarity at %.6f), so the gate compares at
# printed precision.
MPPT_OVERLAP_FLOOR = 0.9826          # component_overlap, printed %.4f
MPPT_PARTITION_RECORDED = "1.000000"  # net_partition_similarity, %.6f
MPPT_DISAGREEING_PAIRS_MAX = 0       # disagreeing shared-node pairs


def _load_emitted(name: str):
    with open(OUT / ("%s.l2.json" % name)) as fh:
        return schema.from_json(json.load(fh))


def _mismatched_pairs(mine, board, limit=12):
    ba = kicad_adapter._node_blocks(mine)
    bb = kicad_adapter._node_blocks(board)
    shared = sorted(set(ba) & set(bb))
    net_a = {i: n.name for i, n in enumerate(mine.nets)}
    net_b = {i: n.name for i, n in enumerate(board.nets)}
    buckets = {}
    for i in range(len(shared)):
        for j in range(i + 1, len(shared)):
            u, v = shared[i], shared[j]
            same_a = ba[u] == ba[v]
            same_b = bb[u] == bb[v]
            if same_a != same_b:
                key = (net_a[ba[u]], net_a[ba[v]], net_b[bb[u]],
                       net_b[bb[v]], same_a)
                buckets.setdefault(key, []).append((u, v))
    rows = sorted(buckets.items(), key=lambda kv: -len(kv[1]))
    return rows[:limit], sum(len(v) for v in buckets.values())


def _report_pcb(mine):
    board = pcb_extract.extract_pcb(
        str(MPPT / "kicad" / "mppt-2420-hc.kicad_pcb"))
    r = kicad_adapter.compare(mine, board)
    print("== board (pcb_extract, mppt-2420-hc.kicad_pcb pads->nets) ==")
    print("  component_overlap        = %.4f" % r["component_overlap"])
    print("  net_partition_similarity = %.6f"
          % r["net_partition_similarity"])
    print("  shared_node_count        = %d" % r["shared_node_count"])
    print("  verdict                  = %s" % r["verdict"])
    for w in r["warnings"]:
        print("  WARNING: %s" % w)
    print("  only in emitted : %s" % (r["components_only_in_a"] or "-"))
    print("  only in board   : %s" % (r["components_only_in_b"] or "-"))
    ba = kicad_adapter._node_blocks(mine)
    bb = kicad_adapter._node_blocks(board)
    print("  emitted nodes not on the board: %d"
          % len(set(ba) - set(bb)))
    only_b = sorted(set(bb) - set(ba))
    print("  board nodes not in the emit   : %d  %s"
          % (len(only_b), [".".join(n) for n in only_b]))
    rows, total = _mismatched_pairs(mine, board)
    print("  disagreeing shared-node pairs : %d" % total)
    for (na1, na2, nb1, nb2, same_a), pairs in rows:
        how = ("joined by emitted, split by board (%r vs %r/%r)"
               % (na1, nb1, nb2)) if same_a else \
              ("split by emitted (%r/%r), joined by board (%r)"
               % (na1, na2, nb1))
        print("    %4d pair(s): %s   e.g. %s-%s"
              % (len(pairs), how,
                 ".".join(pairs[0][0]), ".".join(pairs[0][1])))
    print()
    print("  (no schematic engine exists for this board: the sheets are "
          "legacy\n   EESchema v4 text, not headlessly netlistable — the "
          "second denotation\n   below is the shipped BOM instead)")
    print()
    return r, total


def _norm(v: str) -> str:
    return v.strip().replace("µ", "u")


def _report_bom(graph_dict):
    """Component-set + per-refdes value agreement against the SHIPPED BOM
    CSVs (the board's second independent denotation)."""
    bom_rows = {}
    with open(MPPT / "build" / "mppt-2420-hc_bom_(hv_supply,can).csv",
              newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            for ref in row["References"].split():
                bom_rows[ref] = row
    with open(MPPT / "build" / "mppt-2420-hc_bom_mechanical.csv",
              newline="", encoding="utf-8") as fh:
        mech_rows = list(csv.DictReader(fh))

    mine = {c["refdes"]: c for c in graph_dict["components"]}
    bom_refs = set(bom_rows)
    my_refs = set(mine)
    shared = sorted(bom_refs & my_refs)
    bom_only = sorted(bom_refs - my_refs)
    mine_only = sorted(my_refs - bom_refs)
    bom_qty = sum(int(r["Quantity Per PCB"])
                  for r in {id(v): v for v in bom_rows.values()}.values())
    mech_qty = sum(int(r["Quantity Per PCB"]) for r in mech_rows)

    print("== shipped BOM CSVs (second independent denotation) ==")
    print("  BOM line items                 = %d electrical + %d "
          "mechanical (%d + %d units per PCB)"
          % (len({id(v) for v in bom_rows.values()}), len(mech_rows),
             bom_qty, mech_qty))
    print("  BOM refdes universe            = %d" % len(bom_refs))
    print("  emitted components             = %d" % len(my_refs))
    print("  shared refdes                  = %d" % len(shared))
    print("  BOM coverage                   = %d/%d = %.4f"
          % (len(shared), len(bom_refs), len(shared) / len(bom_refs)))
    print("  refdes-set Jaccard             = %d/%d = %.4f"
          % (len(shared), len(bom_refs | my_refs),
             len(shared) / len(bom_refs | my_refs)))
    print("  BOM-only refdes                = %s" % (bom_only or "-"))
    tps = [r for r in mine_only if r.startswith("TP")]
    hw = [r for r in mine_only if not r.startswith("TP")]
    print("  emit-only refdes               = %d testpoints (%s..%s) + "
          "board hardware %s" % (len(tps), tps[0] if tps else "-",
                                 tps[-1] if tps else "-", hw))
    mismatched = []
    for ref in shared:
        bv = _norm(bom_rows[ref]["Value"])
        mv = _norm(mine[ref]["value"])
        if bv != mv:
            mismatched.append((ref, bom_rows[ref]["Value"],
                               mine[ref]["value"]))
    print("  per-refdes value agreement     = %d/%d"
          % (len(shared) - len(mismatched), len(shared)))
    for ref, bv, mv in mismatched:
        print("    value differs on %-4s BOM=%r  emit(board PCB field)=%r"
              % (ref, bv, mv))
    print()


def _counts(path: Path):
    text = path.read_text()
    lines = [l for l in text.splitlines() if l.strip()]
    toks = [t for t in tokenize.generate_tokens(
                io.StringIO(text).readline)
            if t.type not in (tokenize.COMMENT, tokenize.NL,
                              tokenize.NEWLINE, tokenize.INDENT,
                              tokenize.DEDENT, tokenize.ENCODING,
                              tokenize.ENDMARKER)
            and not (t.type == tokenize.STRING
                     and t.string.startswith(('"""', "'''")))]
    return len(lines), len(toks)


def _efficiency(label, sources, artifact):
    g = json.load(open(OUT / ("%s.l2.json" % artifact)))
    comps = g["components"]
    nets = g["nets"]
    nodes = sum(len(n["nodes"]) for n in nets)
    gen = sum(1 for c in comps if not c["authored"])
    tl = tt = 0
    print("== efficiency: %s (%s) ==" % (label, artifact))
    for src in sources:
        l, t = _counts(HERE / src)
        tl += l
        tt += t
        print("  %-28s %4d non-blank lines, %5d code tokens" % (src, l, t))
    print("  authored total               %4d lines, %5d tokens" % (tl, tt))
    print("  emitted netlist              %d components + %d nets "
          "(%d connected pins)" % (len(comps), len(nets), nodes))
    print("  generated components         %d / %d  (%.0f%% of the netlist)"
          % (gen, len(comps), 100.0 * gen / len(comps)))
    print("  lines per emitted component  %.2f" % (tl / len(comps)))
    print()


def _gate(r_board, disagreeing) -> int:
    """The gate-wired verdict: measured board agreement vs the recorded
    floors. Returns the count of floor violations (0 == pass)."""
    failures = []
    if round(r_board["component_overlap"], 4) < MPPT_OVERLAP_FLOOR:
        failures.append("component_overlap %.4f < recorded floor %.4f"
                        % (r_board["component_overlap"],
                           MPPT_OVERLAP_FLOOR))
    if "%.6f" % r_board["net_partition_similarity"] \
            != MPPT_PARTITION_RECORDED:
        failures.append("net_partition_similarity %.6f != recorded %s"
                        % (r_board["net_partition_similarity"],
                           MPPT_PARTITION_RECORDED))
    if disagreeing > MPPT_DISAGREEING_PAIRS_MAX:
        failures.append("disagreeing shared-node pairs %d > recorded %d"
                        % (disagreeing, MPPT_DISAGREEING_PAIRS_MAX))
    for f in failures:
        print("FAIL mppt board agreement: %s" % f)
    if not failures:
        print("AGREEMENT GATE: PASS (component_overlap %.4f >= %.4f, "
              "net_partition_similarity %.6f == %s, "
              "disagreeing pairs %d <= %d)"
              % (r_board["component_overlap"], MPPT_OVERLAP_FLOOR,
                 r_board["net_partition_similarity"],
                 MPPT_PARTITION_RECORDED,
                 disagreeing, MPPT_DISAGREEING_PAIRS_MAX))
    else:
        print("AGREEMENT GATE: FAIL (%d floor violation(s))"
              % len(failures))
    return len(failures)


def main() -> int:
    mine = _load_emitted("mppt_2420_hc_reva")
    r_board, disagreeing = _report_pcb(mine)
    graph_dict = json.load(
        open(OUT / "mppt_2420_hc_reva.l2.json"))
    _report_bom(graph_dict)
    _efficiency("MPPT surface only (intent + refinement)",
                ["corpus/mppt_2420_hc.py"], "mppt_2420_hc_reva")
    _efficiency("MPPT encoding (surface + library)",
                ["corpus/mppt_2420_hc.py", "corpus/lib_mppt.py"],
                "mppt_2420_hc_reva")
    return 1 if _gate(r_board, disagreeing) else 0


if __name__ == "__main__":
    sys.exit(main())
