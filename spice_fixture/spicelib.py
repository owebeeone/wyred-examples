"""Unit-scope vocabulary for the SPICE .cir emitter fixture (WyredPlanSpice
step 1.2). NOT part of the ga019 corpus — imported only by
``wyred.emit --corpus-dir spice_fixture``.

Registers three part builders that exercise the ratified model semantics:

* a MODELLED source — an explicit ``spice_model`` V primitive (§1);
* a MODELLED resistor — kind ``resistor`` auto-maps to an ``R`` card with a
  canonicalizable value, no per-part authoring (§2);
* a deliberately UNMODELLED blackbox — kind ``asic`` is not in the auto-map
  table and carries no ``spice_model``, so it lands in the confession (§5).

Values are hardcoded like the library's own companion value policy — a fixture
states its facts once. Registering a builder is declaration-as-registration
(law 1); each ``wyred.emit`` run imports this module in a fresh process, so the
builders register exactly once.
"""
from wyred import Module, demand, late, param, provide
from wyred.parts import PartProto, register_builder, term


def _build_spice_source(role, pools):
    cap = next(c for c in role.get("capabilities", []) if c["iface"] == "power")
    v = float(cap["volts"])
    return [PartProto(
        value="VSRC-%gV" % v, kind="source", prefix="V",
        terminals=[term("P", "power_out", prov_v=v), term("N", "ground")],
        attrs={"voltage": v,
               "spice_model": {"model": "primitive", "letter": "V",
                               "value": "%g" % v, "params": {}}},
        rail_pins=[("P", v, cap["rail"])],
        ground_pins=["N"])]


def _build_spice_resistor(role, pools):
    dem = next(d for d in role.get("demands", []) if d["iface"] == "power")
    v = float(dem["volts"])
    return [PartProto(
        value="1k", kind="resistor", prefix="R",
        terminals=[term("A", "power_in", req_v=v), term("B", "ground")],
        power_pins=[("A", v)], ground_pins=["B"])]


def _build_spice_blackbox(role, pools):
    dem = next(d for d in role.get("demands", []) if d["iface"] == "power")
    v = float(dem["volts"])
    return [PartProto(
        value="ASIC-BB", kind="asic", prefix="U",
        terminals=[term("VDD", "power_in", req_v=v), term("GND", "ground")],
        power_pins=[("VDD", v)], ground_pins=["GND"])]


register_builder("spice_source", _build_spice_source)
register_builder("spice_resistor", _build_spice_resistor)
register_builder("spice_blackbox", _build_spice_blackbox)


class SpiceSource(Module):
    """A modelled DC source driving a design rail (spice_model V primitive)."""

    kind = "spice_source"
    volts = param(12.0)
    rail_name = param("VIN")
    out = provide("power", volts=late("volts"), rail=late("rail_name"))


class SpiceResistor(Module):
    """A modelled resistive load (kind resistor -> auto-mapped R card)."""

    kind = "spice_resistor"
    volts = param(12.0)
    pwr = demand("power", volts=late("volts"))


class SpiceBlackbox(Module):
    """An unmodelled load (kind asic -> confessed in not_simulated)."""

    kind = "spice_blackbox"
    volts = param(12.0)
    pwr = demand("power", volts=late("volts"))
