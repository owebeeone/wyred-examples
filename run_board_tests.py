#!/usr/bin/env python3
"""Build the example boards from wyred source alone, and check the result in KiCad.

    ../wyred-3d/.venv/bin/python run_board_tests.py

Needs wyred-3d's environment (AnchorSCAD) and KiCad; skips loudly without KiCad. No router
is needed: positions and tracks come from ``boards/saved``, which is refused when what they
depend on has changed. Takes about a minute.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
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
at = lambda q: [pcbnew.ToMM(q.x), pcbnew.ToMM(q.y)]
vias = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
chip = [p for f in b.GetFootprints() if f.GetReference() == "U2" for p in f.Pads() if p.GetNumber() == "57"][0]
print("PADS " + json.dumps({"pads": pads, "open": b.GetConnectivity().GetUnconnectedCount(False),
    "chip_vias": sum(chip.HitTest(v.GetPosition()) and v.GetNetname() == chip.GetNetname() for v in vias),
    "widths": sorted({(t.GetNetname() in ("VBUS", "VSYS"), round(pcbnew.ToMM(t.GetWidth()), 3))
                      for t in b.GetTracks() if t.GetClass() == "PCB_TRACK"}),
    "rows": {f.GetReference(): [[p.GetNetname(), *at(p.GetPosition())] for p in f.Pads()]
             for f in b.GetFootprints() if f.GetReference() in ("J3", "J4")},
    "texts": [[t.GetText(), *at(t.GetBoundingBox().GetCenter())] for t in b.GetDrawings()
              if t.GetClass() == "PCB_TEXT" and t.GetLayer() == pcbnew.B_SilkS]}))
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


def command(source: Path, emitted: Path, out: Path, saved: Path, *more):
    return [sys.executable, "-W", "ignore", "-m", "wyred_layout", source, "--circuit",
            emitted / (CIRCUIT + ".l2.json"), "--parts-db", WORKSPACE / "wyred-parts/db",
            "--out", out, "--saved", saved, *more]


def build(*args):
    return run(command(*args))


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
    done = run([sys.executable, "-m", "wyred_kicad.route", folder / NAME, "--check-only"])
    return done.returncode == 1 and "KiCad: " in done.stdout      # a crash is not "caught"


def edited(folder: Path, *changes) -> Path:
    """A copy of the board's source with something changed."""
    folder.mkdir()
    shutil.copyfile(HERE / "boards/blocks.py", folder / "blocks.py")
    text = (HERE / "boards" / SOURCE).read_text()
    for old, new in changes:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    (folder / SOURCE).write_text(text)
    return folder / SOURCE


def resaved(folder: Path, change) -> Path:
    """A copy of the saved file with something changed."""
    folder.mkdir()
    data = json.loads((HERE / "boards/saved" / (NAME + ".layout.json")).read_text())
    change(data)
    (folder / (NAME + ".layout.json")).write_text(json.dumps(data))
    return folder


def names_by_their_pins(circuit, found):
    """Every name printed for a header pin: is the nearest pin of the row the right one?"""
    functions = {(c["refdes"], str(t["name"])): t.get("function") or "" for c in circuit["components"]
                 for t in c["terminals"]}
    chip = {net["name"]: functions["U2", str(pin)] for net in circuit["nets"]
            for ref, pin in net["nodes"] if ref == "U2"}
    rails = {n["name"] for n in circuit["nets"] if n["kind"] in ("ground", "power", "rail")}
    count, wrong = 0, []
    for ref, pins in found["rows"].items():
        want = [net if net in rails else chip[net] for net, _, _ in pins]
        want = [w.replace("GPIO", "GP").replace("_ADC", "_A").replace("+3V3", "3.3V") for w in want]
        for text, x, y in found["texts"]:
            if text in want and abs(x - pins[0][1]) < 7.5:
                near = min(range(len(pins)), key=lambda i: abs(pins[i][2] - y))
                count += 1
                if want[near] != text:
                    wrong.append((ref, near + 1, text))
    return count, wrong


def family(pid: int):
    """Every process that descends from this one."""
    rows = [line.split(None, 2) for line in subprocess.run(
        ["ps", "-axo", "pid=,ppid=,command="], text=True, stdout=subprocess.PIPE).stdout.splitlines()]
    found, more = {}, {str(pid)}
    while more:
        more = {r[0] for r in rows if r[1] in more and r[0] not in found}
        found.update({r[0]: r[2] for r in rows if r[0] in more})
    return found


