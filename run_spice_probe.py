#!/usr/bin/env python3
"""wyred-examples run_spice_probe — the SPICE DC operating-point corpus probe.

WyredPlanSpice step 2.3 (WyredWorkflowDesign §3.4): proves the whole Phase-2
loop on a real power-tree shape. GATE-WIRED (the R16/R25 lesson: out-of-gate
probes are where defects live) — ``run_gate.py`` runs this as a stage whenever
ngspice is available, and the run FAILS unless the probe passes. Also runnable
manually:

    python3 wyred-examples/run_spice_probe.py

It emits the ``spice_probe/`` corpus (a spice-modelled mirror of
``corpus/intent_02_power_tree.py`` — V-source supply, two subckt LDOs whose
output is set by a feedback divider, resistive loads, auto-mapped decoupling
caps) into a probe-private temp tree (NEVER the main ``out/``, so the census
goldens and every other gate stage are untouched), then:

  1. EMIT + DETERMINISM  emit twice into fresh temp dirs; both intents produce a
     ``.cir`` + ``.cir.json`` and reproduce byte-for-byte (the deck is a pure
     function of the primaries), and match the committed
     ``spice_probe_expected/`` fixture.
  2. POSITIVE (``spice_power_tree``)  ngspice computes the DC operating point and
     the harness op-oracle (step 2.2) grades every declared rail: +3V3 = 3.3 V,
     +5V = 5.0 V, VIN = 12.0 V, each within the ±2 % sim tolerance -> ZERO
     findings. The measured node voltages are asserted against the declared
     values (the physics, not only the oracle's verdict).
  3. NEGATIVE (``spice_power_tree_bad``, the committed lobotomy-proof defect)
     the 3.3 V regulator's model carries a WRONG feedback divider, so its +3V3
     node sits off-rail while the L2 still declares 3.3 V. ``SPICE_RAIL_OFF``
     MUST fire for +3V3 and MUST be the run's ONLY rail finding (+5V and VIN
     stay on-rail). If it does not fire, the probe FAILS — the counter-probe
     battery discipline (every probe fires every run) extended into
     physics-adjacent territory.

ngspice absent -> a LOUD skip banner naming both the unverified rails and the
unexercised negative, then exit 0 (a skip is machine-distinguishable from a
failure, never a silent green). When ``run_gate.py`` invokes this stage it has
already confirmed ngspice is present; this self-check covers the standalone run
and the vanished-between-checks race.

Fences (wyred-examples/CLAUDE.md): wyred-examples is the integration point (the
ONLY repo allowed to depend on everything), so this probe imports the harness
op-oracle (``spice_oracle``) + ngspice runner (``spice_run``) the same way the
watchy/mppt agreement probes import ``kicad_adapter`` — while the engine is
reached only as a subprocess (``python3 -m wyred.emit``). ngspice itself is
reached only as a subprocess, inside ``spice_run``. Pure Python 3.10 stdlib.

Exit 0 iff every check passes (or ngspice is absent -> loud skip).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent            # wyred-examples/
WORKSPACE = HERE.parent                            # wyred-wz/
ENGINE_SRC = WORKSPACE / "wyred" / "src"
# Harness op-oracle + ngspice runner: flat modules on sys.path, the watchy/mppt
# probe pattern (WYRED_HARNESS_SRC override, else sibling checkout).
HARNESS = Path(os.environ.get("WYRED_HARNESS_SRC")
               or WORKSPACE / "wyred-harness" / "harness")
CORPUS = HERE / "spice_probe"
EXPECTED = HERE / "spice_probe_expected"

sys.path.insert(0, str(HARNESS))
import spice_oracle                         # noqa: E402  (SPICE op-oracle, 2.2)
import spice_run                            # noqa: E402  (ngspice by subprocess)

POSITIVE = "spice_power_tree"
NEGATIVE = "spice_power_tree_bad"
STEMS = (POSITIVE, NEGATIVE)

# Floors / expectations live IN the probe, next to what it measures (the
# watchy/mppt pattern). The declared rails the positive must put on-target, and
# the single rail the negative's wrong divider knocks off.
EXPECTED_RAILS = {"VIN": 12.0, "+5V": 5.0, "+3V3": 3.3}
NEGATIVE_RAIL = "+3V3"


def _env():
    full = dict(os.environ)
    pypath = str(ENGINE_SRC)
    if full.get("PYTHONPATH"):
        pypath += os.pathsep + full["PYTHONPATH"]
    full["PYTHONPATH"] = pypath
    return full


def _emit(out_dir, label):
    argv = [sys.executable or "python3", "-m", "wyred.emit",
            "--corpus-dir", str(CORPUS), "--out", str(out_dir)]
    res = subprocess.run(argv, cwd=str(HERE), env=_env(),
                         capture_output=True, text=True)
    if res.returncode != 0:
        print("[%s] emit exit=%d\n%s\n%s"
              % (label, res.returncode, res.stdout, res.stderr))
    return res.returncode


def _load(out_dir, stem):
    l2 = json.loads((out_dir / (stem + ".l2.json")).read_text())
    side = json.loads((out_dir / (stem + ".cir.json")).read_text())
    return l2, side


def check_emit_and_gating(out_dir):
    fails = []
    for stem in STEMS:
        for ext in (".cir", ".cir.json"):
            if not (out_dir / (stem + ext)).exists():
                fails.append("%s did not emit %s" % (stem, stem + ext))
    for stem in STEMS:
        side_path = out_dir / (stem + ".cir.json")
        if side_path.exists():
            side = json.loads(side_path.read_text())
            if side.get("not_simulated"):
                fails.append("%s is fully modelled but confesses %s"
                             % (stem, side["not_simulated"]))
    return fails


def check_determinism(dir_a, dir_b):
    fails = []
    for stem in STEMS:
        for ext in (".cir", ".cir.json"):
            a = (dir_a / (stem + ext)).read_text()
            b = (dir_b / (stem + ext)).read_text()
            if a != b:
                fails.append("%s%s differs across two emits (nondeterministic)"
                             % (stem, ext))
    return fails


def check_golden(out_dir):
    fails = []
    for stem in STEMS:
        for ext in (".cir", ".cir.json"):
            got = (out_dir / (stem + ext)).read_text()
            want = EXPECTED / (stem + ext)
            if not want.exists():
                fails.append("committed golden %s missing" % want.name)
                continue
            if got != want.read_text():
                fails.append("%s%s does not match committed spice_probe_expected/"
                             % (stem, ext))
    return fails


def _measure(out_dir, stem):
    """Run ngspice's DC op point on ``stem`` and return (result, measurements,
    findings) from the harness runner + op-oracle."""
    l2, side = _load(out_dir, stem)
    result = spice_run.run_op(out_dir / (stem + ".cir"))
    if result.status != spice_run.STATUS_OK:
        return result, [], []
    rec = result.to_record()
    meas = spice_oracle.rail_measurements(l2, side, rec)
    findings = spice_oracle.check_rails(l2, side, rec)
    return result, meas, findings


def check_positive(out_dir):
    """The positive power tree: every declared rail on its declared voltage,
    within the ±2 % sim tolerance -> the op-oracle is clean."""
    fails = []
    result, meas, findings = _measure(out_dir, POSITIVE)
    if result.status != spice_run.STATUS_OK:
        return ["%s: ngspice run did not succeed (status=%s): %s"
                % (POSITIVE, result.status, result.error or result.unverified)]
    by_net = {m["net"]: m for m in meas}
    for net, declared in EXPECTED_RAILS.items():
        m = by_net.get(net)
        if m is None:
            fails.append("%s: declared rail %s absent from the op measurements"
                         % (POSITIVE, net))
            continue
        sim = m["simulated"]
        tol_v = abs(declared) * m["tol_pct"] / 100.0
        if sim is None or abs(sim - declared) > tol_v:
            fails.append("%s: rail %s simulated %r not within %s%% of declared %s"
                         % (POSITIVE, net, sim, m["tol_pct"], declared))
    if findings:
        fails.append("%s: op-oracle should be clean but fired %s"
                     % (POSITIVE, [(f.code, f.net) for f in findings]))
    return fails


def check_negative(out_dir):
    """The committed negative: SPICE_RAIL_OFF must fire for the off-rail
    regulator, and it must be the run's ONLY rail finding."""
    fails = []
    result, meas, findings = _measure(out_dir, NEGATIVE)
    if result.status != spice_run.STATUS_OK:
        return ["%s: ngspice run did not succeed (status=%s): %s"
                % (NEGATIVE, result.status, result.error or result.unverified)]
    codes = [(f.code, f.net) for f in findings]
    if codes != [(spice_oracle.SPICE_RAIL_OFF, NEGATIVE_RAIL)]:
        fails.append("%s: expected exactly SPICE_RAIL_OFF on %s (the committed "
                     "wrong-divider defect), got %s"
                     % (NEGATIVE, NEGATIVE_RAIL, codes))
    # the other rails must stay on-rail (the defect is isolated to +3V3)
    by_net = {m["net"]: m for m in meas}
    for net in ("VIN", "+5V"):
        m = by_net.get(net)
        declared = EXPECTED_RAILS[net]
        if m is None or m["simulated"] is None:
            fails.append("%s: rail %s missing from op point" % (NEGATIVE, net))
            continue
        tol_v = abs(declared) * m["tol_pct"] / 100.0
        if abs(m["simulated"] - declared) > tol_v:
            fails.append("%s: rail %s drifted off-rail too (simulated %r); the "
                         "defect must be isolated to %s"
                         % (NEGATIVE, net, m["simulated"], NEGATIVE_RAIL))
    return fails


