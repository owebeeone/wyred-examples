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
  3b. TESTPLAN + BENCH-SEAM PROBES, GATE-WIRED (WyredPlanTestplan; the F1
             gate) — python3 run_testplan_probes.py. Re-emits the corpus into
             its OWN temp tree (never into out/, so the census goldens and the
             other stages are untouched), asserts the only-when-declared
             testplan invariant + byte-identical fixture reproduction + the
             elaboration/emit negatives + build determinism, and — closing F1 —
             drives the downstream wyred-bench consumer (wyred_bench.card +
             .compare, subprocess, PYTHONPATH -> wyred-bench/src) over the
             FRESHLY EMITTED watchy_v1_bench.testplan.json so the engine's FLAT
             signal expect shape and the bench reader can never drift silently
             again. Stage-when-present: a loud SKIP if the probe script or the
             goldens it guards are absent; the bench sub-check itself loud-SKIPs
             if the sibling wyred-bench checkout is absent.
  3c. PART IDENTITY, GATE-WIRED — python3 run_identity_tests.py builds small
             designs of its own and checks that every part has a lasting name,
             printed numbers stay put when a design changes, and a changed
             parts record stops a locked build.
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
             what they measure). easyduino_agreement.py joins them: it emits
             easyduino_corpus/ into its own temp tree, runs the harness gate
             and the audit on it, and holds the RP2040 design to the real
             Easyduino board (224 shared pins, 0 differences, four broken
             copies rejected). The Watchy PLACEMENT demonstration
             (WyredPlanPlacement 2.3) joins this same probe group with the
             same content-based readiness + ground-truth pin: watchy_
             placement_agreement.py emits the WatchyV1Placed intent
             (subclass of the golden watchy_v1) and measures
             watchy_v1_placed.placement.json against the real board's
             GEOMETRY (USB on the east edge, crystals near the MCU, LDO
             near the battery), then runs the all-codes-must-fire negative
             battery (every reserved PLACEMENT_* code, each doctoring
             caught). When the tree is absent the probes are SKIPPED with a
             loud warning naming exactly what was not verified — never
             silently.
  4b. SPICE OP-ORACLE POWER-TREE PROBE, GATE-WIRED (WyredPlanSpice 2.3) —
             grouped with the board-agreement probes because ngspice IS an
             exogenous ground truth. python3 run_spice_probe.py emits its OWN
             spice-modelled corpus (spice_probe/, a mirror of
             corpus/intent_02_power_tree.py) into a probe-private tree, has
             ngspice compute the DC operating point, and grades every declared
             rail with the harness op-oracle (VIN=12V, +5V=5V, +3V3=3.3V within
             ±2% sim tol) — AND proves the committed wrong-divider NEGATIVE
             (spice_power_tree_bad) fires SPICE_RAIL_OFF every run (a defect
             that stops being caught fails the run). It never lands artifacts
             in out/, so the census goldens and the other stages are untouched.
             Readiness is ngspice on PATH / WYRED_NGSPICE (the board-probe
             precedent): absent → a loud SKIP naming both the unverified rails
             and the unexercised negative, never a silent green.
  5. PLACEMENT-AGREEMENT ORACLE, GATE-WIRED (WyredPlanPlacement 2.2) — the
             stage AFTER the board-agreement probes and BEFORE the kicad
             round-trip, per WyredPlanIndex rule 3's canonical order (emit →
             gate → audit → board-agreement → placement-agreement → kicad
             round-trip). It scans the emitted tree for *.placement.json and,
             for each, measures the realized board against the declared
             near/edge/keepout/thermal/separation constraints via a subprocess
             to the harness checker (python3
             ../wyred-harness/harness/placement_agreement.py). Stage-when-
             present: a placement artifact whose realized board + role→refdes
             correspondence table are absent gets a loud SKIP banner naming what
             was not verified; when the corpus declares NO placement (today's
             case) no *.placement.json is emitted and the stage passes
             VACUOUSLY with a one-line note — this is what keeps today's gate
             green.
  6. KICAD ROUND-TRIP ORACLE, GATE-WIRED (WyredPlanKicadExport 2.2 — the
             last stage in the canonical order) —
             python3 kicad_roundtrip.py, run iff the sibling wyred-kicad
             checkout + its footprint map are present (content-based
             readiness, the probe precedent). For every emitted L2 it
             exports a KiCad netlist to a TEMP dir (never into out/),
             has KiCad's OWN engine realize it back into a board, and
             differences the re-extraction against the source L2 with an
             exact-partition bar (a KEXPORT_ROUNDTRIP_DISAGREE is a
             gate-red nonzero exit). When the wyred-kicad checkout is
             absent it is SKIPPED with a loud banner; when the KiCad
             toolchain is absent the round-trip degrades loudly
             (KEXPORT_TOOLCHAIN_UNAVAILABLE) rather than a silent green.
  7. BOARDS FROM SOURCE — run_board_tests.py with wyred-3d's own Python:
             builds the boards in boards/ from their saved positions and
             tracks and lets KiCad judge them. A loud SKIP without KiCad or
             that environment.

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
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent           # wyred-examples/
WORKSPACE = HERE.parent                           # wyred-wz/
BOARD_TESTS = HERE / "run_board_tests.py"
RADIO_BOARD_TESTS = HERE / "run_radio_board_tests.py"
BOARD_PYTHON = WORKSPACE / "wyred-3d" / ".venv" / "bin" / "python"

