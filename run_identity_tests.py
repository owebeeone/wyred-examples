#!/usr/bin/env python3
"""Tests for part paths, printed numbers, releases, locks and problem reports.

GATE-WIRED: ``run_gate.py`` runs this. Each test writes a small design into its
own temporary folder, builds it with ``python3 -m wyred.emit`` and looks only at
the files that come out. Nothing here imports the engine.

    python3 wyred-examples/run_identity_tests.py
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = Path(os.environ.get("WYRED_ENGINE_SRC") or HERE.parent / "wyred" / "src")
VALIDATE = HERE.parent / "wyred-contract" / "tools" / "validate.py"

DESIGN = '''
from wyred import Module, demand, ground, provide, rail, use{imports}
from wyred.parts import PartProto, Realization, register_builder, term


def cap(name, volts=3.3, **kw):
    return PartProto(
        name=name, value="100nF", kind="capacitor", prefix="C", generated=True,
        derived="near the supply pin",
        terminals=[term("1", "passive"), term("2", "passive")],
        power_pins=[("1", volts)], ground_pins=["2"], **kw)


def supply(role, pools):
    return [PartProto(
        value="SRC", kind="source", prefix="J",
        terminals=[term("1", "power_out", prov_v=3.3), term("2", "ground")],
        rail_pins=[("1", 3.3, "+3V3")], ground_pins=["2"])]


def load(role, pools):
    chip = PartProto(
        value="CHIP", kind="mcu", prefix="U",
        terminals=[term("1", "power_in", req_v=3.3), term("2", "ground")],
        power_pins=[("1", 3.3)], ground_pins=["2"], {chip})
    return Realization(parts=[chip, {caps}])


register_builder("t_supply", supply)
register_builder("t_load", load)


class Supply(Module):
    kind = "t_supply"
    out = provide("power", volts=3.3, rail="+3V3")


class Load(Module):
    kind = "t_load"
    pwr = demand("power", volts=3.3)


class Board(Module, intent="board"):
    v33 = rail("+3V3", 3.3)
    gnd = ground("GND")
    src = use(Supply)
{body}
'''
CAPS = 'cap("vdd_1"), cap("vdd_2")'
BODY = "    a = use(Load)\n    b = use(Load)"


class Build:
    """One design folder; ``build`` may be called again after an edit."""

    def __init__(self, folder: str, db: bool = False):
        self.src, self.out = Path(folder, "src"), Path(folder, "out")
        self.src.mkdir()
        self.db = Path(folder, "db") if db else None
        if db:
            self.record("1.0")

    def record(self, rev: str) -> None:
        own = self.db / "components" / "acme" / "ch" / "chip.json"
        own.parent.mkdir(parents=True, exist_ok=True)
        own.write_text(json.dumps({"rev": rev}))

    def build(self, *flags: str, caps=CAPS, body=BODY, chip="", imports="",
              top="", keep_out=False):
        (self.src / "board.py").write_text(top + DESIGN.format(
            caps=caps, body=body, chip=chip, imports=imports))
        if self.out.exists() and not keep_out:
            for f in self.out.iterdir():
                f.unlink()
        db = ("--parts-db", str(self.db)) if self.db else ()
        run = subprocess.run(
            [sys.executable, "-B", "-m", "wyred.emit", "--corpus-dir",
             str(self.src), "--out", str(self.out), *db, *flags],
            env={**os.environ, "PYTHONPATH": str(ENGINE)},
            capture_output=True, text=True, timeout=60)
        self.code, self.text = run.returncode, run.stdout + run.stderr
        return self

    def read(self, kind: str):
        path = self.out / ("board.%s.json" % kind)
        return json.loads(path.read_text()) if path.exists() else None

    def numbers(self):
        return self.read("numbers")["numbers"]


def paths(d):
    d.build()
    got = {c["path"]: c["refdes"] for c in d.read("l2")["components"]}
    assert set(got) == {"src", "a", "a/vdd_1", "a/vdd_2", "b", "b/vdd_1",
                        "b/vdd_2"}, got
    assert got == d.numbers()
    checked = subprocess.run([sys.executable, str(VALIDATE), "--tree",
                              str(d.out), "--canonical"],
                             capture_output=True, text=True)
    assert checked.returncode == 0, checked.stdout


def missing_name(d):
    d.build(caps='cap(""), cap("vdd_2")')
    assert d.code and "PART_NAME_MISSING" in d.text, d.text


def name_clash(d):
    d.build(caps='cap("vdd"), cap("vdd")')
    assert d.code and "PART_NAME_CLASH" in d.text, d.text


def problem_points_at_source(d):
    d.build(caps='cap("vdd"), cap("vdd")')
    found = d.read("problems")["problems"][0]
    lines = (d.src / "board.py").read_text().splitlines()
    assert found["code"] == "PART_NAME_CLASH", found
    assert found["source"]["file"].endswith("board.py"), found
    assert "a = use(Load)" in lines[found["source"]["line"] - 1], found


def fixed_problem_is_gone(d):
    """The report of a failed build must not outlive its problem."""
    d.build(caps='cap("vdd"), cap("vdd")')
    old = d.out / "board.problems.json"
    text = old.read_text()
    d.build(keep_out=True)
    assert d.code == 0 and text and not old.exists(), d.text


def numbers_stay(d):
    """Adding and removing parts moves no other number, even though the parts
    are found in another order; a removed number is not used again."""
    before = d.build("--save", "board").numbers()
    more = d.build(caps='cap("bulk"), ' + CAPS).numbers()
    assert {p: n for p, n in more.items() if p in before} == before
    assert sorted(set(more) - set(before)) == ["a/bulk", "b/bulk"]
    assert not {more["a/bulk"], more["b/bulk"]} & set(before.values())

    d.build("--save", "board", caps='cap("vdd_2")')
    assert all(before[p] == n for p, n in d.numbers().items())
    gone = d.read("numbers")["unused"]
    assert gone == {p: before[p] for p in ("a/vdd_1", "b/vdd_1")}, gone
    later = d.build(caps='cap("vdd_2"), cap("new")').numbers()
    assert not {later["a/new"], later["b/new"]} & set(before.values()), later
    # and a part that comes back gets its old number back
    assert d.build().numbers() == before


def fixed_and_counted_mix(d):
    """A number written in the source is never handed to a counted part."""
    got = d.build(body="    a = use(Load)",
                  caps='cap("vdd_1"), cap("vdd_2", refdes="C1")').numbers()
    assert (got["a/vdd_1"], got["a/vdd_2"]) == ("C2", "C1"), got


def numbers_are_only_labels(d):
    """Other numbers, same circuit."""
    def circuit():
        graph = d.read("l2")
        path = {c["refdes"]: c["path"] for c in graph["components"]}
        return sorted((n["name"], sorted((path[r], pin) for r, pin in n["nodes"]))
                      for n in graph["nets"])
    plain, saved = d.build("--save", "board").numbers(), circuit()
    own = d.src / "board.numbers.json"
    doc = json.loads(own.read_text())
    swap = {"C1": "C4", "C4": "C1", "U1": "U7"}
    doc["numbers"] = {p: swap.get(n, n) for p, n in plain.items()}
    own.write_text(json.dumps(doc))
    assert d.build().numbers() == doc["numbers"] != plain
    assert circuit() == saved


def rename_keeps_numbers(d):
    before = d.build("--save", "board").numbers()
    body = '    first = use(Load)\n    b = use(Load)'
    lost = d.build(body=body).numbers()
    assert lost["first"] != before["a"]
    kept = d.build(body=body + '\n    moved = renamed("a", "first")',
                   imports=", renamed").numbers()
    assert kept == {re.sub(r"^a(?=/|$)", "first", p): n
                    for p, n in before.items()}, kept


def renumber_on_request(d):
    d.build("--save", "board")
    d.build("--save", "board", caps='cap("vdd_2")')
    own = d.src / "board.numbers.json"
    order = d.src / "order.txt"
    order.write_text("b/vdd_2\na/vdd_2\n")
    subprocess.run([sys.executable, "-B", "-m", "wyred.numbers", "renumber",
                    str(own), "--order", str(order)], check=True,
                   env={**os.environ, "PYTHONPATH": str(ENGINE)},
                   capture_output=True)
    doc = json.loads(own.read_text())
    assert (doc["numbers"]["b/vdd_2"], doc["numbers"]["a/vdd_2"]) == ("C1", "C2")
    assert "unused" not in doc
    assert d.build(caps='cap("vdd_2")').numbers() == doc["numbers"]


def release_names_the_design(d):
    d.build()
    files = [json.loads(f.read_text())["release"] for f in d.out.iterdir()]
    assert len(files) > 5 and len(set(files)) == 1, files
    d.build(top="# a comment moves every line and changes nothing\n\n")
    assert d.read("l2")["release"] == files[0]
    d.build(caps='cap("vdd_1"), cap("vdd_2", fitted=False)')
    assert d.read("l2")["release"] != files[0]


def lock_stops_a_changed_part(d):
    chip = 'part="acme/chip"'
    d.build("--save", "board", chip=chip)
    assert d.code == 0, d.text
    first = d.read("lock")["parts"]["acme/chip"]
    assert first.startswith("sha256:")
    assert d.build(chip=chip).code == 0, d.text
    d.record("2.0")
    d.build(chip=chip)
    assert d.code and "LOCK_CHANGED" in d.text and "acme/chip" in d.text, d.text
    d.build("--update-lock", chip=chip)
    assert d.code == 0 and d.read("lock")["parts"]["acme/chip"] != first


def unknown_part(d):
    d.build(chip='part="acme/none"')
    assert d.code and "PART_UNKNOWN" in d.text, d.text


def finished_wants_every_part(d):
    chip = 'part="acme/chip"'
    assert d.build(chip=chip).code == 0, d.text
    d.build("--finished", chip=chip, caps='cap("vdd_1", fitted=False)')
    assert d.code, d.text
    lacking = [p["parts"] for p in d.read("problems")["problems"]
               if p["code"] == "PART_NOT_CHOSEN"]
    assert lacking == [["src"]], lacking        # not the part left off the board


WITH_DB = (lock_stops_a_changed_part, unknown_part, finished_wants_every_part)
TESTS = (paths, missing_name, name_clash, problem_points_at_source, fixed_problem_is_gone,
         numbers_stay, fixed_and_counted_mix, numbers_are_only_labels,
         rename_keeps_numbers,
         renumber_on_request, release_names_the_design, *WITH_DB)


def run(test):
    with tempfile.TemporaryDirectory() as folder:
        d = Build(folder, db=test in WITH_DB)
        try:
            test(d)
        except Exception as exc:                # noqa: BLE001 - report them all
            return "%s: %s\n%s" % (type(exc).__name__, exc,
                                   getattr(d, "text", "")[-600:])
    return ""


def main() -> int:
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(run, TESTS))
    for test, why in zip(TESTS, results):
        print("%s %s%s" % ("FAIL" if why else "PASS", test.__name__,
                           "\n  " + why if why else ""))
    bad = sum(map(bool, results))
    print("IDENTITY TESTS: %s (%d of %d)" % (
        "FAIL" if bad else "PASS", len(TESTS) - bad, len(TESTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
