#!/usr/bin/env python3
"""wyred-examples run_testplan_probes — the testplan vocabulary probe driver.

WyredPlanTestplan steps 1.2 + 1.3 + 1.4. A run_gate-style, subprocess-first
driver proving the ``expect_*`` test vocabulary and the ``.testplan.json``
emitter end to end. UNLIKE the placement corpus, the testplan probe intent
(``corpus/watchy_v1_bench.py``) JOINS the golden corpus — so run_gate already
gates it — and this driver adds the unit-level acceptance the plan calls for:

  1. GOLDEN-CORPUS EMIT + GUARD: emit ``corpus/`` into a temp dir as a
     subprocess (``python3 -m wyred.emit``) and assert (a) EXACTLY ONE
     ``*.testplan.json`` is produced (``watchy_v1_bench`` — the only intent
     that declares tests; the only-when-declared invariant), (b) every
     pre-existing artifact is BYTE-IDENTICAL to ``wyred-contract/goldens/ga019``
     (no golden drift), and (c) ``watchy_v1_bench.testplan.json`` reproduces the
     committed ``testplan_expected/`` fixture byte-for-byte, including the
     ProposalTestplanContract section 5 worked example (rail +3V3 nominal 3.3 /
     low 3.135 / high 3.465 on TP4+TP5; I2C0 addrs [24] on TP6/TP7).
  1b. BENCH SEAM (the F1 gate): the downstream wyred-bench consumer must read
     the FRESHLY EMITTED ``watchy_v1_bench.testplan.json`` without a shape
     mismatch. Via subprocess with PYTHONPATH -> wyred-bench/src: run
     ``wyred_bench.card`` over the emitted testplan (exit 0, non-empty) and
     ``wyred_bench.compare`` with the committed all-pass fixture (exit 0) and
     the committed one-failing fixture (exit 1, naming its code). F1 was this
     exact seam breaking silently — engine emits signal ``expect`` FLAT, the
     bench read it NESTED — undetected because the bench tested a divergent
     hand-authored twin, never the emitted artifact. Stage-when-present: a loud
     SKIP banner if the sibling wyred-bench checkout is absent.
  2. REBUILD from on-disk primaries (``wyred.rebuild --all``) as a subprocess —
     exercises the testplan ``checks`` re-derivation from its own declarations
     block + records + pin-map.
  3. NEGATIVE PROBES, in-process: every structured load / emit error fires —
     ``TEST_UNKNOWN_RAIL``, ``TEST_UNKNOWN_BUS``, ``TEST_UNKNOWN_DEMAND``,
     ``TEST_BAD_TOLERANCE`` (elaboration, step 1.2), and ``TESTPLAN_UNPROBEABLE``
     + ``TESTPLAN_STAMP_MISMATCH`` (emit, step 1.3). The R16/R25 discipline:
     every code must actually fire.
  4. DETERMINISM, in-process: a scratch module carrying all four declaration
     kinds elaborates twice byte-identically (step 1.2), and the emitter's
     double-build compare HAS TEETH — identical inputs match, a deliberate
     pin-map mutation makes ``build_testplan`` diverge (so the emit loop's
     determinism check would trip on injected nondeterminism, step 1.3).

Exit 0 iff every check passes. NOT in run_gate.py's path (that gates the
corpus + bench directly); run it directly:

    python3 wyred-examples/run_testplan_probes.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent            # wyred-examples/
WORKSPACE = HERE.parent                            # wyred-wz/
ENGINE_SRC = WORKSPACE / "wyred" / "src"
GOLDEN_CORPUS = HERE / "corpus"
GOLDENS = WORKSPACE / "wyred-contract" / "goldens" / "ga019"
EXPECTED = HERE / "testplan_expected"
BENCH = "watchy_v1_bench"
# the downstream bench consumer (the F1 seam): its source + committed
# measurement battery, reached ONLY as a subprocess (engine/bench fence).
BENCH_SRC = WORKSPACE / "wyred-bench" / "src"
BENCH_MEAS = WORKSPACE / "wyred-bench" / "tests" / "fixtures" / "measurements"


def _emit(corpus_dir, out_dir, cwd, label):
    full_env = dict(os.environ)
    pypath = str(ENGINE_SRC)
    if full_env.get("PYTHONPATH"):
        pypath += os.pathsep + full_env["PYTHONPATH"]
    full_env["PYTHONPATH"] = pypath
    argv = [sys.executable or "python3", "-m", "wyred.emit",
            "--corpus-dir", str(corpus_dir), "--out", str(out_dir)]
    res = subprocess.run(argv, cwd=cwd, env=full_env,
                         capture_output=True, text=True)
    if res.returncode != 0:
        print("[%s] exit=%d\n%s\n%s" % (label, res.returncode,
                                        res.stdout, res.stderr))
    return res.returncode


def _rebuild(out_dir, cwd, label):
    full_env = dict(os.environ)
    pypath = str(ENGINE_SRC)
    if full_env.get("PYTHONPATH"):
        pypath += os.pathsep + full_env["PYTHONPATH"]
    full_env["PYTHONPATH"] = pypath
    argv = [sys.executable or "python3", "-m", "wyred.rebuild",
            "--dir", str(out_dir), "--all"]
    res = subprocess.run(argv, cwd=cwd, env=full_env,
                         capture_output=True, text=True)
    if res.returncode != 0:
        print("[%s] exit=%d\n%s\n%s" % (label, res.returncode,
                                        res.stdout, res.stderr))
    return res.returncode


def check_golden_guard(out_dir: Path) -> list:
    """Assert the only-when-declared invariant + golden byte-identity + the
    committed testplan fixture. Returns a list of failure strings."""
    fails = []
    testplans = sorted(p.name for p in out_dir.glob("*.testplan.json"))
    if testplans != ["%s.testplan.json" % BENCH]:
        fails.append("expected exactly one testplan (%s.testplan.json), got %s"
                     % (BENCH, testplans))
    else:
        print("[golden guard] exactly one *.testplan.json emitted "
              "(only-when-declared invariant holds): %s" % testplans[0])

    # every pre-existing golden artifact must be byte-identical; the bench's
    # own artifacts are additions and are not goldens.
    drifted = []
    for gp in sorted(GOLDENS.glob("*")):
        if not gp.is_file():
            continue
        op = out_dir / gp.name
        if not op.exists():
            drifted.append("%s missing from fresh emit" % gp.name)
        elif op.read_bytes() != gp.read_bytes():
            drifted.append("%s differs from the golden" % gp.name)
    if drifted:
        fails += drifted
    else:
        print("[golden guard] every pre-existing golden artifact is "
              "byte-identical (no drift; bench artifacts are additions)")

    # the committed fixture reproduces byte-for-byte
    want = EXPECTED / ("%s.testplan.json" % BENCH)
    got = out_dir / ("%s.testplan.json" % BENCH)
    if not want.exists():
        fails.append("no committed fixture at %s" % want)
    elif not got.exists():
        fails.append("%s.testplan.json was NOT emitted" % BENCH)
    elif want.read_bytes() != got.read_bytes():
        fails.append("%s.testplan.json differs from the committed fixture"
                     % BENCH)
    else:
        print("[fixture] %s.testplan.json reproduces the committed fixture "
              "byte-for-byte" % BENCH)
    return fails


def _bench_run(mod: str, *args: str) -> subprocess.CompletedProcess:
    """Run a wyred_bench module as a SUBPROCESS with PYTHONPATH -> wyred-bench
    /src — the downstream consumer's own route. The engine/bench boundary is a
    star-topology fence: crossed only by subprocess, never by import."""
    full_env = dict(os.environ)
    pypath = str(BENCH_SRC)
    if full_env.get("PYTHONPATH"):
        pypath += os.pathsep + full_env["PYTHONPATH"]
    full_env["PYTHONPATH"] = pypath
    argv = [sys.executable or "python3", "-m", mod, *args]
    return subprocess.run(argv, env=full_env, capture_output=True, text=True)


def check_bench_seam(out_dir: Path) -> list:
    """THE F1 seam gate (WyredPlanTestplan / DecisionLog 2026-07-13): the
    wyred-bench consumer must read the FRESHLY EMITTED
    ``watchy_v1_bench.testplan.json`` without a shape mismatch. F1 was exactly
    this seam breaking silently — the engine emits the signal ``expect`` FLAT
    (``{freq, freq_low, freq_high}``) while the bench comparator/card read it
    NESTED — undetected because the bench's tests ran against a divergent
    hand-authored twin, never the emitted artifact. Proven here every run so
    the class cannot recur silently.

    Via subprocess with PYTHONPATH -> wyred-bench/src:
      (a) ``python3 -m wyred_bench.card`` over the emitted testplan — exit 0,
          non-empty output;
      (b) ``python3 -m wyred_bench.compare`` over it with the committed
          all-pass measurement fixture (exit 0) AND the committed one-failing
          fixture (exit 1, naming its verdict code).

    Stage-when-present (the house loud-SKIP pattern): a loud banner naming what
    was not verified if the sibling wyred-bench checkout is absent — never a
    silent green."""
    emitted = out_dir / ("%s.testplan.json" % BENCH)
    if not BENCH_SRC.is_dir() or not BENCH_MEAS.is_dir():
        bang = "!" * 72
        print(bang)
        print("!!! SKIPPED: wyred-bench seam check (the F1 gate)")
        print("!!! sibling wyred-bench checkout not usable at:")
        print("!!!     %s" % BENCH_SRC)
        print("!!! NOT VERIFIED this run: that the emitted "
              "%s.testplan.json is read" % BENCH)
        print("!!! by wyred_bench.card + .compare without a shape mismatch "
              "(the F1 seam).")
        print(bang, flush=True)
        return []

    fails = []
    # (a) card renders the emitted testplan (exit 0, non-empty)
    c = _bench_run("wyred_bench.card", "--testplan", str(emitted))
    if c.returncode != 0:
        fails.append("wyred_bench.card on the emitted testplan exited %d\n%s%s"
                     % (c.returncode, c.stdout, c.stderr))
    elif not c.stdout.strip():
        fails.append("wyred_bench.card produced empty output on the emitted "
                     "testplan")

    # (b) compare: committed all-pass fixture -> exit 0
    allpass = BENCH_MEAS / "allpass.measurements.json"
    ap = _bench_run("wyred_bench.compare", "--testplan", str(emitted),
                    "--measurements", str(allpass))
    if ap.returncode != 0:
        fails.append("wyred_bench.compare all-pass on the emitted testplan "
                     "exited %d (want 0)\n%s%s"
                     % (ap.returncode, ap.stdout, ap.stderr))

    # (b) compare: committed one-failing fixture -> exit 1, naming its code
    failing = BENCH_MEAS / "rail_out_of_range.measurements.json"
    fr = _bench_run("wyred_bench.compare", "--testplan", str(emitted),
                    "--measurements", str(failing))
    if fr.returncode != 1:
        fails.append("wyred_bench.compare one-failing on the emitted testplan "
                     "exited %d (want 1)\n%s%s"
                     % (fr.returncode, fr.stdout, fr.stderr))
    elif "RAIL_OUT_OF_RANGE" not in fr.stdout:
        fails.append("wyred_bench.compare one-failing exited 1 but did not name "
                     "its verdict code RAIL_OUT_OF_RANGE:\n%s" % fr.stdout)

    if not fails:
        print("[bench seam] wyred_bench.card + .compare read the emitted "
              "%s.testplan.json (FLAT signal expect); all-pass fixture -> exit "
              "0, one-failing fixture -> exit 1 naming RAIL_OUT_OF_RANGE" % BENCH)
    return fails


def check_worked_example(out_dir: Path) -> list:
    """Assert the ProposalTestplanContract section 5 worked-example VALUES in
    the emitted bench testplan (rail + i2c checks), independent of the fixture
    byte-compare."""
    fails = []
    tp = json.loads((out_dir / ("%s.testplan.json" % BENCH)).read_text())
    checks = {c["id"]: c for c in tp["checks"]}
    rail = checks.get("rail_3v3", {})
    want_rail = {"nominal": 3.3, "low": 3.135, "high": 3.465}
    if rail.get("expect") != want_rail:
        fails.append("rail_3v3 expect %r != worked example %r"
                     % (rail.get("expect"), want_rail))
    rail_probes = [(p["refdes"], p["net"]) for p in
                   rail.get("probe", {}).get("points", [])]
    gref = rail.get("probe", {}).get("ground_ref") or {}
    if rail_probes != [("TP4", "+3V3")] or gref.get("refdes") != "TP5":
        fails.append("rail_3v3 probe %r / ground_ref %r != TP4(+3V3)/TP5"
                     % (rail_probes, gref.get("refdes")))
    i2c = checks.get("i2c_accel", {})
    if i2c.get("expect") != {"addrs": [24]}:
        fails.append("i2c_accel expect %r != {addrs:[24]}" % i2c.get("expect"))
    i2c_probes = [p["refdes"] for p in i2c.get("probe", {}).get("points", [])]
    if i2c_probes != ["TP6", "TP7"]:
        fails.append("i2c_accel probes %r != [TP6, TP7]" % i2c_probes)
    if not fails:
        print("[worked example] rail +3V3 -> nominal 3.3, [3.135, 3.465], "
              "TP4+TP5; I2C0 -> addrs [24], TP6/TP7 (section 5 reproduced)")
    return fails


def check_negatives() -> list:
    """Elaborate/emit each fail-closed case IN-PROCESS and assert its
    structured code fires (steps 1.2 + 1.3, the ModellerError channel)."""
    sys.path.insert(0, str(ENGINE_SRC))
    from wyred import (Module, ModellerError, rail, ground, bus, demand,  # noqa
                       provide, use, expect_rail, expect_i2c_scan,
                       expect_current, expect_signal)
    from wyred.engine import elaborate                       # noqa: E402
    from wyred.paths import build_testplan                   # noqa: E402

    fails = []
    fired = []

    # -- elaboration-time load errors (step 1.2) ---------------------------
    class _Sensor(Module):
        kind = "tp_neg_sensor"
        i2c = demand("i2c", bus="I2C0", i2c_addr=0x18)

    class _NegUnknownRail(Module):
        v = rail("+3V3", 3.3)
        g = ground("GND")
        bad = expect_rail("+NOPE", tol_pct=5)

    class _NegUnknownBus(Module):
        v = rail("+3V3", 3.3)
        g = ground("GND")
        b = bus("I2C0", "i2c")
        bad = expect_i2c_scan("NOT_A_BUS")

    class _NegUnknownDemand(Module):
        v = rail("+3V3", 3.3)
        g = ground("GND")
        b = bus("I2C0", "i2c")
        s = use(_Sensor)
        bad = expect_signal("s.nonexistent", freq=1e6, freq_tol_pct=1)

    class _NegBadTolerance(Module):
        v = rail("+3V3", 3.3)
        g = ground("GND")
        bad = expect_rail("+3V3")            # neither tol nor tol_pct

    for cls, want in ((_NegUnknownRail, "TEST_UNKNOWN_RAIL"),
                      (_NegUnknownBus, "TEST_UNKNOWN_BUS"),
                      (_NegUnknownDemand, "TEST_UNKNOWN_DEMAND"),
                      (_NegBadTolerance, "TEST_BAD_TOLERANCE")):
        try:
            elaborate(cls)
            fails.append("%s did NOT raise (expected %s)"
                         % (cls.__name__, want))
        except ModellerError as exc:
            if exc.code != want:
                fails.append("%s raised %s, expected %s"
                             % (cls.__name__, exc.code, want))
            else:
                fired.append(want)

    # -- emit-time errors from build_testplan (step 1.3) -------------------
    records = json.loads((GOLDENS / "watchy_v1.records.json").read_text())
    pinmap = json.loads((GOLDENS / "watchy_v1.pinmap.json").read_text())
    db = {"module": "Neg", "instance": ""}

    # TESTPLAN_UNPROBEABLE: a rail check on a rail with no test_point (+BATT
    # has no tap on Watchy — only +3V3/GND/SCL/SDA/TX/RX/BOOT do).
    unprobeable = [{"id": "x", "kind": "rail", "declared_by": db,
                    "subject": "+BATT", "nominal": 3.7,
                    "nominal_source": "derived", "tol_pct": 5}]
    try:
        build_testplan("neg", unprobeable, records, pinmap)
        fails.append("UNPROBEABLE case did NOT raise")
    except ModellerError as exc:
        if exc.code != "TESTPLAN_UNPROBEABLE":
            fails.append("UNPROBEABLE raised %s" % exc.code)
        else:
            fired.append("TESTPLAN_UNPROBEABLE")

    # TESTPLAN_STAMP_MISMATCH: records and pin-map stamps disagree.
    bad_records = json.loads(json.dumps(records))
    bad_records["stamp"] = {"series": "Z", "locks": {}}
    ok = [{"id": "x", "kind": "rail", "declared_by": db, "subject": "+3V3",
           "nominal": 3.3, "nominal_source": "derived", "tol_pct": 5}]
    try:
        build_testplan("neg", ok, bad_records, pinmap)
        fails.append("STAMP_MISMATCH case did NOT raise")
    except ModellerError as exc:
        if exc.code != "TESTPLAN_STAMP_MISMATCH":
            fails.append("STAMP_MISMATCH raised %s" % exc.code)
        else:
            fired.append("TESTPLAN_STAMP_MISMATCH")

    print("[negatives] %d/6 fail-closed codes fired: %s"
          % (len(fired), ", ".join(sorted(fired))))
    return fails


def check_determinism() -> list:
    """Scratch module with all four decl kinds elaborates twice byte-identically
    (1.2); the emitter's double-build compare has teeth (1.3)."""
    sys.path.insert(0, str(ENGINE_SRC))
    from wyred import (Module, rail, ground, bus, demand, provide, use,  # noqa
                       expect_rail, expect_i2c_scan, expect_current,
                       expect_signal)
    from wyred.engine import elaborate                       # noqa: E402
    from wyred.paths import build_testplan                   # noqa: E402
    fails = []

    class _ScratchDbg(Module):
        kind = "tp_scratch_dbg"
        prog = demand("prog_uart")

    class _ScratchSensor(Module):
        kind = "tp_scratch_sensor"
        i2c = demand("i2c", bus="I2C0", i2c_addr=0x20)

    class _Scratch(Module, intent="tp_scratch_all_four"):
        v3 = rail("+3V3", 3.3)
        vb = rail("+BATT", 3.7)
        g = ground("GND")
        b = bus("I2C0", "i2c")
        dbg = use(_ScratchDbg)
        s = use(_ScratchSensor)
        r = expect_rail("+3V3", tol=0.1)
        scan = expect_i2c_scan("I2C0", addrs=[0x20, 0x18])
        cur = expect_current("+BATT", max_ma=90.0, state="sleep")
        sig = expect_signal("dbg.prog", freq=40e6, freq_tol_ppm=20,
                            duty=50.0, duty_tol_pts=5.0)

    a = json.dumps(elaborate(_Scratch).test_declarations, sort_keys=True)
    b = json.dumps(elaborate(_Scratch).test_declarations, sort_keys=True)
    if a != b:
        fails.append("scratch test_declarations NOT deterministic")
    else:
        kinds = sorted(d["kind"] for d in elaborate(_Scratch).test_declarations)
        if kinds != ["current", "i2c_scan", "rail", "signal"]:
            fails.append("scratch did not elaborate all four kinds: %s" % kinds)
        else:
            print("[determinism] scratch module (all four decl kinds) "
                  "elaborates twice byte-identically")

    # double-build teeth: identical inputs match; a deliberate pin-map mutation
    # diverges (so the emit loop's l2_det compare would trip on nondeterminism).
    records = json.loads((GOLDENS / "watchy_v1.records.json").read_text())
    pinmap = json.loads((GOLDENS / "watchy_v1.pinmap.json").read_text())
    db = {"module": "S", "instance": ""}
    decls = [{"id": "x", "kind": "rail", "declared_by": db, "subject": "+3V3",
              "nominal": 3.3, "nominal_source": "derived", "tol_pct": 5}]
    same = (json.dumps(build_testplan("s", decls, records, pinmap),
                       sort_keys=True)
            == json.dumps(build_testplan("s", decls, records, pinmap),
                          sort_keys=True))
    # mutate the +3V3 tap's PAD: the tap still binds (net matches) but the
    # emitted probe point changes bytes -> a genuine divergence a nondeterminism
    # injection would cause, caught by the double-build compare.
    mutated = json.loads(json.dumps(pinmap))
    for c in mutated["components"]:
        if c.get("kind") == "test_point":
            for t in c.get("terminals", []):
                if t.get("net") == "+3V3":
                    t["name"] = "9"                  # was pad "1"
    diverges = (json.dumps(build_testplan("s", decls, records, pinmap),
                           sort_keys=True)
                != json.dumps(build_testplan("s", decls, records, mutated),
                              sort_keys=True))
    if not same:
        fails.append("build_testplan not deterministic on identical inputs")
    elif not diverges:
        fails.append("build_testplan did NOT diverge on a mutated pin-map "
                     "(the double-build compare has no teeth)")
    else:
        print("[determinism] build_testplan compare has teeth: identical "
              "inputs match, a mutated pin-map is caught")
    return fails


