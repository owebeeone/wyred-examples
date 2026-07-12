#!/usr/bin/env python3
"""Watchy placement-agreement demonstration + negative battery (step 2.3).

GATE-WIRED (the R16/R25 lesson: out-of-gate probes are where defects live):
``run_gate.py`` runs this script as a board-agreement probe whenever the
third-party tree is present (content-based readiness on
``third-party/watchy/Watchy.kicad_pcb``), right after the connectivity probes
and before the placement-agreement stage's ground-truth pin has been printed by
run_gate. Also runnable manually::

    python3 wyred-examples/watchy_placement_agreement.py

What it proves, end to end, against the REAL Watchy board:

  1. EMIT the Watchy placement demonstration corpus
     (``placement_watchy_corpus/``: ``WatchyV1Placed`` subclasses the golden
     ``corpus.watchy_v1.Watchy`` and adds only placement declarations) as a
     SUBPROCESS (``python3 -m wyred.emit``) into a temp tree, yielding
     ``watchy_v1_placed.placement.json`` — the *asserted* placement intent. The
     golden encoding is reused by inheritance; the 107 goldens are untouched.

  2. VALIDATE the explicit role->refdes correspondence table
     (``watchy_placement_correspondence.json``, WyredPlacementSemantics §1 — an
     exogenous board, so NO fuzzy matching): every mapped refdes must exist on
     the extracted board AND carry a plausible reference-designator class for
     its role (a connector for ``usb``/``battery``, an IC for ``mcu``/``pmu``,
     a crystal for ``x40``/``x32``, an antenna for ``antenna``).

  3. POSITIVE — measure ``watchy_v1_placed.placement.json`` against the real
     board through the step-2.2 checker (the harness ``placement_agreement``
     module) + that table. Exit nonzero unless EVERY declared constraint holds
     (USB on the east edge; both oscillators near the MCU; the LDO near the
     battery connector).

  4. NEGATIVE BATTERY — the all-codes-must-fire discipline. For each of the
     five constraint classes a DOCTORED extract (a moved footprint, an injected
     keepout area over the antenna, a shrunk +3V3 zone, a narrowed clearance)
     must fire EXACTLY its violation code, each paired with a control extract
     that still passes (so the doctoring, not a pre-existing failure, is what
     is caught); plus the two fail-closed codes (an unresolvable subject; an
     antenna keepout against the real board, which carries no NAMED rule area).
     All seven reserved ``PLACEMENT_*`` codes must fire or the run is RED —
     counted and printed as ``N/N placement codes fired``.

The separation primitive's negative here runs against a doctored FIXTURE
(injected SEP_A/SEP_B copper); its real-board exercise is recorded as deferred
to the Tinkerforge EVSE board's mains/SELV split (WyredPlanPlacement 2.3 /
WyredPlacementSemantics §3).

Composition: wyred-examples is the integration repo (it may depend on every
wyred repo), so this probe imports the harness EXTRACTORS + checker directly
(the ``watchy_agreement.py`` precedent) and drives the engine only as a
subprocess. It imports nothing from the engine in-process.
"""

from __future__ import annotations

import copy
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent            # wyred-examples/
WORKSPACE = HERE.parent                            # wyred-wz/

# Third-party ground-truth tree (WYRED_THIRD_PARTY override, else the workspace
# tree) — same pattern as watchy_agreement.py / pcb_extract.py.
THIRD_PARTY = Path(os.environ.get("WYRED_THIRD_PARTY")
                   or WORKSPACE / "third-party")
WATCHY_BOARD = THIRD_PARTY / "watchy" / "Watchy.kicad_pcb"

# Harness extractors + checker: flat modules on sys.path (ga019 style;
# WYRED_HARNESS_SRC override, else the sibling checkout).
HARNESS = Path(os.environ.get("WYRED_HARNESS_SRC")
               or WORKSPACE / "wyred-harness" / "harness")
sys.path.insert(0, str(HARNESS))

import pcb_extract                                  # noqa: E402
import placement_agreement as pa                    # noqa: E402
from pcb_geometry import (                          # noqa: E402
    Footprint, Pad, Zone, _bbox, extract_geometry)

# The engine (emit is a subprocess; the probe never imports wyred in-process).
ENGINE_SRC = WORKSPACE / "wyred" / "src"
PLACEMENT_CORPUS = HERE / "placement_watchy_corpus"
CORRESPONDENCE = HERE / "watchy_placement_correspondence.json"
ARTIFACT_STEM = "watchy_v1_placed"