ENGINE_SRC = WORKSPACE / "wyred" / "src"
ENGINE_REPO = WORKSPACE / "wyred"
GATE_PY = WORKSPACE / "wyred-harness" / "harness" / "gate.py"
HARNESS_SRC = WORKSPACE / "wyred-harness" / "harness"
AUDIT_SRC = WORKSPACE / "wyred-audit" / "src"
THIRD_PARTY = Path(os.environ.get("WYRED_THIRD_PARTY")
                   or WORKSPACE / "third-party")

# --- Testplan + bench-seam probes stage (WyredPlanTestplan; the F1 gate) ------
# run_testplan_probes.py re-emits the golden corpus into its OWN temp tree
# (never into out/, so the census goldens and other stages are untouched),
# asserts the only-when-declared testplan invariant + byte-identical fixture
# reproduction + testplan negatives/determinism, and — the F1 gate — drives the
# downstream wyred-bench consumer (card + compare) over the FRESHLY EMITTED
# watchy_v1_bench.testplan.json so the engine-emitted signal expect shape and
# the bench reader can never drift silently again. Stage-when-present (the
# PROBE_REQUIRED_FILES precedent): a loud SKIP banner if the probe script or the
# goldens it guards against are absent. Composition is subprocess-only.
RUN_TESTPLAN_PROBES = HERE / "run_testplan_probes.py"
IDENTITY_TESTS = HERE / "run_identity_tests.py"
GOLDENS = WORKSPACE / "wyred-contract" / "goldens" / "ga019"

PROBES = (
    ("watchy_agreement.py",
     "watchy_v1_reva.l2.json vs the real Watchy board "
     "(third-party/watchy: pcb_extract pads->nets + kicad-cli schematic)"),
    ("mppt_agreement.py",
     "mppt_2420_hc_reva.l2.json vs the Libre Solar MPPT 2420 HC board "
     "PCB (LVS golden) and shipped BOM CSVs "
     "(third-party/libre-solar-mppt-2420-hc)"),
    ("easyduino_agreement.py",
     "easyduino_corpus (own temp tree): harness gate + audit over the RP2040 "
     "and ESP32-S3 designs; easyduino_rp2040_reva vs the real Easyduino "
     "RP2040 board (third-party/easyduino), broken copies rejected"),
    ("watchy_placement_agreement.py",
     "watchy_v1_placed.placement.json (WatchyV1Placed subclasses the golden "
     "watchy_v1) vs the real Watchy board GEOMETRY: USB on the east edge, "
     "crystals near the MCU, LDO near the battery -- plus the all-codes-must-"
     "fire negative battery (every PLACEMENT_* code, doctoring caught)"),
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
    THIRD_PARTY / "easyduino" / "Raspberry Pi Pico 2040"
    / "Easyduino_RP2040.kicad_pcb",
)

