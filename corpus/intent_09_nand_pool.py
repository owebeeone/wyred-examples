"""Corpus #9 — the pure pool test: NAND demands against a quad-NAND pool.

Three NAND units are demanded across the design (one qty=2 demand plus one
qty=1 demand — demands stay symbolic, "a nand", never "gate S2") against a
declared pool of 4 interchangeable gates. The allocation is a legal
bijection (units 0-2), and the SPARE gate remains a visible symbolic
resource: unit 3 appears in the document's ``attrs.pool_spares`` as free
capacity, and the pool's declared ``spare_handling`` policy ("tie_inputs")
tells the M2 elaborator how to terminate it — never silently dropped.
Expected verdict: clean, with a visible spare.

(Gen4 §3 sketches this intent as "four NAND demands / pool of 4"; that
leaves no spare to keep visible, so this corpus authorizes 3 demands — the
spare-stays-visible property is the one the intent exists to probe.)
"""

from wyred import Module, demand, ground, late, param, pool, rail, use
from corpus.lib_parts import Supply


class GluePair(Module):
    """Glue logic needing two NAND units (one symbolic demand, qty 2)."""

    kind = "glue_logic"
    nands = demand("nand", qty=2)


class GlueSingle(Module):
    """Glue logic needing one NAND unit."""

    kind = "glue_logic"
    nand = demand("nand")


class QuadNand(Module):
    """A quad-NAND part role: a pool of 4 declared-equivalent gates with the
    canonical (a:in, b:in, y:out) unit port signature, plus its own supply
    demand and decoupling companion."""

    kind = "logic"
    supply_volts = param(3.3)
    pwr = demand("power", volts=late("supply_volts"),
                 companions=("decoupling_cap",))
    nands = pool("nand", units=4, spare_handling="tie_inputs")


class NandFabric(Module, intent="intent_09_nand_pool"):
    expected_l1 = ()

    v33 = rail("+3V3", 3.3)
    gnd = ground("GND")

    supply = use(Supply)
    quad = use(QuadNand)
    glue_a = use(GluePair)
    glue_b = use(GlueSingle)
