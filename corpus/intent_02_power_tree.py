"""Corpus #2 — a power tree as rails + loads.

VIN feeds two regulator roles driving +5V and +3V3; one load on each rail;
one ground. Rail-tree consistency (each capability drives its declared rail
at the rail's voltage) is intent-level static. Expected verdict: clean.
"""

from wyred import Module, ground, rail, use
from corpus.lib_parts import Ldo, Load, Supply


class PowerTree(Module, intent="intent_02_power_tree"):
    expected_l1 = ()

    vin = rail("VIN", 12.0)
    v5 = rail("+5V", 5.0)
    v33 = rail("+3V3", 3.3)
    gnd = ground("GND")

    src = use(Supply, volts=12.0, rail_name="VIN")
    reg5 = use(Ldo, vin_volts=12.0, vout_volts=5.0, rail_name="+5V")
    reg33 = use(Ldo, vin_volts=12.0)      # 3.3V on +3V3 by default
    load_a = use(Load, volts=5.0)
    load_b = use(Load)                    # 3.3V by default