# --- KiCad round-trip oracle stage (WyredPlanKicadExport step 2.2) -----------
# The LAST stage in the canonical order (WyredPlanIndex rule 3: emit -> gate ->
# audit -> board-agreement probes -> placement-agreement -> kicad round-trip);
# placement-agreement (step 2.2) now precedes it as the first post-probe stage.
# Stage-when-present: it runs iff the
# sibling wyred-kicad checkout + its footprint map are present (content-based
# readiness, the PROBE_REQUIRED_FILES precedent), else a loud SKIP banner naming
# what was not verified. Composition is subprocess-only -- kicad_roundtrip.py
# drives the export/round-trip/differential CLIs; this driver imports nothing
# from wyred-kicad, and the round-trip writes to a TEMP dir, never into out/
# (the no-new-emit-artifacts invariant; goldens stay byte-identical).
KICAD_SRC = Path(os.environ.get("WYRED_KICAD_SRC") or WORKSPACE / "wyred-kicad")
KICAD_ROUNDTRIP = HERE / "kicad_roundtrip.py"
KICAD_REQUIRED_FILES = (
    KICAD_SRC / "wyred_kicad" / "differential.py",
    KICAD_SRC / "wyred_kicad" / "roundtrip.py",
    KICAD_SRC / "footprints" / "ga019.map.json",
)

# --- Placement-agreement oracle stage (WyredPlanPlacement step 2.2) ----------
# The stage BETWEEN the board-agreement probes and the kicad round-trip
# (WyredPlanIndex rule 3 canonical order). Composition is subprocess-only:
# run_gate invokes the harness checker CLI; this driver imports nothing from the
# harness, meeting it only at *.placement.json + board files on disk.
# PLACEMENT_BOARDS registers each placement artifact THIS gate's corpus emits
# into out/ against its realized board + explicit role->refdes correspondence
# table (WyredPlacementSemantics §1). It stays EMPTY: the run_gate (golden)
# corpus declares no placement, so no *.placement.json lands in out/ and the
# stage is vacuous (the one-line note that keeps today's gate green).
#
# The WyredPlanPlacement step-2.3 Watchy DEMONSTRATION is NOT wired here: it
# lives in its OWN corpus (placement_watchy_corpus/, whose WatchyV1Placed
# subclasses the golden watchy_v1) and so never emits into this gate's out/.
# It is instead a standalone board-agreement probe (watchy_placement_agreement
# .py in PROBES) that emits its corpus to a temp tree and measures the real
# Watchy board itself -- the "watchy_agreement.py-style probe" the plan asks
# for, sharing the same content-based readiness + ground-truth pin.
PLACEMENT_AGREEMENT = HARNESS_SRC / "placement_agreement.py"
PLACEMENT_BOARDS = ()   # (artifact_stem, board_path, correspondence_path, desc)

# --- SPICE DC operating-point power-tree probe (WyredPlanSpice step 2.3) ------
# A gate-wired physics probe on its OWN spice-modelled corpus (spice_probe/, a
# mirror of corpus/intent_02_power_tree.py) — the "watchy/mppt probe" pattern:
# run_spice_probe.py emits that corpus into a probe-private temp tree, has
# ngspice compute the DC operating point, and grades every declared rail with
# the harness op-oracle (VIN=12V, +5V=5V, +3V3=3.3V within ±2% sim tol), AND
# proves the committed wrong-divider NEGATIVE fires SPICE_RAIL_OFF every run.
# It never lands artifacts in out/, so the census goldens and the other stages
# are untouched. Readiness is EXOGENOUS-ground-truth (ngspice on PATH /
# WYRED_NGSPICE), the board-probe precedent: absent -> a loud SKIP naming both
# the unverified rails and the unexercised negative, never a silent green.
SPICE_PROBE = HERE / "run_spice_probe.py"
NGSPICE_ENV = "WYRED_NGSPICE"          # same override spice_run.find_ngspice reads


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


