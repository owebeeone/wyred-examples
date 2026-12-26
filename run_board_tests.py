#!/usr/bin/env python3
"""Build the example boards from wyred source alone, and check the result in KiCad.

    ../wyred-3d/.venv/bin/python run_board_tests.py

Needs wyred-3d's environment (AnchorSCAD) and KiCad; skips loudly without KiCad. No router
is needed: positions and tracks come from ``boards/saved``, which is refused when the source,
the circuit or a footprint has changed. Takes about half a minute.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parent
SOURCE, NAME, CIRCUIT = "easyduino_rp2040.py", "EasyduinoRP2040", "easyduino_rp2040_reva"
FAILED = []

# KiCad's own reading of the board: which net each pad is on, and which pads its tracks and
# copper really join.
_READ = """
import json, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
b.BuildConnectivity()
pads = [(f.GetReference(), p.GetNumber(), p.GetNetname()) for f in b.GetFootprints() for p in f.Pads()]
print("PADS " + json.dumps({"pads": pads, "open": b.GetConnectivity().GetUnconnectedCount(False)}))
"""


def ok(good: bool, what: str) -> None:
    print(("ok   " if good else "FAIL ") + what)
    if not good:
        FAILED.append(what)


def run(args, **more):
    path = os.pathsep.join(str(WORKSPACE / p) for p in ("wyred-3d/src", "wyred-kicad", "wyred/src"))
    env = dict(os.environ, PYTHONPATH=path + os.pathsep + str(HERE))
    return subprocess.run([str(a) for a in args], cwd=HERE, env=env, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **more)


def build(source: Path, emitted: Path, out: Path, saved: Path):
    return run([sys.executable, "-W", "ignore", "-m", "wyred_layout", source, "--circuit",
                emitted / (CIRCUIT + ".l2.json"), "--parts-db", WORKSPACE / "wyred-parts/db",
                "--out", out, "--saved", saved])


def read(python: str, pcb: Path):
    text = run([python, "-c", _READ, pcb]).stdout
    return json.loads(text.partition("PADS ")[2].splitlines()[0])


def differences(circuit, found):
    """Pins whose net on the board is not the one in the circuit."""
    want = {(ref, str(pin)): net["name"] for net in circuit["nets"] for ref, pin in net["nodes"]}
    seen = {}
    for ref, number, net in found["pads"]:
        if number:
            seen.setdefault((ref, number), set()).add("" if net.startswith("unconnected-") else net)
    bad = [k for k, net in want.items() if seen.get(k) != {net}]
    return len(want), bad + [k for k, nets in seen.items() if k not in want and nets != {""}]


def damaged(out: Path, folder: Path, change) -> int:
    """The same board with one thing broken: what does the final check say?"""
    folder.mkdir()
    for kind in ("board", "layout", "footprints"):
        shutil.copyfile(out / ("%s.%s.json" % (NAME, kind)), folder / ("%s.%s.json" % (NAME, kind)))
    file = folder / (NAME + ".layout.json")
    layout = json.loads(file.read_text())
    change(layout)
    file.write_text(json.dumps(layout))
    return run([sys.executable, "-m", "wyred_kicad.route", folder / NAME, "--check-only"]).returncode


def main() -> int:
    sys.path.insert(0, str(WORKSPACE / "wyred-kicad"))
    from wyred_kicad.boardbuild import find_bundled_python
    python = find_bundled_python()
    if python is None:
        print("!!! SKIPPED: KiCad is not installed, so no board was built or checked")
        return 0
    with tempfile.TemporaryDirectory(prefix="wyred-board.") as tmp:
        tmp = Path(tmp)
        made = run([sys.executable, "-m", "wyred.emit", "--corpus-dir", "easyduino_corpus", "--out",
                    tmp / "emit", "--parts-db", WORKSPACE / "wyred-parts/db"])
        ok(made.returncode == 0, "the circuit compiles")
        saved, source = HERE / "boards/saved", HERE / "boards" / SOURCE
        with ThreadPoolExecutor(4) as pool:
            one, two = pool.map(lambda n: build(source, tmp / "emit", tmp / n, saved), ("a", "b"))
        ok(one.returncode == 0, "the board builds, with no error in KiCad")
        print("     " + one.stdout.strip().replace("\n", "\n     "))
        if one.returncode:
            return 1
        out = tmp / "a"
        for kind in ("board.json", "layout.json", "footprints.json", "kicad_pcb"):
            file = "%s.%s" % (NAME, kind)
            same = (out / file).read_bytes() == (tmp / "b" / file).read_bytes()
            if kind != "kicad_pcb":                 # KiCad's fill varies by a hair each time
                ok(same, "a second build gives the same %s" % kind)
        circuit = json.loads((tmp / "emit" / (CIRCUIT + ".l2.json")).read_text())
        found = read(python, out / (NAME + ".kicad_pcb"))
        count, bad = differences(circuit, found)
        ok(not bad, "all %d connected pins are on the circuit's signals %s" % (count, bad or ""))
        ok(found["open"] == 0, "nothing is left unconnected (%d)" % found["open"])
        first = circuit["nets"][3]["nodes"][0]
        circuit["nets"][4]["nodes"].append(circuit["nets"][3]["nodes"].pop(0))
        ok(bool(differences(circuit, found)[1]), "a pin on the wrong signal (%s.%s) is caught" % tuple(first))

        def signals(layout):
            return [t for t in layout["tracks"] if t["net"].startswith("core.flash")]

        breaks = {"a missing track": lambda d: d["tracks"].remove(signals(d)[0]),
                  "a moved part": lambda d: d["parts"][5].update(
                      at=[d["parts"][5]["at"][0] + 0.6, d["parts"][5]["at"][1]]),
                  "a track that is too thin": lambda d: signals(d)[0].update(width=0.05)}
        with ThreadPoolExecutor(4) as pool:
            codes = pool.map(lambda kv: damaged(out, tmp / kv[0].replace(" ", "_"), kv[1]),
                             breaks.items())
            for what, code in zip(breaks, codes):
                ok(code == 1, "%s is caught" % what)
        other = tmp / "changed"
        other.mkdir()
        shutil.copyfile(HERE / "boards/blocks.py", other / "blocks.py")
        text = source.read_text()
        (other / SOURCE).write_text(text.replace("spacing=17.78", "spacing=17.80"))
        stale = build(other / SOURCE, tmp / "emit", tmp / "c", saved)
        ok("LAYOUT_STALE" in stale.stdout, "saved tracks are refused after the source changes")
    print("%s: %d failed" % ("FAIL" if FAILED else "PASS", len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
