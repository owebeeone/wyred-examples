"""The Easyduino board, and its RP2040 version.

``Easyduino`` is the whole board except the processor. It never names a chip
or a chip's pin: it asks for USB, reset, boot, debug, 26 general pins and 4
analogue ones. A subclass adds the core.
"""

from wyred import (Module, Refinement, demand, expect_current, expect_rail,
                   ground, lock_group, param, pin, rail, use)
from easyduino_corpus.lib_board import (
    BootButton, DebugHeader, DiodeFeed, Led, PinHeader, PowerLed, Regulator33,
    ResetButton, SupplySense, SupplyTaps, UsbCPort)
from easyduino_corpus.lib_rp2040 import Rp2040Core


class LeftHeader(PinHeader):
    positions = param(20)
    part = param("Conn_01x20")
    io = demand("gpio", qty=16, pins=(1, 2, 4, 5, 6, 7, 9, 10, 11, 12,
                                      14, 15, 16, 17, 19, 20))


class RightHeader(PinHeader):
    positions = param(20)
    part = param("Conn_01x20")
    vbus = demand("power", volts=5.0, pins=(1,))
    vsys = demand("power", volts=4.7, pins=(2,))
    v33 = demand("power", volts=3.3, pins=(4, 5, 6))
    io = demand("gpio", qty=7, pins=(20, 19, 17, 16, 15, 14, 12))
    analog = demand("adc", qty=4, pins=(11, 10, 9, 7))


class Easyduino(Module):
    vbus = rail("VBUS", 5.0)
    vsys = rail("VSYS", 4.7)
    v33 = rail("+3V3", 3.3)
    gnd = ground("GND")

    usb = use(UsbCPort)
    feed = use(DiodeFeed)
    reg = use(Regulator33)
    usb_sense = use(SupplySense)
    power_led = use(PowerLed)
    led_a = use(Led)
    led_b = use(Led)
    boot_button = use(BootButton)
    reset_button = use(ResetButton)
    left = use(LeftHeader)
    right = use(RightHeader)
    debug_pins = use(DebugHeader)
    debug_cable = use(DebugHeader, part="Conn_01x03_MountingPin",
                      mount=("MP",))
    taps = use(SupplyTaps)

    pins = lock_group("firmware-facing",
                      covers=("pool_allocation", "pin_map"),
                      owner="fw-team", sync_point="firmware-freeze")
    plugs = lock_group("external-interface", covers=("connector_pinout",),
                       owner="hw-team", sync_point="spin-release")

    logic_supply = expect_rail("+3V3", tol_pct=5)
    supply_current = expect_current("+3V3", max_ma=200.0, state="active")


class EasyduinoRp2040(Easyduino, intent="easyduino_rp2040"):
    core = use(Rp2040Core)


class EasyduinoRp2040RevA(Refinement, of="easyduino_rp2040",
                          emits="easyduino_rp2040_reva"):
    """The real board's pin choices. In this pool, unit n is GPIOn. The
    headers take the rest in order, which is what the real board does. Both
    lock groups fire here, because this is the board that was made."""

    ops = (pin("led_b.drive", unit=23), pin("usb_sense.tap", unit=24),
           pin("led_a.drive", unit=25))
    freeze = ("external-interface", "firmware-facing")
