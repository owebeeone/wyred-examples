"""Corpus #5b — ambiguity across NON-equivalent alternatives must ESCALATE.

The peripheral's uart demand is satisfiable by the MCU's hardware-UART pool
AND by a bit-banged GPIO role — two provider classes no pool declares
equivalent, and no policy/default chooses. Ladder rung 4: the ENGINE
generates the escalation with its UNSAT-core-style explanation (which
candidates conflict, what minimal relaxation resolves it) and allocates
NOTHING for that demand. Expected verdict: clean codes + an explained
escalation present.
"""

from wyred import Module, ground, provide, rail, use
from corpus.lib_parts import Supply, UartMcu, UartPeripheral


class BitBangUart(Module):
    """A software-serial provider: same family ("uart_bitbang" provides
    "uart"), but NOT declared equivalent to the hardware pool."""

    kind = "gpio_bitbang"
    txrx = provide("uart_bitbang")


class NonEquivalentChoice(Module, intent="intent_05b_nonequivalent"):
    expected_l1 = ()
    expect_escalation = True

    v33 = rail("+3V3", 3.3)
    gnd = ground("GND")

    supply = use(Supply)
    mcu = use(UartMcu)                   # pool mcu.uarts (hardware)
    bitbang = use(BitBangUart)           # non-equivalent alternative
    periph = use(UartPeripheral)
