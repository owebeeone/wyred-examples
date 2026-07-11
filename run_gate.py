#!/usr/bin/env python3
"""wyred-examples run_gate — the recomposed end-to-end gate.

RunnerSplit.md's composition rule: ga019's "emit, then verify
everything" is recomposed at the PROCESS level, never by imports — this
thin driver runs

  1. EMIT    python3 -m wyred.emit --corpus-dir corpus --out out
             (the engine; artifacts land on disk and NOTHING after this
             stage consults in-memory engine state);
  2. GATE    python3 ../wyred-harness/harness/gate.py --tree out
             --corpus-dir corpus   (the verdict half: determinism, L1
             oracle, v3 stack, cross-path differential, XPATH
             counter-probe battery + lobotomy verdict);
  3. AUDIT   python3 -m wyred_audit --tree out --corpus-dir corpus
             --engine-src ../wyred   (the consumer-trust half: rebuild
             honesty, external-baseline re-derivation + tamper gates,
             lifecycle/connlock re-derivation, engine crosscheck);
  4. BOARD-AGREEMENT PROBES, GATE-WIRED (the R16/R25 lesson: out-of-gate
             probes are where defects live) —
             python3 watchy_agreement.py and python3 mppt_agreement.py,
             run iff the third-party ground-truth tree is present; each
             probe exits nonzero unless the agreement it measures meets
             its recorded floors (Watchy: component overlap >= 0.9535,
             net-partition 1.000000, 0 disagreeing pairs; MPPT:
             component overlap >= 0.9826, net-partition 1.000000, 0
             disagreeing pairs — the floors live IN the probes, next to
             what they measure). When the tree is absent the probes are
             SKIPPED with a loud warning naming exactly what was not
             verified — never silently.

as subprocesses over the shared artifact directory (./out by default),
failing on the FIRST nonzero exit. This driver imports nothing from
wyred, wyred-harness or wyred-audit; every stage meets the others only
at artifacts on disk.

Path resolution: the sibling checkouts (../wyred, ../wyred-harness,
../wyred-audit) relative to this file; the third-party tree honours a
WYRED_THIRD_PARTY env override (same pattern as
wyred-harness/harness/pcb_extract.py), else ../third-party.

Exit 0 iff every stage that ran passed.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent           # wyred-examples/
WORKSPACE = HERE.parent                           # wyred-wz/

ENGINE_SRC = WORKSPACE / "wyred" / "src"
ENGINE_REPO = WORKSPACE / "wyred"
GATE_PY = WORKSPACE / "wyred-harness" / "harness" / "gate.py"
HARNESS_SRC = WORKSPACE / "wyred-harness" / "harness"
AUDIT_SRC = WORKSPACE / "wyred-audit" / "src"
THIRD_PARTY = Path(os.environ.get("WYRED_THIRD_PARTY")
                   or WORKSPACE / "third-party")

PROBES = (
    ("watchy_agreement.py",
     "watchy_v1_reva.l2.json vs the real Watchy board "
     "(third-party/watchy: pcb_extract pads->nets + kicad-cli schematic)"),
    ("mppt_agreement.py",
     "mppt_2420_hc_reva.l2.json vs the Libre Solar MPPT 2420 HC board "
     "PCB (LVS golden) and shipped BOM CSVs "
     "(third-party/libre-solar-mppt-2420-hc)"),
)


def _run(label: str, argv, cwd: str, env_extra=None) -> float:
    """Run one stage as a subprocess; on nonzero exit, fail the run.

    Every stage gets absolute paths and runs from ``cwd`` — a NEUTRAL
    empty directory, so the interpreter's implicit sys.path[0] (the
    working directory) can never shadow the corpus package or the
    engine/harness/audit sources.
    """
    env = dict(os.environ)
    if env_extra:
        for k, v in env_extra.items():
            if k == "PYTHONPATH" and env.get("PYTHONPATH"):
                v = v + os.pathsep + env["PYTHONPATH"]
            env[k] = v
    cmd = [str(a) for a in argv]
    print("=" * 72)
    print("[%s] %s" % (label, " ".join(cmd)))
    print("=" * 72, flush=True)
    t0 = time.monotonic()
    rc = subprocess.run(cmd, cwd=cwd, env=env).returncode
    dt = time.monotonic() - t0
    print("[%s] exit=%d  (%.2fs)" % (label, rc, dt))
    print(flush=True)
    if rc != 0:
        print("RUN_GATE: FAIL at stage '%s' (exit %d)" % (label, rc))
        sys.exit(1)
    return dt


def _skip_probes_warning() -> None:
    bang = "!" * 72
    print(bang)
    print("!!! SKIPPED: board-agreement probes (stage 4)")
    print("!!! third-party ground-truth tree not present at:")
    print("!!!     %s" % THIRD_PARTY)
    print("!!! NOT VERIFIED against exogenous ground truth:")
    for script, what in PROBES:
        print("!!!   - %s: %s" % (script, what))
    print("!!! The emitted board artifacts passed the gate and audit but")
    print("!!! their agreement with the REAL boards' connectivity was NOT")
    print("!!! measured this run (recorded floors: Watchy overlap >=")
    print("!!! 0.9535, net-partition 1.000000; MPPT overlap >= 0.9826,")
    print("!!! net-partition 1.000000, 0 disagreeing pairs).")
    print(bang)
    print(flush=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="run_gate", description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--corpus-dir", default=str(HERE / "corpus"),
                    metavar="DIR", help="corpus package dir "
                    "(default: ./corpus)")
    ap.add_argument("--out", default=str(HERE / "out"), metavar="DIR",
                    help="shared artifact directory every stage meets at "
                         "(default: ./out)")
    args = ap.parse_args(argv)
    out = Path(args.out).resolve()
    corpus = Path(args.corpus_dir).resolve()
    py = sys.executable or "python3"

    for path, what in ((corpus, "corpus dir"), (ENGINE_SRC, "wyred engine"),
                       (GATE_PY, "wyred-harness gate"),
                       (AUDIT_SRC, "wyred-audit")):
        if not path.exists():
            print("RUN_GATE: setup error — %s not found at %s"
                  % (what, path))
            return 2

    t_all = time.monotonic()
    timings = []

    with tempfile.TemporaryDirectory(prefix="wyred-run-gate-cwd.") as cwd:
        timings.append(("1/4 emit (wyred)", _run(
            "1/4 emit (wyred)",
            [py, "-m", "wyred.emit", "--corpus-dir", corpus, "--out", out],
            cwd, env_extra={"PYTHONPATH": str(ENGINE_SRC)})))

        timings.append(("2/4 gate (wyred-harness)", _run(
            "2/4 gate (wyred-harness)",
            [py, GATE_PY, "--tree", out, "--corpus-dir", corpus,
             "--engine-src", ENGINE_SRC], cwd)))

        timings.append(("3/4 audit (wyred-audit)", _run(
            "3/4 audit (wyred-audit)",
            [py, "-m", "wyred_audit", "--tree", out, "--corpus-dir",
             corpus, "--engine-src", ENGINE_REPO],
            cwd, env_extra={"PYTHONPATH": str(AUDIT_SRC)})))

        if THIRD_PARTY.is_dir():
            probe_env = {"WYRED_THIRD_PARTY": str(THIRD_PARTY),
                         "WYRED_OUT_DIR": str(out),
                         "WYRED_HARNESS_SRC": str(HARNESS_SRC)}
            for script, _what in PROBES:
                label = "4/4 board agreement (%s)" % script
                timings.append((label, _run(
                    label, [py, HERE / script], cwd,
                    env_extra=probe_env)))
            probes_note = "board-agreement probes RAN and passed"
        else:
            _skip_probes_warning()
            probes_note = ("board-agreement probes SKIPPED "
                           "(third-party tree absent)")

    total = time.monotonic() - t_all
    print("-" * 72)
    for label, dt in timings:
        print("  %-42s %6.2fs" % (label, dt))
    print("  %-42s %6.2fs" % ("total", total))
    print("RUN_GATE: PASS (%s)" % probes_note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
