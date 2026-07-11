#!/usr/bin/env python3
"""Watchy encoding agreement + efficiency measurement (M3 probe).

GATE-WIRED (the R16/R25 lesson: out-of-gate probes are where defects
live): `run_gate.py` runs this script as stage 4 whenever the
third-party tree is present, and the run FAILS unless the measured
board agreement meets the recorded floors (component overlap >=
WATCHY_OVERLAP_FLOOR, net-partition similarity printing as 1.000000).
Also runnable manually:

    python3 wyred-examples/watchy_agreement.py

It compares out/watchy_v1_reva.l2.json (the frozen rev-A emit — the
board-pinned artifact) against:

  1. the REAL board connectivity: pcb_extract on
     third-party/watchy/Watchy.kicad_pcb, via kicad_adapter.compare
     (component-overlap Jaccard + net-partition Rand index over SHARED
     (refdes, pin) nodes);
  2. kicad-cli's own schematic netlist of Watchy.kicad_sch (when kicad-cli
     is available; exit-code-judged, stderr ignored).

It then prints an HONEST gap list (components only on one side; every
shared node pair the two partitions classify differently, bucketed by
net), and the encoding-efficiency numbers (authored L1+L2 lines/tokens vs
emitted netlist size, % generated) for the Watchy encoding AND corpus #8.
"""

from __future__ import annotations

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
WATCHY = THIRD_PARTY / "watchy"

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
# measured and printed for the frozen rev-A emit vs the real board tree.
# The floors are the PRINTED figures (component_overlap at %.4f — the raw
# Jaccard is 82/86 = 0.95348..., which prints as 0.9535 — and
# net_partition_similarity at %.6f), so the gate compares at printed
# precision.
WATCHY_OVERLAP_FLOOR = 0.9535        # component_overlap, printed %.4f
WATCHY_PARTITION_RECORDED = "1.000000"  # net_partition_similarity, %.6f
WATCHY_DISAGREEING_PAIRS_MAX = 0     # disagreeing shared-node pairs


def _load_emitted(name: str):
    with open(OUT / ("%s.l2.json" % name)) as fh:
        return schema.from_json(json.load(fh))


def _mismatched_pairs(mine, board, limit=12):
    """Shared-node pairs the two partitions disagree on, summarized per
    (my-net, board-net) bucket."""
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


def _report(label, mine, other):
    r = kicad_adapter.compare(mine, other)
    print("== %s ==" % label)
    print("  component_overlap        = %.4f" % r["component_overlap"])
    print("  net_partition_similarity = %.6f"
          % r["net_partition_similarity"])
    print("  shared_node_count        = %d" % r["shared_node_count"])
    print("  verdict                  = %s" % r["verdict"])
    if r["warnings"]:
        for w in r["warnings"]:
            print("  WARNING: %s" % w)
    print("  only in emitted : %s" % (r["components_only_in_a"] or "-"))
    print("  only in %s: %s" % (label.split()[0],
                                r["components_only_in_b"] or "-"))
    rows, total = _mismatched_pairs(mine, other)
    print("  disagreeing shared-node pairs: %d" % total)
    for (na1, na2, nb1, nb2, same_a), pairs in rows:
        how = ("joined by emitted, split by board (%r vs %r/%r)"
               % (na1, nb1, nb2)) if same_a else \
              ("split by emitted (%r/%r), joined by board (%r)"
               % (na1, na2, nb1))
        print("    %4d pair(s): %s   e.g. %s-%s"
              % (len(pairs), how,
                 ".".join(pairs[0][0]), ".".join(pairs[0][1])))
    print()
    return r, total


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
    if round(r_board["component_overlap"], 4) < WATCHY_OVERLAP_FLOOR:
        failures.append("component_overlap %.4f < recorded floor %.4f"
                        % (r_board["component_overlap"],
                           WATCHY_OVERLAP_FLOOR))
    if "%.6f" % r_board["net_partition_similarity"] \
            != WATCHY_PARTITION_RECORDED:
        failures.append("net_partition_similarity %.6f != recorded %s"
                        % (r_board["net_partition_similarity"],
                           WATCHY_PARTITION_RECORDED))
    if disagreeing > WATCHY_DISAGREEING_PAIRS_MAX:
        failures.append("disagreeing shared-node pairs %d > recorded %d"
                        % (disagreeing, WATCHY_DISAGREEING_PAIRS_MAX))
    for f in failures:
        print("FAIL watchy board agreement: %s" % f)
    if not failures:
        print("AGREEMENT GATE: PASS (component_overlap %.4f >= %.4f, "
              "net_partition_similarity %.6f == %s, "
              "disagreeing pairs %d <= %d)"
              % (r_board["component_overlap"], WATCHY_OVERLAP_FLOOR,
                 r_board["net_partition_similarity"],
                 WATCHY_PARTITION_RECORDED,
                 disagreeing, WATCHY_DISAGREEING_PAIRS_MAX))
    else:
        print("AGREEMENT GATE: FAIL (%d floor violation(s))"
              % len(failures))
    return len(failures)


def main() -> int:
    mine = _load_emitted("watchy_v1_reva")

    board = pcb_extract.extract_pcb(str(WATCHY / "Watchy.kicad_pcb"))
    r_board, disagreeing = _report(
        "board (pcb_extract, Watchy.kicad_pcb pads->nets)", mine, board)

    cli = kicad_adapter.find_kicad_cli()
    if cli is None:
        print("== schematic (kicad-cli) ==\n  %s\n"
              % kicad_adapter.UNAVAILABLE_NOTE)
    else:
        sch = kicad_adapter.sch_netlist(str(WATCHY / "Watchy.kicad_sch"),
                                        kicad_cli=cli)
        _report("schematic (kicad-cli sch export netlist)", mine, sch)
        print("== cross-engine sanity: pcb_extract vs kicad-cli on the "
              "REAL board ==")
        r = kicad_adapter.compare(board, sch)
        print("  overlap=%.4f  similarity=%.6f  verdict=%s\n"
              % (r["component_overlap"], r["net_partition_similarity"],
                 r["verdict"]))

    _efficiency("Watchy encoding (L1 intent + L2 refinements + library)",
                ["corpus/watchy_v1.py", "corpus/lib_watchy.py"],
                "watchy_v1_reva")
    _efficiency("Watchy authored surface only (intent + refinements)",
                ["corpus/watchy_v1.py"], "watchy_v1_reva")
    _efficiency("corpus #8 three-phase bridge",
                ["corpus/intent_08_three_phase_bridge.py"],
                "intent_08_three_phase_bridge")
    return 1 if _gate(r_board, disagreeing) else 0


if __name__ == "__main__":
    sys.exit(main())
