"""A small helper for writing part builders: say what each end of a part joins.

An end is one of
  GND          the nearest ground
  3.3          the supply of that voltage (one of the role's power demands)
  Rail(v, n)   this pin drives the supply rail named n
  "CS"         a wire inside this role; every end with the same name joins it
  None         left open
The kit turns that into the engine's Realization. Pin numbers of real parts
come from the wyred-parts database, by pin name.
"""

import json
from collections import namedtuple
from pathlib import Path

from wyred.parts import PartProto, Realization, term
from easyduino_corpus.refdes import REFDES

GND = object()
Rail = namedtuple("Rail", "volts name")
# The chip resistors and capacitors these boards use, by the value written in
# the rule. A value that is not here gets no part: `emit --finished` says so.
CHIPS = {
    "resistor": {"1k": "1k", "5.1k": "5.1k", "27R": "27ohm", "33R": "33ohm", "10k": "10k",
                 "22.1k": "22.1k", "100k": "100k"},
    "capacitor": {"100nF": "100nf", "1uF": "1uf", "27p": "27pf", "22pF": "22pf"}}
PARTS_DB = Path(__file__).resolve().parents[2] / "wyred-parts" / "db"


def db_pins(part):
    """{pin name: [pin numbers]} of one wyred-parts entry."""
    entry = json.loads((PARTS_DB / (part + ".json")).read_text())
    out = {}
    for p in entry["pins"]:
        out.setdefault(p["name"], []).append(p["number"])
    return out


def by_label(role):
    """The role's demands, keyed by their own short name."""
    cut = len(role["id"]) + 1
    return {d["id"][cut:]: d for d in role.get("demands", [])}


def attr(role, name, default=None):
    """An attribute the design put on any demand or capability of the role
    (the engine does not hand a module's params to its part builder)."""
    for d in role.get("demands", []) + role.get("capabilities", []):
        if name in d.get("attrs", {}):
            return d["attrs"][name]
    return default


class Kit:
    def __init__(self, role):
        self.names = REFDES.get(role["id"], {})
        self.parts, self.wires = [], {}
        self.ports = {"require": {}, "provide": {}}

    def part(self, name, value, kind, prefix, pins, why=None,
             load=False, **kw):
        """``name`` says what the part is for, unique in the role; it may
        start with the rule it belongs to ("decouple/IOVDD_10").
        ``pins``: [(number, function, end)]. ``why`` marks a part that a
        rule brings; without it the part is the one the role asked for.
        ``load``: this two-pin part is itself what uses the supply."""
        i = len(self.parts)
        rule, _, short = name.rpartition("/")
        if why is None and not self.parts:
            short = ""                      # the role itself is its name
        chip = CHIPS.get(kind, {}).get(value)
        if chip:
            kw.setdefault("part", "generic/%s/0402/%s" % (kind, chip))
        proto = PartProto(
            name=short, rule=rule,
            value=value, kind=kind, prefix=prefix,
            refdes=self.names.get(name), generated=why is not None,
            derived=why or "", **kw)
        for number, function, end in pins:
            role, volts = "passive", {}
            if end is GND:
                role = "ground"
                proto.ground_pins.append(number)
            elif isinstance(end, Rail):
                role, volts = "power_out", {"prov_v": end.volts}
                proto.rail_pins.append((number, end.volts, end.name))
            elif isinstance(end, float):
                role, volts = "power_in", {"req_v": end}
                proto.power_pins.append((number, end))
            elif end is not None:
                role = "signal"
                self.wires.setdefault(end, []).append((i, number))
            if kind in ("resistor", "capacitor", "led", "tvs_diode") and not load:
                role, volts = "passive", {}
            proto.terminals.append(term(number, role, function, **volts))
        self.parts.append(proto)

    def res(self, name, value, a, b, why, **kw):
        self.part(name, value, "resistor", "R",
                  [("1", "", a), ("2", "", b)], why, **kw)

    def cap(self, name, value, a, why, b=GND, **kw):
        self.part(name, value, "capacitor", "C",
                  [("1", "", a), ("2", "", b)], why, **kw)

    def pad(self, name, end, why=None, footprint="rp2040_lib/testpoint_pad"):
        self.part(name, "TestPoint_pad", "test_point", "TP",
                  [("1", "", end)], why, footprint=footprint)

    def _port(self, side, key, units):
        iface = key.split("#")[0]
        out = []
        for unit in units:
            out.append({sig: self.wires[wire][0]
                        for sig, wire in unit.items()})
            for i, number in out[-1].values():
                for t in self.parts[i].terminals:
                    if t["name"] == number:
                        t["iface"], t["iface_member"] = iface, side
        self.ports[side][key] = out

    def need(self, key, *units):
        """Wires that serve a demand; each unit is {signal: wire name}."""
        self._port("require", key, units)

    def give(self, key, *units):
        self._port("provide", key, units)

    def done(self):
        return Realization(
            parts=self.parts,
            edges=[(w, n) for w, n in self.wires.items() if len(n) > 1],
            demand_ports=self.ports["require"],
            provide_ports=self.ports["provide"])