def main() -> int:
    if not GOLDEN_CORPUS.is_dir() or not ENGINE_SRC.is_dir():
        print("RUN_TESTPLAN_PROBES: setup error — corpus or engine missing")
        return 2

    all_fails = []
    with tempfile.TemporaryDirectory(prefix="wyred-testplan.") as cwd:
        out = Path(cwd) / "out"
        rc = _emit(GOLDEN_CORPUS, out, cwd, "emit golden corpus")
        if rc != 0:
            print("RUN_TESTPLAN_PROBES: FAIL — corpus emit rc=%d" % rc)
            return 1
        all_fails += check_golden_guard(out)
        all_fails += check_worked_example(out)
        all_fails += check_bench_seam(out)
        rc = _rebuild(out, cwd, "rebuild corpus tree")
        if rc != 0:
            all_fails.append("rebuild --all on the corpus tree failed")
        else:
            print("[rebuild] corpus tree (incl. the bench testplan) rebuilds "
                  "byte-identically from on-disk primaries")

    all_fails += check_negatives()
    all_fails += check_determinism()

    print("-" * 72)
    if all_fails:
        print("RUN_TESTPLAN_PROBES: FAIL")
        for f in all_fails:
            print("  - %s" % f)
        return 1
    print("RUN_TESTPLAN_PROBES: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
