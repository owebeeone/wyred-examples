"""The committed NEGATIVE probe intent (WyredPlanSpice step 2.3) — the
lobotomy-proof physics defect.

Byte-for-byte the same power tree as ``spice_power_tree`` EXCEPT the 3.3 V
regulator is a ``SpiceLdoBadDivider``: its inline subckt model carries a WRONG
feedback divider (built for 4.0 V, not the declared 3.3 V). The L2 still
declares the +3V3 net at 3.3 V and the load still draws at 3.3 V, so nothing
structural changes — but ngspice computes the +3V3 node at ~4.0 V, off-rail.

The op-oracle MUST fire ``SPICE_RAIL_OFF`` for +3V3, and it MUST be that run's
ONLY rail finding (+5V and VIN stay on-rail). ``run_spice_probe.py`` asserts
exactly this every run ngspice runs; if the defect stops being caught, the
probe — and the gate — go red. This is the counter-probe-battery discipline
(every probe fires every run) extended into physics-adjacent territory.
"""

from wyred import Module, ground, rail, use
from spice_probe.spicelib_tree import (SpiceLdo, SpiceLdoBadDivider, SpiceLoad,
                                       SpiceSupply)


class SpicePowerTreeBad(Module, intent="spice_power_tree_bad"):
    expected_l1 = ()

    vin = rail("VIN", 12.0)
    v5 = rail("+5V", 5.0)
    v33 = rail("+3V3", 3.3)
    gnd = ground("GND")

    src = use(SpiceSupply, volts=12.0, rail_name="VIN")
    reg5 = use(SpiceLdo, vin_volts=12.0, vout_volts=5.0, rail_name="+5V")
    # THE DEFECT: the 3.3 V regulator's model divider is wrong (built for 4.0 V).
    reg33 = use(SpiceLdoBadDivider, vin_volts=12.0, vout_volts=3.3,
                rail_name="+3V3")
    load_a = use(SpiceLoad, volts=5.0)
    load_b = use(SpiceLoad, volts=3.3)