def _skip_testplan_probes_warning(missing) -> None:
    bang = "!" * 72
    print(bang)
    print("!!! SKIPPED: testplan + bench-seam probes (run_testplan_probes.py)")
    print("!!! required files missing:")
    for p in missing:
        print("!!!     %s" % p)
    print("!!! NOT VERIFIED this run: that exactly one *.testplan.json emits")
    print("!!! (only-when-declared), reproduces the committed fixture byte-for-")
    print("!!! byte, and is read by the wyred-bench card + compare consumer")
    print("!!! without a shape mismatch (the F1 seam), plus the testplan")
    print("!!! elaboration/emit negatives + build determinism. Never silent.")
    print(bang)
    print(flush=True)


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
    print("!!! net-partition 1.000000, 0 disagreeing pairs; Easyduino")
    print("!!! 224 shared pins, 0 differences).")
    print(bang)
    print(flush=True)


def _skip_kicad_warning(missing) -> None:
    bang = "!" * 72
    print(bang)
    print("!!! SKIPPED: KiCad round-trip oracle (kicad round-trip stage)")
    print("!!! sibling wyred-kicad checkout not usable; required files missing:")
    for p in missing:
        print("!!!     %s" % p)
    print("!!! (set WYRED_KICAD_SRC to a wyred-kicad checkout to enable)")
    print("!!! NOT VERIFIED this run: that every emitted L2 exports to a KiCad")
    print("!!! netlist which KiCad's OWN engine realizes back to the same")
    print("!!! connectivity (exact-partition round-trip differential). The")
    print("!!! emit/gate/audit stages passed, but the exporter round-trip was")
    print("!!! not exercised. Never a silent skip.")
    print(bang)
    print(flush=True)


def _skip_placement_warning(skipped) -> None:
    bang = "!" * 72
    print(bang)
    print("!!! SKIPPED: placement-agreement for %d placement artifact(s)"
          % len(skipped))
    print("!!! a .placement.json was emitted but its realized board and/or")
    print("!!! role->refdes correspondence table is not configured/present:")
    for art, entry in skipped:
        if entry is None:
            print("!!!   - %s: no board registered "
                  "(WyredPlanPlacement 2.3 wires it)" % art.name)
        else:
            print("!!!   - %s: board/table missing (%s, %s)"
                  % (art.name, entry[0], entry[1]))
    print("!!! NOT VERIFIED this run: that the laid-out board satisfies these")
    print("!!! declared placement constraints (near/edge/keepout/thermal/")
    print("!!! separation). Never a silent skip.")
    print(bang)
    print(flush=True)


def _ngspice_binary():
    """ngspice readiness for the SPICE probe stage — the SAME resolution
    ``spice_run.find_ngspice`` uses (``WYRED_NGSPICE`` override, else ``PATH``),
    reimplemented with stdlib only so this driver keeps importing nothing from
    the harness. An explicit ``WYRED_NGSPICE`` that does not resolve means
    ngspice is absent (the harness treats an unresolvable explicit request as
    not-found), so the readiness check and the probe's own check agree."""
    override = os.environ.get(NGSPICE_ENV)
    if override:
        resolved = shutil.which(override)
        if resolved:
            return resolved
        if os.path.isfile(override) and os.access(override, os.X_OK):
            return override
        return None
    return shutil.which("ngspice")


