"""The POSITIVE probe intent (WyredPlanSpice step 2.3): a spice-modelled power
tree mirroring ``corpus/intent_02_power_tree.py``.

VIN (12 V) feeds two regulators driving +5V and +3V3; one load on each rail;
one ground; the generated input/output decoupling caps ride each regulator.
Every part is spice-modelled (V primitive / subckt LDO / auto-mapped R and C),
so the intent emits its ``.cir`` + ``.cir.json`` UNCONDITIONALLY with an empty
``not_simulated`` confession, and ngspice's DC operating point puts every
declared rail on its declared voltage:

    +3V3 = 3.3 V   +5V = 5.0 V   VIN = 12.0 V     (within the ±2 % sim tol)
"""

from wyred import Module, ground, rail, use
from spice_probe.spicelib_tree import SpiceLdo, SpiceLoad, SpiceSupply


class SpicePowerTree(Module, intent="spice_power_tree"):
    expected_l1 = ()

    vin = rail("VIN", 12.0)
    v5 = rail("+5V", 5.0)
    v33 = rail("+3V3", 3.3)
    gnd = ground("GND")

    src = use(SpiceSupply, volts=12.0, rail_name="VIN")
    reg5 = use(SpiceLdo, vin_volts=12.0, vout_volts=5.0, rail_name="+5V")
    reg33 = use(SpiceLdo, vin_volts=12.0, vout_volts=3.3, rail_name="+3V3")
    load_a = use(SpiceLoad, volts=5.0)
    load_b = use(SpiceLoad, volts=3.3)
