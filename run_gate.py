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
             run iff the ground-truth files the probes read are present
             (content-based check: an unmaterialized/empty wyred-t9y
             view fails it and triggers the loud SKIP banner); before
             the probes run, the ground-truth revision is pinned on
             stdout (wyred-t9y HEAD or 'uncommitted', per-submodule
             SHAs, cm4io zip sha256); each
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
import json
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

# Probe-readiness is CONTENT-based, not directory-based: third-party may be
# a symlink into a wyred-t9y checkout whose view/ has not been materialized
# yet (or was wiped), in which case the directory can exist but be empty.
# Judge readiness by the ground-truth files the probes actually read, so an
# unmaterialized view triggers the loud SKIP banner instead of confusing
# probe failures.
PROBE_REQUIRED_FILES = (
    THIRD_PARTY / "watchy" / "Watchy.kicad_pcb",
    THIRD_PARTY / "libre-solar-mppt-2420-hc" / "kicad"
    / "mppt-2420-hc.kicad_pcb",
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


def _skip_probes_warning(missing) -> None:
    bang = "!" * 72
    print(bang)
    print("!!! SKIPPED: board-agreement probes (stage 4)")
    print("!!! third-party ground-truth tree not usable at:")
    print("!!!     %s" % THIRD_PARTY)
    print("!!! required ground-truth files missing:")
    for p in missing:
        print("!!!     %s" % p)
    print("!!! (unmaterialized wyred-t9y view? run `python3 materialize.py`")
    print("!!!  in the wyred-t9y checkout, or set WYRED_THIRD_PARTY)")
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


def _print_ground_truth_pin() -> None:
    """Audit-trail pin: one or two lines naming exactly which revision of
    the ground truth the agreement probes are about to measure against.

    The third-party tree is normally a wyred-t9y `view/` (materialized,
    manifest-verified); pin it by the wyred-t9y HEAD if committed (else
    'uncommitted'), each pinned submodule SHA, and the manifest's cm4io
    zip sha256 (cm4io is download-on-materialize, so the zip hash IS its
    revision).  Prints a single fallback line if the tree is not a
    wyred-t9y view.
    """
    root = THIRD_PARTY.resolve().parent          # wyred-t9y repo = view/..
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        print("[ground-truth] %s (not a wyred-t9y view: no manifest.json "
              "to pin a revision from)" % THIRD_PARTY, flush=True)
        return

    def _git(*gargs) -> str:
        try:
            res = subprocess.run(["git", "-C", str(root)] + list(gargs),
                                 capture_output=True, text=True)
        except OSError:
            return ""
        return res.stdout.strip() if res.returncode == 0 else ""

    head = _git("rev-parse", "HEAD")
    if head:
        rev = head + ("+dirty" if _git("status", "--porcelain") else "")
    else:
        rev = "uncommitted"
    try:
        cm4io = json.loads(manifest_path.read_text())[
            "designs"]["rpi-cm4io"]["source"]["zip_sha256"]
    except (ValueError, KeyError):
        cm4io = "unknown"
    pins = []
    for line in _git("submodule", "status").splitlines():
        parts = line.strip().lstrip("+-U").split()
        if len(parts) >= 2:
            pins.append("%s@%s" % (Path(parts[1]).name, parts[0][:12]))
    print("[ground-truth] wyred-t9y @ %s; cm4io zip sha256=%s"
          % (rev, cm4io))
    print("[ground-truth] pins: %s" % " ".join(pins), flush=True)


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

        missing = [p for p in PROBE_REQUIRED_FILES if not p.is_file()]
        if not missing:
            _print_ground_truth_pin()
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
            _skip_probes_warning(missing)
            probes_note = ("board-agreement probes SKIPPED "
                           "(third-party ground truth absent)")

    total = time.monotonic() - t_all
    print("-" * 72)
    for label, dt in timings:
        print("  %-42s %6.2fs" % (label, dt))
    print("  %-42s %6.2fs" % ("total", total))
    print("RUN_GATE: PASS (%s)" % probes_note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