# The seven reserved codes (WyredPlacementSemantics §8) — all must fire.
EXPECTED_CODES = frozenset({
    pa.NEAR_VIOLATION, pa.EDGE_VIOLATION, pa.KEEPOUT_VIOLATION,
    pa.THERMAL_VIOLATION, pa.SEPARATION_VIOLATION, pa.SUBJECT_UNRESOLVED,
    pa.GEOMETRY_MISSING})

# Plausible reference-designator classes per role (the correspondence-table
# honesty check: a mapped refdes must belong to its role's device class — no
# fuzzy NAME matching, an explicit kind gate).
ROLE_REFDES_CLASS = {
    "usb":     (("J", "P", "CN"),   "USB connector"),
    "mcu":     (("U",),             "MCU / IC"),
    "x40":     (("Y", "X"),         "crystal / oscillator"),
    "x32":     (("Y", "X"),         "crystal / oscillator"),
    "pmu":     (("U",),             "regulator IC"),
    "battery": (("J", "BT", "B"),   "battery connector"),
    "antenna": (("AE", "ANT", "E"), "chip antenna"),
}


# ---------------------------------------------------------------------------
# 1. emit the demonstration corpus (subprocess) -> the placement artifact
# ---------------------------------------------------------------------------

def emit_placement_artifact(out_dir: Path) -> Path:
    """Emit ``placement_watchy_corpus`` into ``out_dir`` (engine subprocess);
    return the path to ``watchy_v1_placed.placement.json``."""
    env = dict(os.environ)
    pypath = str(ENGINE_SRC)
    if env.get("PYTHONPATH"):
        pypath += os.pathsep + env["PYTHONPATH"]
    env["PYTHONPATH"] = pypath
    with tempfile.TemporaryDirectory(prefix="wyred-watchy-placement-cwd.") \
            as cwd:
        res = subprocess.run(
            [sys.executable or "python3", "-m", "wyred.emit",
             "--corpus-dir", str(PLACEMENT_CORPUS), "--out", str(out_dir)],
            cwd=cwd, env=env, capture_output=True, text=True)
    if res.returncode != 0:
        print(res.stdout)
        print(res.stderr, file=sys.stderr)
        raise SystemExit("EMIT FAILED: placement_watchy_corpus rc=%d"
                         % res.returncode)
    art = out_dir / ("%s.placement.json" % ARTIFACT_STEM)
    if not art.is_file():
        raise SystemExit("EMIT produced no %s.placement.json" % ARTIFACT_STEM)
    return art


# ---------------------------------------------------------------------------
# 2. validate the role->refdes correspondence table
# ---------------------------------------------------------------------------

def _refdes_prefix(refdes: str) -> str:
    m = re.match(r"[A-Za-z]+", refdes)
    return m.group(0) if m else ""


def validate_correspondence(mapping, geo) -> list:
    """Every mapped refdes must exist on the board AND match its role's device
    class. Returns a list of failure strings (empty == honest table)."""
    fails = []
    print("== correspondence table (role -> refdes, validated) ==")
    for role in sorted(mapping):
        classes, desc = ROLE_REFDES_CLASS.get(role, ((), "?"))
        for rd in mapping[role]:
            present = rd in geo.footprints
            kind_ok = _refdes_prefix(rd) in classes
            mark = "ok" if (present and kind_ok) else "FAIL"
            print("  [%s] %-8s -> %-5s (%s)" % (mark, role, rd, desc))
            if not present:
                fails.append("role %r refdes %r absent from the board extract"
                             % (role, rd))
            elif not kind_ok:
                fails.append("role %r refdes %r prefix %r is not a %s (%s)"
                             % (role, rd, _refdes_prefix(rd), desc,
                                "/".join(classes)))
    return fails


# ---------------------------------------------------------------------------
# 3. positive: every declared constraint holds against the real board
# ---------------------------------------------------------------------------

def positive(artifact_path: Path, mapping) -> int:
    """Run the step-2.2 checker over the emitted artifact + the real board.
    Returns the number of constraints that did NOT hold (0 == pass)."""
    print("== positive: %s vs the real Watchy board ==" % artifact_path.name)
    results = pa.check_placement_board(str(artifact_path), str(WATCHY_BOARD),
                                       mapping)
    bad = 0
    for r in results:
        detail = "; ".join("%s=%s" % (k, v) for k, v in r.measured.items()
                           if k not in ("per_pair", "per_subject", "per_role"))
        flags = ("  flags=%s" % ",".join(r.flags)) if r.flags else ""
        print("  [%s] %-18s (%s) declared=%s  %s%s"
              % ("ok" if r.verdict == "PASS" else r.verdict, r.id, r.kind,
                 r.declared, detail, flags))
        if r.verdict != "PASS":
            bad += 1
    print("  -> %d/%d declared constraints hold" % (len(results) - bad,
                                                     len(results)))
    return bad