def _skip_spice_probe_warning() -> None:
    bang = "!" * 72
    print(bang)
    print("!!! SKIPPED: SPICE DC operating-point power-tree probe "
          "(WyredPlanSpice 2.3)")
    print("!!! ngspice was NOT found (PATH / %s)." % NGSPICE_ENV)
    print("!!! NOT VERIFIED this run:")
    print("!!!   - positive power tree (spice_power_tree): rails VIN=12.0V, "
          "+5V=5.0V,")
    print("!!!     +3V3=3.3V vs the ngspice DC operating point (±2% sim tol);")
    print("!!!   - the committed NEGATIVE (spice_power_tree_bad): the "
          "wrong-divider")
    print("!!!     3.3V regulator was NOT exercised, so SPICE_RAIL_OFF was NOT")
    print("!!!     proven to fire this run.")
    print("!!! Install ngspice (brew install ngspice) or set %s to a binary "
          "to verify." % NGSPICE_ENV)
    print(bang)
    print(flush=True)


def _run_placement_stage(out, cwd, py, timings) -> str:
    """Placement-agreement stage: measure emitted *.placement.json against
    their realized boards via the harness checker (subprocess-only).

    No placement artifacts -> vacuous one-line note, stage passes (today's
    corpus). Some artifacts -> verify each with a registered+present board;
    loud-SKIP any whose board/table is absent. A checker nonzero exit fails
    the run (via _run)."""
    artifacts = sorted(Path(out).glob("*.placement.json"))
    if not artifacts:
        print("=" * 72)
        print("[placement-agreement] no *.placement.json in the emitted tree; "
              "stage vacuous (corpus declares no placement constraints)")
        print("=" * 72, flush=True)
        return "placement-agreement stage vacuous (no placement artifacts)"

    registry = {stem: (board, corr, desc)
                for (stem, board, corr, desc) in PLACEMENT_BOARDS}
    verified = 0
    skipped = []
    for art in artifacts:
        stem = art.name[: -len(".placement.json")]
        entry = registry.get(stem)
        board = Path(entry[0]) if entry else None
        corr = Path(entry[1]) if entry else None
        if entry and board.is_file() and corr.is_file():
            label = "placement-agreement (%s)" % stem
            timings.append((label, _run(
                label, [py, PLACEMENT_AGREEMENT, "--placement", art,
                        "--board", board, "--correspondence", corr], cwd)))
            verified += 1
        else:
            skipped.append((art, entry))
    if skipped:
        _skip_placement_warning(skipped)
    if verified and not skipped:
        return "placement-agreement RAN (%d artifact(s) verified)" % verified
    if verified:
        return ("placement-agreement PARTIAL (%d verified, %d SKIPPED)"
                % (verified, len(skipped)))
    return ("placement-agreement SKIPPED (%d artifact(s), no realized board)"
            % len(skipped))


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

        # Testplan + bench-seam probes (the F1 gate): run_testplan_probes.py
        # re-emits the corpus to its OWN temp tree and drives the wyred-bench
        # consumer over the freshly emitted testplan. Stage-when-present; a
        # nonzero exit fails the run (via _run).
        tp_missing = [p for p in (RUN_TESTPLAN_PROBES, GOLDENS)
                      if not p.exists()]
        if not tp_missing:
            label = "3b testplan + bench seam (run_testplan_probes.py)"
            timings.append((label, _run(
                label, [py, RUN_TESTPLAN_PROBES], cwd,
                env_extra={"PYTHONPATH": str(ENGINE_SRC)})))
            testplan_note = "testplan + bench-seam probes RAN and passed"
        else:
            _skip_testplan_probes_warning(tp_missing)
            testplan_note = ("testplan + bench-seam probes SKIPPED "
                             "(run_testplan_probes.py or goldens absent)")

        label = "3c part names, numbers, releases and locks"
        timings.append((label, _run(label, [py, IDENTITY_TESTS], cwd)))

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

        # SPICE DC operating-point power-tree probe (WyredPlanSpice 2.3): the
        # gate-wired physics probe (emit -> gate -> spice), grouped with the
        # exogenous-ground-truth probes since ngspice IS an exogenous ground
        # truth. Present -> run_spice_probe.py grades the positive rails and
        # proves the committed negative fires SPICE_RAIL_OFF (a nonzero exit
        # fails the run); absent -> a loud SKIP naming the unverified rails AND
        # the unexercised negative. It imports the harness op-oracle the way the
        # board probes import kicad_adapter (wyred-examples is the integration
        # point) and reaches the engine + ngspice only as subprocesses.
        ngspice = _ngspice_binary()
        if ngspice is not None:
            label = "spice op-oracle probe (run_spice_probe.py)"
            timings.append((label, _run(
                label, [py, SPICE_PROBE], cwd,
                env_extra={"WYRED_HARNESS_SRC": str(HARNESS_SRC)})))
            spice_note = "spice op-oracle power-tree probe RAN and passed"
        else:
            _skip_spice_probe_warning()
            spice_note = ("spice op-oracle power-tree probe SKIPPED "
                          "(ngspice absent)")

        # Placement-agreement oracle: the stage AFTER the board-agreement
        # probes and BEFORE the kicad round-trip (WyredPlanIndex rule 3
        # canonical order). Subprocess-only to the harness checker; vacuous
        # one-liner when the corpus declared no placement (today's case),
        # loud SKIP for any placement artifact whose realized board is absent.
        placement_note = _run_placement_stage(out, cwd, py, timings)

        # KiCad round-trip oracle: the last stage, first post-probe. Same
        # neutral cwd; subprocess-only; writes only to its own temp dir.
        kicad_missing = [p for p in KICAD_REQUIRED_FILES if not p.is_file()]
        if not kicad_missing:
            label = "5 kicad round-trip (kicad_roundtrip.py)"
            timings.append((label, _run(
                label, [py, KICAD_ROUNDTRIP], cwd,
                env_extra={"WYRED_KICAD_SRC": str(KICAD_SRC),
                           "WYRED_OUT_DIR": str(out)})))
            kicad_note = "kicad round-trip oracle RAN"
        else:
            _skip_kicad_warning(kicad_missing)
            kicad_note = ("kicad round-trip oracle SKIPPED "
                          "(wyred-kicad checkout absent)")

        # Boards from source: builds them for real, so it needs wyred-3d's
        # environment and KiCad. Without either: a loud SKIP.
        if BOARD_PYTHON.is_file() and subprocess.run(
                [str(BOARD_PYTHON), str(BOARD_TESTS), "--can-run"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
            label = "6 boards from source (run_board_tests.py)"
            timings.append((label, _run(label, [BOARD_PYTHON, BOARD_TESTS], cwd)))
            label = "7 radio boards (run_radio_board_tests.py)"
            timings.append((label, _run(label, [BOARD_PYTHON, RADIO_BOARD_TESTS], cwd)))
            board_note = "boards from source RAN"
        else:
            bang = "!" * 72
            print("%s\n!!! SKIPPED: boards from source (run_board_tests.py, run_radio_board_tests.py)\n"
                  "!!! KiCad or %s is missing.\n!!! NOT VERIFIED this run: that the saved "
                  "boards still match their source\n!!! and pass KiCad's checks.\n%s\n"
                  % (bang, BOARD_PYTHON, bang), flush=True)
            board_note = "boards from source SKIPPED (KiCad or wyred-3d absent)"

    total = time.monotonic() - t_all
    print("-" * 72)
    for label, dt in timings:
        print("  %-42s %6.2fs" % (label, dt))
    print("  %-42s %6.2fs" % ("total", total))
    print("RUN_GATE: PASS (%s; %s; %s; %s; %s; %s)"
          % (testplan_note, probes_note, spice_note, placement_note,
             kicad_note, board_note))
    return 0


if __name__ == "__main__":
    sys.exit(main())
