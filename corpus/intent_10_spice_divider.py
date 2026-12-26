"""Corpus #10 — a SPICE-modelled resistive divider (WyredPlanSpice step 1.3 /
WyredSpiceContract §10): the program's ONE sanctioned golden-census change.

A fully-modelled V source + resistive divider + load. Every component carries a
spice model — the source an explicit ``spice_model`` V primitive (§1), the three
resistors via the §2 kind->letter auto-map (kind ``resistor`` -> ``R``, value
canonicalized) — so the intent emits its ``.cir`` + ``.cir.json`` UNCONDITIONALLY
with an empty ``not_simulated`` confession.

This intent lives in the MAIN corpus (not a unit fixture) on purpose: the 1.3
structural oracle's negative battery joins the lobotomy verdict, which FAILS the
run when a probe never finds an applicable artifact. Applicability conditioned on
corpus content is exactly the hole the verdict exists to close, so the one
spice-modelled artifact the ``XCIR_*`` probes fire against must be a permanent
census member, byte-frozen alongside the other goldens once it lands.

Topology (three nets over four modelled parts):

    VIN --[R_top 10k]-- VOUT --[R_bot 10k]-- GND        (the divider)
     |                    |
    V1(12V)          [R_load 100k]-- GND                 (the load)
     |
    GND

VIN is the declared 12 V rail the source provides and the divider taps; VOUT is
the internal divider node (a realization edge, so it is a pure function of the
declared topology); GND is ground -> deck node ``0``.
"""

from wyred import Module, demand, ground, late, param, provide, rail, use
from wyred.parts import PartProto, Realization, register_builder, term


def _build_div_source(role, pools):
    """A modelled DC source driving the divider's input rail: an explicit
    ``spice_model`` V primitive (§1) so the deck carries a ``V`` card."""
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


def _build_divider(role, pools):
    """The resistive divider + load as one multi-part realization: R_top taps
    the input rail (``power_in`` -> lands on VIN), R_bot and R_load return to
    ground, and a realization edge wires the shared tap node VOUT. Every part
    is kind ``resistor`` -> the §2 auto-map renders each as an ``R`` card with
    its canonicalized value; nothing is authored per-part in the deck."""
    dem = next(d for d in role.get("demands", []) if d["iface"] == "power")
    v = float(dem["volts"])
    r_top = PartProto(
        name="top",
        value="10k", kind="resistor", prefix="R",
        terminals=[term("A", "power_in", req_v=v), term("B", "passive")],
        power_pins=[("A", v)])                                      # 0: VIN->VOUT
    r_bot = PartProto(
        name="low",
        value="10k", kind="resistor", prefix="R",
        terminals=[term("A", "passive"), term("B", "ground")],
        ground_pins=["B"])                                         # 1: VOUT->GND
    r_load = PartProto(
        name="load",
        value="100k", kind="resistor", prefix="R",
        terminals=[term("A", "passive"), term("B", "ground")],
        ground_pins=["B"])                                         # 2: VOUT->GND
    return Realization(
        parts=[r_top, r_bot, r_load],
        edges=[("VOUT", [(0, "B"), (1, "A"), (2, "A")])])


register_builder("div_source", _build_div_source)
register_builder("spice_divider", _build_divider)


class DivSource(Module):
    """A modelled DC source (spice_model V primitive) providing the input rail."""

    kind = "div_source"
    volts = param(12.0)
    rail_name = param("VIN")
    out = provide("power", volts=late("volts"), rail=late("rail_name"))


class SpiceDivider(Module):
    """The resistive divider + load (three auto-mapped R cards, internal tap)."""

    kind = "spice_divider"
    volts = param(12.0)
    pwr = demand("power", volts=late("volts"))


class SpiceDividerIntent(Module, intent="intent_10_spice_divider"):
    expected_l1 = ()

    vin = rail("VIN", 12.0)
    gnd = ground("GND")

    src = use(DivSource, volts=12.0, rail_name="VIN")
    div = use(SpiceDivider, volts=12.0)