# ---------------------------------------------------------------------------
# 4. negative battery: every PLACEMENT_* code must fire, doctoring caught
# ---------------------------------------------------------------------------

def _art(cid, kind, subjects, params) -> dict:
    return {"artifact": "watchy_neg", "path": "placement",
            "stamp": {"series": "A", "locks": {}},
            "constraints": [{"id": cid, "kind": kind, "subjects": subjects,
                             "declared_by": {"module": "WatchyNeg",
                                             "instance": ""},
                             "params": params}]}


def _rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _move_fp(geo, refdes, nx, ny):
    """Clone ``geo`` and translate one footprint so its courtyard centroid
    lands at (nx, ny) — a moved-component doctoring."""
    g = copy.deepcopy(geo)
    fp = g.footprint(refdes)
    bb = _bbox(fp.courtyard_points()) or fp.bbox()
    cx, cy = (bb[0] + bb[2]) / 2.0, (bb[1] + bb[3]) / 2.0
    dx, dy = nx - cx, ny - cy
    fp.courtyard = [[(x + dx, y + dy) for (x, y) in r] for r in fp.courtyard]
    fp.position = (fp.position[0] + dx, fp.position[1] + dy)
    for p in fp.pads:
        p.position = (p.position[0] + dx, p.position[1] + dy)
    return g


def _with_keepout(geo, name, ring):
    g = copy.deepcopy(geo)
    g.zones.append(Zone(net_id=0, net_name="", layers=["F.Cu"], outline=ring,
                        filled=[], is_keepout=True, name=name))
    return g


def _with_zone(geo, net, ring):
    g = copy.deepcopy(geo)
    g.zones.append(Zone(net_id=99, net_name=net, layers=["F.Cu"],
                        outline=ring, filled=[("F.Cu", ring)],
                        is_keepout=False, name=None))
    return g


def _with_sep_pads(geo, ax, bx):
    """Clone ``geo`` and add a footprint carrying two pads on nets SEP_A/SEP_B
    at x=ax and x=bx (a controllable clearance) — the separation FIXTURE."""
    g = copy.deepcopy(geo)
    pads = [Pad("1", 101, "SEP_A", "rect", (ax, 10.0), (2.0, 2.0), 0.0,
                ["F.Cu"]),
            Pad("2", 102, "SEP_B", "rect", (bx, 10.0), (2.0, 2.0), 0.0,
                ["F.Cu"])]
    g.footprints["SEPTEST"] = Footprint(
        "SEPTEST", "fixture", "top", (ax, 10.0), 0.0,
        [_rect(ax - 1, 9, ax + 1, 11)], False, pads)
    return g


def _first(artifact, geo, mapping, conn):
    return pa.check_placement(artifact, geo, mapping, conn)[0]