def _skip_banner():
    bang = "!" * 72
    print(bang)
    print("!!! SKIPPED: SPICE DC operating-point power-tree probe "
          "(WyredPlanSpice 2.3)")
    print("!!! ngspice was NOT found (PATH / %s)." % spice_run.NGSPICE_ENV)
    print("!!! NOT VERIFIED this run:")
    print("!!!   - positive power tree (%s): the declared rails" % POSITIVE)
    for net in ("VIN", "+5V", "+3V3"):
        print("!!!       %s = %sV" % (net, EXPECTED_RAILS[net]))
    print("!!!     were NOT checked against the ngspice DC operating point "
          "(±2% sim tol).")
    print("!!!   - the committed NEGATIVE (%s): the wrong-divider 3.3V "
          "regulator" % NEGATIVE)
    print("!!!     was NOT exercised, so SPICE_RAIL_OFF was NOT proven to fire "
          "this run.")
    print("!!! Install ngspice (brew install ngspice) or set %s to a binary "
          "to verify." % spice_run.NGSPICE_ENV)
    print(bang, flush=True)


def main():
    for path, what in ((ENGINE_SRC / "wyred", "wyred engine src"),
                       (CORPUS, "spice_probe corpus"),
                       (HARNESS / "spice_oracle.py", "harness spice_oracle"),
                       (HARNESS / "spice_run.py", "harness spice_run")):
        if not path.exists():
            print("run_spice_probe: setup error — %s not found at %s"
                  % (what, path))
            return 2

    # ngspice readiness: absent -> loud skip (machine-distinguishable from a
    # failure), never a silent green. run_gate.py normally pre-checks and only
    # invokes us when ngspice is present; this covers the standalone run.
    if spice_run.find_ngspice() is None:
        _skip_banner()
        return 0

    tmp = Path(tempfile.mkdtemp(prefix="wyred-spice-probe-"))
    try:
        det1, det2 = tmp / "emit1", tmp / "emit2"
        if _emit(det1, "emit1") != 0 or _emit(det2, "emit2") != 0:
            print("FAIL: spice_probe emit did not exit 0")
            return 1

        spice_run.print_version_pin(
            spice_run.find_ngspice(),
            spice_run.probe_version(spice_run.find_ngspice()))

        checks = [
            ("emit + gating", check_emit_and_gating(det1)),
            ("determinism", check_determinism(det1, det2)),
            ("golden byte-identity", check_golden(det1)),
            ("positive rails on-target", check_positive(det1)),
            ("negative fires SPICE_RAIL_OFF", check_negative(det1)),
        ]
        failed = False
        for label, fails in checks:
            if fails:
                failed = True
                print("FAIL %s:" % label)
                for f in fails:
                    print("   - %s" % f)
            else:
                print("PASS %s" % label)
        print("\nRESULT: %s" % ("FAIL" if failed else "PASS"))
        return 1 if failed else 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
