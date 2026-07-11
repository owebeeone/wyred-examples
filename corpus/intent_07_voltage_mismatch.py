"""Corpus #7 — a 5V-only device role placed in a 3.3V rail scope.

An intent-level CONCEPT error: the demand's power concept (5.0 V) rejects
every in-scope rail structurally at elaboration time — the engine records
the structured diagnostic, emits the document anyway (layer 1 is scoreable
standalone), and the oracle's verdict is VOLTAGE_MISMATCH. No silent
adapter, no silent default. Expected verdict: VOLTAGE_MISMATCH.
"""

from wyred import Module, demand, ground, rail, use
from corpus.lib_parts import Supply


class FiveVoltDevice(Module):
    kind = "actuator"
    pwr = demand("power", volts=5.0)


class VoltageMismatch(Module, intent="intent_07_voltage_mismatch"):
    expected_l1 = ("VOLTAGE_MISMATCH",)

    v33 = rail("+3V3", 3.3)
    gnd = ground("GND")

    supply = use(Supply)
    dev = use(FiveVoltDevice)
