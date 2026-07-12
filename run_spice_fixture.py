#!/usr/bin/env python3
"""wyred-examples run_spice_fixture — the SPICE ``.cir`` emitter unit driver.

WyredPlanSpice step 1.2. A run_gate-style, subprocess-first driver proving the
``build_cir`` data path end to end over the committed ``spice_fixture/`` corpus
(NOT the ga019 golden corpus, and NOT the step-1.3 census intent). It asserts
the step-1.2 mechanical acceptance:

  1. EMIT + GATING: emit ``spice_fixture/`` into a temp dir as a subprocess
     (``python3 -m wyred.emit``) and assert EXACTLY the two modelling intents
     produce a ``.cir`` — the fully-modelled ``spice_fix_source_load`` and the
     explicitly-requested ``spice_fix_confess``.
  2. DETERMINISM: a second emit into a fresh temp dir reproduces every ``.cir``
     and ``.cir.json`` byte-for-byte (the deck is a pure function of the
     primaries).
  3. GOLDEN: both decks + sidecars reproduce the committed ``spice_fixture_
     expected/`` fixture byte-for-byte.
  4. CONFESSION COMPLETENESS: the fully-modelled intent confesses NOTHING
     (``not_simulated == []``); the requested intent's confession names EVERY
     unmodelled refdes — cross-checked against an INDEPENDENT classification of
     the emitted ``.l2`` (confession over a silently thinner deck, §0/§5).
  5. REBUILD from on-disk primaries (``wyred.rebuild --all``) as a subprocess —
     covers and passes the ``.cir`` (spice models ride the L2, §7).
  6. NEGATIVE (rebuild has TEETH over the deck): a corrupted ``.cir`` and a
     corrupted ``.cir.json`` each make ``wyred.rebuild`` go red and name the
     path — proof the honesty check actually reads the deck, not just its
     neighbours.

Exit 0 iff every check passes. NOT wired into run_gate.py (that is step 1.3's
gate-wired probe intent + battery); run it directly:

    python3 wyred-examples/run_spice_fixture.py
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
FIXTURE = HERE / "spice_fixture"
EXPECTED = HERE / "spice_fixture_expected"

MODELLED_INTENT = "spice_fix_source_load"
CONFESS_INTENT = "spice_fix_confess"
CIR_INTENTS = sorted((MODELLED_INTENT, CONFESS_INTENT))

# An INDEPENDENT re-statement of the §2 auto-map table (deliberately NOT
# imported from the engine): the confession-completeness check must not trust
# the emitter's own classifier.
_AUTOMAP_KINDS = frozenset({"resistor", "capacitor", "inductor", "diode"})


def _env():
    full = dict(os.environ)
    pypath = str(ENGINE_SRC)
    if full.get("PYTHONPATH"):
        pypath += os.pathsep + full["PYTHONPATH"]
    full["PYTHONPATH"] = pypath
    return full


def _emit(out_dir, label):
    argv = [sys.executable or "python3", "-m", "wyred.emit",
            "--corpus-dir", str(FIXTURE), "--out", str(out_dir)]
    res = subprocess.run(argv, cwd=str(HERE), env=_env(),
                         capture_output=True, text=True)
    if res.returncode != 0:
        print("[%s] emit exit=%d\n%s\n%s"
              % (label, res.returncode, res.stdout, res.stderr))
    return res.returncode


def _rebuild(out_dir, label):
    argv = [sys.executable or "python3", "-m", "wyred.rebuild",
            "--dir", str(out_dir), "--all"]
    res = subprocess.run(argv, cwd=str(HERE), env=_env(),
                         capture_output=True, text=True)
    return res.returncode, res.stdout + res.stderr


def _looks_numeric(value):
    """A crude, independent 'does this passive value read as a magnitude'
    test — enough to classify the fixture without importing the emitter: a
    leading digit (after an optional sign / dot) means the auto-map can render
    it. 'ASIC-BB' / 'RLOAD' do not qualify."""
    s = str(value).strip().lstrip("+-")
    return bool(s) and (s[0].isdigit() or (s[0] == "." and s[1:2].isdigit()))


def _independently_unmodelled(l2):
    """The refdes set an INDEPENDENT reading of the L2 says has no spice model
    (no ``spice_model`` attr, and not an auto-mappable passive)."""
    out = set()
    for c in l2.get("components", []):
        attrs = c.get("attrs") or {}
        if isinstance(attrs.get("spice_model"), dict):
            continue
        if c.get("kind") in _AUTOMAP_KINDS and _looks_numeric(c.get("value")):
            continue
        out.add(c["refdes"])
    return out


def check_emit_and_gating(out_dir):
    fails = []
    cirs = sorted(p.name[:-len(".cir")] for p in out_dir.glob("*.cir"))
    if cirs != CIR_INTENTS:
        fails.append("expected exactly %s to emit a .cir, got %s"
                     % (CIR_INTENTS, cirs))
    for name in cirs:
        if not (out_dir / ("%s.cir.json" % name)).exists():
            fails.append("%s.cir has no %s.cir.json sidecar" % (name, name))
    return fails


def check_determinism(dir_a, dir_b):
    fails = []
    for name in CIR_INTENTS:
        for ext in (".cir", ".cir.json"):
            a = (dir_a / (name + ext)).read_text()
            b = (dir_b / (name + ext)).read_text()
            if a != b:
                fails.append("%s%s differs across two emits (nondeterministic)"
                             % (name, ext))
    return fails


def check_golden(out_dir):
    fails = []
    for name in CIR_INTENTS:
        for ext in (".cir", ".cir.json"):
            got = (out_dir / (name + ext)).read_text()
            want_path = EXPECTED / (name + ext)
            if not want_path.exists():
                fails.append("golden %s missing" % want_path.name)
                continue
            if got != want_path.read_text():
                fails.append("%s%s does not match committed golden" % (name, ext))
    return fails


def check_confession(out_dir):
    fails = []
    # fully-modelled intent confesses nothing
    side_m = json.loads((out_dir / (MODELLED_INTENT + ".cir.json")).read_text())
    if side_m["not_simulated"]:
        fails.append("%s is fully modelled but confesses %s"
                     % (MODELLED_INTENT, side_m["not_simulated"]))
    if not side_m["modelled"]:
        fails.append("%s emitted a deck with no modelled elements"
                     % MODELLED_INTENT)
    # requested intent names EVERY unmodelled refdes, cross-checked vs L2
    side_c = json.loads((out_dir / (CONFESS_INTENT + ".cir.json")).read_text())
    l2 = json.loads((out_dir / (CONFESS_INTENT + ".l2.json")).read_text())
    confessed = {e["refdes"] for e in side_c["not_simulated"]}
    truth = _independently_unmodelled(l2)
    if confessed != truth:
        fails.append("%s confession names %s but the L2's unmodelled set is %s "
                     "(confession must name EVERY unmodelled refdes)"
                     % (CONFESS_INTENT, sorted(confessed), sorted(truth)))
    if not truth:
        fails.append("%s fixture is meant to be PARTIALLY modelled but the L2 "
                     "has no unmodelled part" % CONFESS_INTENT)
    # the confessed part must be absent from the deck's element cards, and
    # every modelled part present
    deck = (out_dir / (CONFESS_INTENT + ".cir")).read_text()
    for refdes in confessed:
        # element name is <letter><refdes>; the refdes must not appear as a card
        if any(line.split()[0].endswith(refdes) and not line.startswith("*")
               for line in deck.splitlines() if line and line[0].isalpha()):
            fails.append("%s: confessed %s still appears as a deck element"
                         % (CONFESS_INTENT, refdes))
    return fails


def check_rebuild(out_dir):
    fails = []
    code, log = _rebuild(out_dir, "rebuild")
    if code != 0:
        fails.append("rebuild --all went red over the emitted tree:\n%s" % log)
    return fails


def check_rebuild_has_teeth(src_dir, scratch):
    """Corrupt the deck and its sidecar (separately) and require rebuild to go
    RED and NAME the path — proof the honesty check reads the .cir itself."""
    fails = []
    for ext, tag in ((".cir", "cir"), (".cir.json", "cir.json")):
        work = scratch / ("tamper_%s" % tag)
        if work.exists():
            shutil.rmtree(work)
        shutil.copytree(src_dir, work)
        target = work / (MODELLED_INTENT + ext)
        text = target.read_text()
        # a byte-level tamper that survives as valid-enough to be read back
        if ext == ".cir":
            target.write_text(text.replace("RR1 VIN 0 1k",
                                           "RR1 VIN 0 2k"))
        else:
            side = json.loads(text)
            side["modelled"]["R1"] = "C"       # a forged model letter
            target.write_text(json.dumps(side, indent=2, sort_keys=True) + "\n")
        code, log = _rebuild(work, "tamper_%s" % tag)
        if code == 0:
            fails.append("rebuild stayed GREEN after corrupting %s%s — the "
                         "honesty check does not actually read the deck"
                         % (MODELLED_INTENT, ext))
        elif tag not in log:
            fails.append("rebuild went red for a corrupted %s but did not name "
                         "%r in its output:\n%s" % (ext, tag, log))
    return fails


def main():
    tmp = Path(tempfile.mkdtemp(prefix="wyred-spice-fixture-"))
    try:
        det1, det2 = tmp / "emit1", tmp / "emit2"
        if _emit(det1, "emit1") != 0:
            print("FAIL: fixture emit (emit1) did not exit 0")
            return 1
        if _emit(det2, "emit2") != 0:
            print("FAIL: fixture emit (emit2) did not exit 0")
            return 1

        checks = [
            ("emit + gating", check_emit_and_gating(det1)),
            ("determinism", check_determinism(det1, det2)),
            ("golden byte-identity", check_golden(det1)),
            ("confession completeness", check_confession(det1)),
            ("rebuild from primaries", check_rebuild(det1)),
            ("rebuild has teeth", check_rebuild_has_teeth(det1, tmp)),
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
