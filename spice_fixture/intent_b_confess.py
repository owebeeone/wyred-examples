"""SPICE fixture B — a partially-modelled netlist that REQUESTS emission.

The same modelled source + resistor as fixture A, plus one deliberately
UNMODELLED part (kind ``asic``: not tabled, no ``spice_model``). The intent sets
``emit_spice = True`` (§6), so it emits a ``.cir`` whose confession names EVERY
unmodelled refdes — confession over a silently thinner deck (§0/§5).
"""
from wyred import Module, ground, rail, use
from spice_fixture.spicelib import SpiceBlackbox, SpiceResistor, SpiceSource


class SpiceConfess(Module, intent="spice_fix_confess"):
    expected_l1 = ()
    emit_spice = True

    vin = rail("VIN", 12.0)
    gnd = ground("GND")

    src = use(SpiceSource, volts=12.0, rail_name="VIN")
    load = use(SpiceResistor, volts=12.0)
    bb = use(SpiceBlackbox, volts=12.0)
