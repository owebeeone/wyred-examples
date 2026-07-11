"""Corpus #5a — ambiguity among declared-equivalent pool units is an
ALLOCATION, not an escalation.

The MCU provides a pool of 3 equivalent UARTs; the peripheral demands "a
uart" — never "UART1". The solver assigns deterministically (canonically
first free unit), records provenance (chosen_by=solver, state=sticky), and
units 1-2 remain VISIBLE spare capacity. The firmware-facing lock group is
declared up front (version 0 — never locked). Expected verdict: clean.

``PinUart2`` below is the LAYER-2 refinement demo (two-layer authoring): the
author pins UART2 and binds parts, touching ZERO layer-1 lines — the runner
emits it as a second artifact whose roles/rails/pools are byte-identical to
this intent's; only the allocation record differs (unit 2, chosen_by=author,
state=pinned).
"""

from wyred import Module, Refinement, bind, ground, lock_group, pin, \
    rail, use
from corpus.lib_parts import Supply, UartMcu, UartPeripheral


class UartAllocation(Module, intent="intent_05a_uart_allocation"):
    expected_l1 = ()

    v33 = rail("+3V3", 3.3)
    gnd = ground("GND")

    supply = use(Supply)
    mcu = use(UartMcu)                   # pool mcu.uarts, 3 units
    periph = use(UartPeripheral)

    fw = lock_group("firmware-facing", covers=("pool_allocation", "pin_map"),
                    owner="fw-team", sync_point="firmware-freeze")


class PinUart2(Refinement, of="intent_05a_uart_allocation",
               emits="intent_05a_pinned"):
    """Author pins UART2 (pool unit 2); the solver must honor it. The bind
    ops feed the M2 resolver (author-provenanced part choices) and never
    appear at layer 1. ``freeze`` is the wyred-side sync-point API: this
    refinement's NETLIST EMIT is the firmware-freeze point, so the
    'firmware-facing' lock group fires there — every artifact of the emit
    carries the locked record and its (series, firmware-facing@1) stamp."""

    ops = (
        pin("periph.uart", unit=2),
        bind("mcu", part="MCU-3UART"),
        bind("periph", part="uart-peripheral"),
    )
    freeze = ("firmware-facing",)
