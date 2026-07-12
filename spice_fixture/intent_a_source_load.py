"""SPICE fixture A — a fully-modelled source + resistive load.

Every component carries a spice model: the source via an explicit ``spice_model``
V primitive (§1), the resistor via the §2 kind->letter auto-map with a
canonicalizable value. So the intent emits its ``.cir`` UNCONDITIONALLY, with an
empty ``not_simulated`` confession.
"""
from wyred import Module, ground, rail, use
from spice_fixture.spicelib import SpiceResistor, SpiceSource


class SpiceSourceLoad(Module, intent="spice_fix_source_load"):
    expected_l1 = ()

    vin = rail("VIN", 12.0)
    gnd = ground("GND")

    src = use(SpiceSource, volts=12.0, rail_name="VIN")
    load = use(SpiceResistor, volts=12.0)
