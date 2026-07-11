"""Corpus #4 — an MCU demanding an OscillatorSource.

The crystal role provides "oscillator" and DECLARES its load-cap companions
(the demand-driven generation hook, law 7): the layer-1 doc carries them; the
M2 binding expands them. Expected verdict: clean.
"""

from wyred import Module, demand, ground, rail, use
from corpus.lib_parts import Crystal, Mcu, Supply


class ClockedMcu(Mcu):
    """An MCU flavor that needs an external oscillator source."""

    osc = demand("oscillator")


class McuWithClock(Module, intent="intent_04_oscillator"):
    expected_l1 = ()

    v33 = rail("+3V3", 3.3)
    gnd = ground("GND")

    supply = use(Supply)
    mcu = use(ClockedMcu)
    xtal = use(Crystal)
