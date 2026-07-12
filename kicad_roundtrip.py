#!/usr/bin/env python3
"""KiCad round-trip oracle stage (WyredPlanKicadExport step 2.2), gate-wired.

run_gate.py runs this as the KiCad round-trip stage -- the last stage in the
canonical order (WyredPlanIndex rule 3: emit -> gate -> audit -> board-agreement
probes -> placement-agreement -> kicad round-trip), first of the post-probe
stages -- WHENEVER the sibling ``wyred-kicad`` checkout and its footprint map are
present. run_gate.py owns the stage-when-present readiness check + loud SKIP
banner; this script is the stage body and is also runnable by hand:

    python3 wyred-examples/kicad_roundtrip.py

For every ``*.l2.json`` the emit stage wrote to ``out/`` it, as SUBPROCESSES
(cross-repo composition is process-level, never imports -- RunnerSplit.md):

  1. exports the L2 to a ``.net`` in a private TEMP dir (never into ``out/`` --
     the no-new-emit-artifacts invariant; goldens stay byte-identical);
  2. round-trips the ``.net`` through KiCad's own engine
     (``python3 -m wyred_kicad.roundtrip``): netlist -> board -> re-extraction;
  3. differences the source L2 against that re-extraction
     (``python3 -m wyred_kicad.differential``): a ``KEXPORT_ROUNDTRIP_DISAGREE``
     is a nonzero exit and fails the run.

Fails on the FIRST nonzero subprocess exit. When the KiCad toolchain is absent
the round-trip + differential degrade LOUDLY (``KEXPORT_TOOLCHAIN_UNAVAILABLE``,
exit 0) rather than silently green -- this script surfaces that as a prominent
"NOT VERIFIED against the KiCad engine" banner and still exits 0 (the stage ran,
it simply could not realize boards this machine). It imports nothing from
wyred_kicad; every leg meets it only at files on disk.

Path resolution (env overrides, else siblings of this file's workspace):
  WYRED_KICAD_SRC  -> the wyred-kicad checkout (else ../wyred-kicad)
  WYRED_OUT_DIR    -> the emitted artifact dir (else ./out)

Exit 0 iff every export/round-trip/differential exited 0.
"""

from __future__ import annotations

import glob
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent            # wyred-examples/
WORKSPACE = HERE.parent                            # wyred-wz/

KICAD_SRC = Path(os.environ.get("WYRED_KICAD_SRC") or WORKSPACE / "wyred-kicad")
OUT = Path(os.environ.get("WYRED_OUT_DIR") or HERE / "out")
FOOTPRINT_MAP = KICAD_SRC / "footprints" / "ga019.map.json"

L2_SUFFIX = ".l2.json"
TOOLCHAIN_UNAVAILABLE = "KEXPORT_TOOLCHAIN_UNAVAILABLE"


def _run(argv, *, capture: bool = False):
    """Run one wyred_kicad subprocess with PYTHONPATH=wyred-kicad."""
    env = dict(os.environ)
    kp = str(KICAD_SRC)
    env["PYTHONPATH"] = (kp + os.pathsep + env["PYTHONPATH"]) if env.get(
        "PYTHONPATH") else kp
    cmd = [sys.executable] + [str(a) for a in argv]
    if capture:
        proc = subprocess.run(cmd, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True)
        return proc.returncode, proc.stdout
    return subprocess.run(cmd, env=env).returncode, ""


def _print_degradation_banner(stems) -> None:
    bang = "!" * 72
    print(bang)
    print("!!! KiCad round-trip oracle: NOT VERIFIED against the KiCad engine")
    print("!!! %s -- no board was realized this run." % TOOLCHAIN_UNAVAILABLE)
    print("!!! (install KiCad, or set WYRED_KICAD_PYTHON, to realize boards)")
    print("!!! The exporter emitted %d valid .net file(s), but their KiCad-"
          % len(stems))
    print("!!! realized round-trip connectivity was NOT differenced against the")
    print("!!! source L2 this run. Loud skip, never a silent green.")
    print(bang, flush=True)


def main() -> int:
    if not OUT.is_dir():
        print("kicad_roundtrip: setup error -- out dir not found at %s" % OUT)
        return 2
    if not FOOTPRINT_MAP.is_file():
        print("kicad_roundtrip: setup error -- footprint map not found at %s"
              % FOOTPRINT_MAP)
        return 2

    l2s = sorted(glob.glob(str(OUT / ("*" + L2_SUFFIX))))
    if not l2s:
        print("kicad_roundtrip: no *.l2.json in %s -- nothing to round-trip" % OUT)
        return 0

    stems = [os.path.basename(p)[: -len(L2_SUFFIX)] for p in l2s]
    print("kicad_roundtrip: %d emitted L2 artifact(s) to round-trip through KiCad"
          % len(stems))

    with tempfile.TemporaryDirectory(prefix="wyred-kicad-roundtrip.") as tmp:
        # 1. export the emitted L2s to .net in the TEMP dir (never into out/).
        rc, _ = _run(["-m", "wyred_kicad.export", "--tree", OUT,
                      "--footprints", FOOTPRINT_MAP, "--out", tmp])
        if rc != 0:
            print("kicad_roundtrip: FAIL -- export of the emitted tree exited %d" % rc)
            return 1

        degraded = []
        agreed = []
        for stem in stems:
            net = os.path.join(tmp, "%s.net" % stem)
            if not os.path.isfile(net):
                # An L2 that failed to export (Tier-A defect) is caught by the
                # export rc above; a missing .net here would be a real anomaly.
                print("kicad_roundtrip: FAIL -- expected .net missing for %s" % stem)
                return 1

            # 2. round-trip: netlist -> KiCad board -> re-extraction.
            rc, out = _run(["-m", "wyred_kicad.roundtrip", "--net", net,
                            "--out", tmp], capture=True)
            sys.stdout.write(out)
            if rc != 0:
                print("kicad_roundtrip: FAIL -- round-trip exited %d for %s"
                      % (rc, stem))
                return 1

            # 3. differential: source L2 vs the re-extraction (tightened).
            rc, out = _run(["-m", "wyred_kicad.differential",
                            "--l2", os.path.join(OUT, "%s%s" % (stem, L2_SUFFIX)),
                            "--roundtrip", tmp], capture=True)
            sys.stdout.write(out)
            if rc != 0:
                print("kicad_roundtrip: FAIL -- differential exited %d for %s "
                      "(KEXPORT_ROUNDTRIP_DISAGREE)" % (rc, stem))
                return 1
            if TOOLCHAIN_UNAVAILABLE in out:
                degraded.append(stem)
            else:
                agreed.append(stem)

    print("-" * 72)
    if degraded:
        _print_degradation_banner(degraded)
        print("kicad_roundtrip: %d/%d L2 exported cleanly; round-trip NOT "
              "performed (toolchain absent) -- stage ran, loudly degraded, exit 0"
              % (len(degraded), len(stems)))
        return 0
    print("kicad_roundtrip: PASS -- all %d L2 round-trip AGREE with their KiCad-"
          "realized boards (exact partition)" % len(agreed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
