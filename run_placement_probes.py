#!/usr/bin/env python3
"""wyred-examples run_placement_probes — the placement corpus probe driver.

WyredPlanPlacement step 1.4. A run_gate-style, subprocess-first driver that
proves the placement vocabulary end to end WITHOUT touching the golden corpus
or its 107 goldens:

  1. EMIT the placement corpus (``placement_corpus/``) into a temp dir as a
     subprocess (the engine; ``python3 -m wyred.emit``), then BYTE-COMPARE
     every intent's ``.l1.json`` + ``.placement.json`` against the committed
     fixtures in ``placement_expected/`` (contract-golden CANDIDATES — promoted
     to wyred-contract/goldens/ only with the placement contract bump). The
     WyredPlacementSemantics section 5 worked example (``placement_example``)
     is among them, so its fixture pair reproducing byte-for-byte is asserted
     here.
  2. REBUILD the placement tree from on-disk primaries (``wyred.rebuild
     --all``) as a subprocess — exercises ``.placement.json`` re-derivation
     from the layer-1 document alone.
  3. NEGATIVE PROBES, in-process: elaborate each fail-closed case in
     ``placement_corpus/negative_probes.py`` and assert its structured
     ModellerError code fires (dangling subject, unknown side, unknown net
     class). The R16/R25 discipline: every code must actually fire.
  4. GOLDEN-CORPUS GUARD: emit the golden ``corpus/`` into a temp dir as a
     subprocess and assert it produces ZERO ``*.placement.json`` files — the
     only-when-declared invariant, so today's gate stays byte-identical.

Exit 0 iff every check passes. This driver is NOT in run_gate.py's path (the
placement corpus is separate); run it directly:

    python3 wyred-examples/run_placement_probes.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent            # wyred-examples/
WORKSPACE = HERE.parent                            # wyred-wz/
ENGINE_SRC = WORKSPACE / "wyred" / "src"
PLACEMENT_CORPUS = HERE / "placement_corpus"
GOLDEN_CORPUS = HERE / "corpus"
EXPECTED = HERE / "placement_expected"


def _run(argv, cwd, label):
    """Run a subprocess with the engine on PYTHONPATH; return (rc, stdout)."""
    full_env = dict(os.environ)
    pypath = str(ENGINE_SRC)
    if full_env.get("PYTHONPATH"):
        pypath += os.pathsep + full_env["PYTHONPATH"]
    full_env["PYTHONPATH"] = pypath
    res = subprocess.run([str(a) for a in argv], cwd=cwd, env=full_env,
                         capture_output=True, text=True)
    if res.returncode != 0:
        print("=" * 72)
        print("[%s] exit=%d" % (label, res.returncode))
        print(res.stdout)
        print(res.stderr, file=sys.stderr)
        print("=" * 72)
    return res.returncode, res.stdout


def _emit(corpus_dir, out_dir, cwd, label):
    return _run([sys.executable or "python3", "-m", "wyred.emit",
                 "--corpus-dir", corpus_dir, "--out", out_dir], cwd, label)


def check_fixtures(out_dir: Path):
    """Byte-compare each intent's l1 + placement artifact against the committed
    fixtures. Returns ``(failures, stems)`` — ``failures`` empty == all
    match."""
    fails = []
    stems = sorted(p.name[:-len(".placement.json")]
                   for p in EXPECTED.glob("*.placement.json"))
    if not stems:
        return ["no committed fixtures in %s" % EXPECTED], []
    for stem in stems:
        for kind in ("l1", "placement"):
            want_p = EXPECTED / ("%s.%s.json" % (stem, kind))
            got_p = out_dir / ("%s.%s.json" % (stem, kind))
            if not got_p.exists():
                fails.append("%s.%s.json was NOT emitted" % (stem, kind))
                continue
            want, got = want_p.read_bytes(), got_p.read_bytes()
            if want != got:
                fails.append("%s.%s.json differs from the committed fixture"
                             % (stem, kind))
    return fails, stems


def check_negatives() -> list:
    """Elaborate each fail-closed negative probe IN-PROCESS and assert its
    structured ModellerError code fires. Returns a list of failure strings."""
    sys.path.insert(0, str(ENGINE_SRC))
    sys.path.insert(0, str(HERE))
    from wyred import ModellerError, elaborate               # noqa: E402
    from placement_corpus.negative_probes import (           # noqa: E402
        NEGATIVE_PROBES)
    fails = []
    fired = []
    for cls, want_code in NEGATIVE_PROBES:
        try:
            elaborate(cls)
            fails.append("%s did NOT raise (expected %s)"
                         % (cls.__name__, want_code))
        except ModellerError as exc:
            if exc.code != want_code:
                fails.append("%s raised %s, expected %s"
                             % (cls.__name__, exc.code, want_code))
            else:
                fired.append(want_code)
    print("[negatives] %d/%d fail-closed codes fired: %s"
          % (len(fired), len(NEGATIVE_PROBES), ", ".join(sorted(fired))))
    return fails


def main() -> int:
    if not PLACEMENT_CORPUS.is_dir() or not ENGINE_SRC.is_dir():
        print("RUN_PLACEMENT_PROBES: setup error — corpus or engine missing")
        return 2

    all_fails = []
    with tempfile.TemporaryDirectory(prefix="wyred-placement.") as cwd:
        pc_out = Path(cwd) / "pc_out"
        gc_out = Path(cwd) / "gc_out"

        # ---- 1. emit + byte-compare fixtures -----------------------------
        rc, _ = _emit(PLACEMENT_CORPUS, pc_out, cwd, "emit placement corpus")
        if rc != 0:
            print("RUN_PLACEMENT_PROBES: FAIL — placement corpus emit rc=%d"
                  % rc)
            return 1
        fix_result = check_fixtures(pc_out)
        fixture_fails, stems = fix_result
        all_fails += fixture_fails
        if not fixture_fails:
            print("[fixtures] %d intent(s) reproduce byte-for-byte "
                  "(l1 + placement): %s" % (len(stems), ", ".join(stems)))

        # ---- 2. rebuild the placement tree from on-disk primaries --------
        rc, _ = _run([sys.executable or "python3", "-m", "wyred.rebuild",
                      "--dir", pc_out, "--all"], cwd, "rebuild placement tree")
        if rc != 0:
            all_fails.append("rebuild --all on the placement tree failed")
        else:
            print("[rebuild] placement tree rebuilds byte-identically from "
                  "on-disk primaries")

        # ---- 4. golden-corpus guard: ZERO placement files ----------------
        if GOLDEN_CORPUS.is_dir():
            rc, _ = _emit(GOLDEN_CORPUS, gc_out, cwd, "emit golden corpus")
            if rc != 0:
                all_fails.append("golden corpus emit failed (rc=%d)" % rc)
            else:
                stray = sorted(p.name for p in gc_out.glob("*.placement.json"))
                if stray:
                    all_fails.append("golden corpus emitted placement "
                                     "file(s): %s" % stray)
                else:
                    print("[golden guard] golden corpus emitted 0 placement "
                          "files (only-when-declared invariant holds)")
        else:
            print("[golden guard] SKIP — golden corpus dir not found at %s"
                  % GOLDEN_CORPUS)

    # ---- 3. negative probes (in-process; after the temp dir closes) ------
    all_fails += check_negatives()

    print("-" * 72)
    if all_fails:
        print("RUN_PLACEMENT_PROBES: FAIL")
        for f in all_fails:
            print("  - %s" % f)
        return 1
    print("RUN_PLACEMENT_PROBES: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
