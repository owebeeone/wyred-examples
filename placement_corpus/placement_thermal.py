"""thermal() probe — a role that needs a minimum connected copper area.

v0 measures filled-zone area on the net of the role's power pads, on those
pads' layers only (semantics section 3). At layer 1 the assertion is just the
role + the required copper_mm2; the copper accounting is checker-side.
Expected layer-1 verdict: clean.
"""

from wyred import Module, thermal, use
from placement_corpus.parts import PowerRegulator


class RegulatorThermal(Module, intent="placement_thermal"):
    expected_l1 = ()

    reg = use(PowerRegulator)

    reg_copper = thermal("reg", copper_mm2=150.0)