def stopped(sign, seconds: float, *args) -> bool:
    """Start a build, stop it after some seconds, and see whether anything is left of it."""
    path = os.pathsep.join(str(WORKSPACE / p) for p in ("wyred-3d/src", "wyred-kicad", "wyred/src"))
    proc = subprocess.Popen([str(a) for a in args], cwd=HERE, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, env=dict(os.environ, PYTHONPATH=path))
    word, limit = seconds if isinstance(seconds, tuple) else (None, seconds)
    until = time.monotonic() + limit
    while time.monotonic() < until and not (word and any(word in c for c in family(proc.pid).values())):
        time.sleep(0.3)
    children = family(proc.pid)
    proc.send_signal(sign)
    proc.wait(15)
    until = time.monotonic() + 8
    while time.monotonic() < until:
        rows = subprocess.run(["ps", "-axo", "pid=,command="], text=True, stdout=subprocess.PIPE).stdout
        left = {line.split(None, 1)[0]: line.split(None, 1)[1] for line in rows.splitlines()}
        if not any(left.get(p) == c for p, c in children.items()):
            break
        time.sleep(0.3)
    else:
        return False
    return len(children) >= 2 and (not word or any(word in c for c in children.values()))


def main() -> int:
    sys.path.insert(0, str(WORKSPACE / "wyred-kicad"))
    from wyred_kicad.boardbuild import find_bundled_python
    python = find_bundled_python()
    if sys.argv[1:] == ["--can-run"]:
        return 0 if python else 1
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
        ok(found["chip_vias"] == 9, "the chip's ground pad has its 9 vias (%d)" % found["chip_vias"])
        ok(found["widths"] == [[False, 0.2], [True, 0.5]], "every track has its full width %s"
           % ([w for _, w in found["widths"]]))
        count, wrong = names_by_their_pins(circuit, found)
        ok(count == 40 and not wrong, "all %d pin names stand nearest their own pin %s" % (count, wrong or ""))
        hidden = [line for line in one.stdout.splitlines() if line.startswith("check turned off: ")]
        ok(len(hidden) == 5 and not any("no reason" in h for h in hidden),
           "the %d checks that are off are listed with their reasons" % len(hidden))
        first = circuit["nets"][3]["nodes"][0]
        circuit["nets"][4]["nodes"].append(circuit["nets"][3]["nodes"].pop(0))
        ok(bool(differences(circuit, found)[1]), "a pin on the wrong signal (%s.%s) is caught" % tuple(first))

        def signals(layout):
            return [t for t in layout["tracks"] if t["net"].startswith("core.flash")]

        def thin(d):
            for t in d["tracks"]:
                if t["net"] in ("VBUS", "VSYS"):
                    t["width"] = 0.127

        breaks = {"a missing track": lambda d: d["tracks"].remove(signals(d)[0]),
                  "a moved part": lambda d: d["parts"][5].update(
                      at=[d["parts"][5]["at"][0] + 0.6, d["parts"][5]["at"][1]]),
                  "a track that is too thin": lambda d: signals(d)[0].update(width=0.05),
                  "a supply drawn at the factory's limit": thin}
        with ThreadPoolExecutor(4) as pool:
            codes = pool.map(lambda kv: damaged(out, tmp / kv[0].replace(" ", "_"), kv[1]),
                             breaks.items())
            for what, caught in zip(breaks, codes):
                ok(caught, "%s is caught" % what)

        def hole(d):
            next(p for p in d["parts"] if p["role"] == "mounting/4")["at"][0] += 0.3
        label = ('reset = Label("RST"', 'reset = Label("RES"')
        loose = ('crowded = Checks("ignore", ("courtyards_overlap",)', 'crowded = Checks("ignore", ("%s",)')
        trials = {
            "a changed rule": (["LAYOUT_STALE"], edited(tmp / "e1", ("spacing=17.78", "spacing=17.80")), saved),
            "a saved screw hole in another place": (["LAYOUT_RULE_BROKEN", "mounting/4"], source,
                                                   resaved(tmp / "r1", hole)),
            "a saved board without the chip's vias": (["LAYOUT_RULE_BROKEN", "9 vias"], source, resaved(
                tmp / "r2", lambda d: d.update(vias=[v for v in d["vias"] if not v.get("fixed")]))),
            "a saved file of another version": (["LAYOUT_SAVED"], source, resaved(
                tmp / "r3", lambda d: d.update(format="wyred.layout/99"))),
            "a position written as text": (["LAYOUT_SAVED"], source, resaved(
                tmp / "r6", lambda d: d["parts"][3]["at"].__setitem__(0, "17.0"))),
            "a saved board whose tracks name another signal": (["core.flash", "too thin: VBUS"], source, resaved(
                tmp / "r7", lambda d: [t.update(net="core.flash.qspi.clk", width=0.2)
                                       for t in d["tracks"] if t["net"] == "VBUS"])),
            "a mistyped word": (["LAYOUT_SOURCE", SOURCE + " line"], edited(
                tmp / "e6", ("spacing = Spacing(0.3)", "spacing = Spcing(0.3)")), saved),
            "a damaged saved file": (["LAYOUT_SAVED"], source, resaved(tmp / "r4", lambda d: d.pop("inputs"))),
            "turning off the check for open connections": (["LAYOUT_LOOSENED", "unconnected_items"], edited(
                tmp / "e2", (loose[0], loose[1] % "unconnected_items")), saved),
            "a misspelt check": (["LAYOUT_LOOSENED", "courtyard_overlap"], edited(
                tmp / "e3", (loose[0], loose[1] % "courtyard_overlap")), saved)}
        emit = tmp / "emit"
        with ThreadPoolExecutor(5) as pool:
            runs = pool.map(lambda t: build(t[1], emit, tmp / ("t-" + t[1].parent.name + t[2].name), t[2]),
                            trials.values())
            for (what, (words, *_)), done in zip(trials.items(), runs):
                if "tracks name another" in what:       # made, checked, and found too thin
                    ok(done.returncode == 1 and words[1] in done.stdout, "%s is caught" % what)
                    continue
                ok(done.returncode == 2 and all(word in done.stdout for word in words),
                   "%s is refused %s" % (what, "" if done.returncode == 2 else done.stdout[-300:]))

        # A label is not worth a new layout.
        relabelled = edited(tmp / "e4", label)
        done = build(relabelled, emit, tmp / "d", saved)
        was, now = (json.loads((f / (NAME + ".layout.json")).read_text()) for f in (out, tmp / "d"))
        spots = [[(p["role"], p["at"], p["angle"]) for p in d["parts"]] for d in (was, now)]
        ok(done.returncode == 0 and spots[0] == spots[1] and was["tracks"] == now["tracks"]
           and "RES" in {t["text"] for t in now["texts"]}, "another label keeps every position and track")

        # The saved folder is never cleared as if it were the output.
        both = resaved(tmp / "both", lambda d: None)
        (tmp / "link").symlink_to(both)
        before = (both / (NAME + ".layout.json")).read_bytes()
        for where, more in ((both, ()), (tmp / "link", ()), (both, ("--update-saved", "--router", "/x"))):
            done = build(source, emit, where, both, *more)
            ok(done.returncode == 2 and "LAYOUT_SAVED" in done.stdout
               and (both / (NAME + ".layout.json")).read_bytes() == before,
               "one folder for output and saved file is refused, and the file is kept")

        # A build that fails leaves nothing of an earlier one, and two never share a folder.
        failed = build(edited(tmp / "e5", ("spacing=17.78", "spacing=17.80")), emit, tmp / "d", saved)
        left = [p.name for p in (tmp / "d").glob(NAME + ".*")]
        ok(failed.returncode == 2 and not left, "a failed build leaves no older board or report %s" % left)
        bare = resaved(tmp / "r5", lambda d: d.update(tracks=[], vias=[v for v in d["vias"] if v.get("fixed")]))
        with ThreadPoolExecutor(3) as pool:
            def one_of(job):
                time.sleep(job[0])
                return build(source, emit, tmp / "shared", job[1])
            bad, good, again = pool.map(one_of, ((0, bare), (0.5, saved), (1.0, saved)))
        ok(bad.returncode != 0 and all(d.returncode == 0 or "LAYOUT_BUSY" in d.stdout for d in (good, again)),
           "builds at the same time never pass a bad board (%d, %d, %d)"
           % (bad.returncode, good.returncode, again.returncode))

        # Stopped or killed, in either phase, a build leaves no process behind.
        hang = tmp / "hang.sh"
        hang.write_text("#!/bin/sh\nsleep 3331 &\nwait\n")
        hang.chmod(0o755)
        update = ["--update-saved", "--router", hang, "--starts", "3"]
        jobs = [("stopped while placing", signal.SIGTERM, 7.0, [*update, "--fresh", "--steps", "90000000"]),
                ("killed while placing", signal.SIGKILL, 7.0, [*update, "--fresh", "--steps", "90000000"]),
                ("stopped while routing", signal.SIGTERM, ("sleep 3331", 60.0), update),
                ("killed while routing", signal.SIGKILL, ("sleep 3331", 60.0), update)]
        with ThreadPoolExecutor(4) as pool:
            clean = pool.map(lambda j: stopped(j[1], j[2], *command(
                source, emit, tmp / j[0].replace(" ", "-"), resaved(tmp / ("k-" + j[0].replace(" ", "-")),
                                                                 lambda d: None), *j[3])), jobs)
            for job, good in zip(jobs, clean):
                ok(good, "a build %s leaves nothing running" % job[0])
    print("%s: %d failed" % ("FAIL" if FAILED else "PASS", len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