def negative_battery(geo, conn, mapping):
    """Run every doctored case; return (fired_codes, failures). Each case is a
    (label, expected_code, control_result, doctored_result) tuple; the control
    must PASS and the doctored must FAIL/UNRESOLVED with exactly its code."""
    print("== negative battery (all codes must fire; doctoring caught) ==")
    bad_map = dict(mapping)
    bad_map["x40"] = ["Y404"]              # a refdes absent from the board

    cases = [
        ("near: mcu moved far", pa.NEAR_VIOLATION,
         _first(_art("n", "near", ["x40", "mcu"], {"max_mm": 5.0}),
                geo, mapping, conn),
         _first(_art("n", "near", ["x40", "mcu"], {"max_mm": 5.0}),
                _move_fp(geo, "U4", 40, 40), mapping, conn)),
        ("edge: usb moved off the east edge", pa.EDGE_VIOLATION,
         _first(_art("e", "edge", ["usb"], {"side": "east", "tol_mm": 1.0}),
                geo, mapping, conn),
         _first(_art("e", "edge", ["usb"], {"side": "east", "tol_mm": 1.0}),
                _move_fp(geo, "J2", 85, 93), mapping, conn)),
        ("keepout: antenna_area injected over AE1", pa.KEEPOUT_VIOLATION,
         _first(_art("k", "keepout", ["antenna"], {"zone": "antenna_area"}),
                _with_keepout(geo, "antenna_area", _rect(10, 10, 15, 15)),
                mapping, conn),
         _first(_art("k", "keepout", ["antenna"], {"zone": "antenna_area"}),
                _with_keepout(geo, "antenna_area", _rect(87, 78, 93, 81)),
                mapping, conn)),
        ("thermal: +3V3 copper shrunk below the floor", pa.THERMAL_VIOLATION,
         _first(_art("t", "thermal", ["pmu"], {"copper_mm2": 150.0}),
                _with_zone(geo, "+3V3", _rect(30, 30, 50, 40)), mapping, conn),
         _first(_art("t", "thermal", ["pmu"], {"copper_mm2": 150.0}),
                _with_zone(geo, "+3V3", _rect(30, 30, 40, 40)), mapping, conn)),
        ("separation: SEP_A/SEP_B clearance narrowed", pa.SEPARATION_VIOLATION,
         _first(_art("s", "separation", ["SEP_A", "SEP_B"], {"min_mm": 6.0}),
                _with_sep_pads(geo, 0.0, 12.0), mapping, conn),
         _first(_art("s", "separation", ["SEP_A", "SEP_B"], {"min_mm": 6.0}),
                _with_sep_pads(geo, 0.0, 5.0), mapping, conn)),
        ("subject: x40 mapped to an absent refdes", pa.SUBJECT_UNRESOLVED,
         _first(_art("u", "near", ["x40", "mcu"], {"max_mm": 5.0}),
                geo, mapping, conn),
         _first(_art("u", "near", ["x40", "mcu"], {"max_mm": 5.0}),
                geo, bad_map, conn)),
        ("geometry: antenna keepout, real board has no named area",
         pa.GEOMETRY_MISSING,
         None,       # no control: the real board simply cannot satisfy it
         _first(_art("g", "keepout", ["antenna"], {"zone": "antenna_area"}),
                geo, mapping, conn)),
    ]

    fired = set()
    fails = []
    for label, want, control, doctored in cases:
        if control is not None and control.verdict != "PASS":
            fails.append("%s: control did NOT pass (%s/%s)"
                         % (label, control.verdict, control.code))
        got = doctored.code
        if got != want:
            fails.append("%s: fired %s, expected %s"
                         % (label, got, want))
        else:
            fired.add(want)
        ctl = "control ok" if control is None or control.verdict == "PASS" \
            else "CONTROL BAD"
        print("  [%s] %-46s -> %s (%s)"
              % ("ok" if got == want else "FAIL", label, got or "-", ctl))
    missing = EXPECTED_CODES - fired
    if missing:
        fails.append("codes that never fired: %s" % ", ".join(sorted(missing)))
    print("  %d/%d placement codes fired: %s"
          % (len(fired & EXPECTED_CODES), len(EXPECTED_CODES),
             ", ".join(sorted(fired & EXPECTED_CODES))))
    return fired, fails


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main() -> int:
    if not WATCHY_BOARD.is_file():
        print("watchy_placement_agreement: SETUP — board not present at %s"
              % WATCHY_BOARD)
        return 2
    if not ENGINE_SRC.is_dir() or not PLACEMENT_CORPUS.is_dir():
        print("watchy_placement_agreement: SETUP — engine/corpus missing")
        return 2

    print("watchy_placement_agreement: measuring %s" % WATCHY_BOARD)
    mapping = json.loads(CORRESPONDENCE.read_text())
    geo = extract_geometry(str(WATCHY_BOARD))
    conn = pcb_extract.extract_pcb(str(WATCHY_BOARD))
    for esc in geo.escalations:
        print("  [geometry note] %s" % esc)

    failures = []
    failures += validate_correspondence(mapping, geo)

    with tempfile.TemporaryDirectory(prefix="wyred-watchy-placement.") as tmp:
        artifact = emit_placement_artifact(Path(tmp))
        bad = positive(artifact, mapping)
    if bad:
        failures.append("%d declared constraint(s) do NOT hold on the real "
                        "board" % bad)

    fired, neg_fails = negative_battery(geo, conn, mapping)
    failures += neg_fails

    print("-" * 72)
    if failures:
        print("WATCHY PLACEMENT AGREEMENT: FAIL")
        for f in failures:
            print("  - %s" % f)
        return 1
    print("WATCHY PLACEMENT AGREEMENT: PASS (4/4 constraints hold on the real "
          "board; %d/%d placement codes fired)"
          % (len(EXPECTED_CODES), len(EXPECTED_CODES)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
