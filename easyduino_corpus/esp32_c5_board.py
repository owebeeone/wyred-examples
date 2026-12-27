"""A small USB board for an Espressif radio module, and its ESP32-C5 version.

``RadioBoard`` is the whole board except the module and the headers, which follow the
module's pins. The C5's headers are in the order of Espressif's ESP32-C5-DevKitC-1, so an
accessory made for that board fits this one.
"""

from wyred import Module, demand, expect_current, expect_rail, ground, param, rail, use
from easyduino_corpus.lib_board import (
    BootButton, Buck33, DiodeFeed, GuardedUsbCPort, JigPads, ModuleHeader, PowerLed, ResetButton,
    StatusLed)
from easyduino_corpus.lib_esp32c5 import Esp32C5Core


class RadioBoard(Module):
    vbus = rail("VBUS", 5.0)
    vsys = rail("VSYS", 4.7)
    v33 = rail("+3V3", 3.3)
    gnd = ground("GND")

    usb = use(GuardedUsbCPort)
    feed = use(DiodeFeed)
    reg = use(Buck33)
    power_led = use(PowerLed)
    status_led = use(StatusLed)
    boot_button = use(BootButton)
    reset_button = use(ResetButton)
    jig = use(JigPads)

    logic_supply = expect_rail("+3V3", tol_pct=5)
    supply_current = expect_current("+3V3", max_ma=600.0, state="active")


class C5Left(ModuleHeader):
    """J1 of the DevKitC-1."""
    idle = param((16,))
    v33 = demand("power", volts=3.3, pins=(1,))
    vsys = demand("power", volts=4.7, pins=(14,))
    reset = demand("reset_n", pins=(2,))
    startup = demand("startup_pin", qty=3, pins=(8, 12, 13))
    tms = demand("jtag_tms", pins=(3,))
    tdi = demand("jtag_tdi", pins=(4,))
    io = demand("gpio", pins=(5,))
    loop_a = demand("loop_a", pins=(9,))
    loop_b = demand("loop_b", pins=(10,))
    analog = demand("adc", qty=2, pins=(6, 7))
    status = demand("status_io", pins=(11,))


class C5Right(ModuleHeader):
    """J3 of the DevKitC-1. Its USB lines, positions 13 and 14, are left out here: a wire
    on them would disturb the USB socket."""
    idle = param((6, 10, 13, 14, 16))
    debug = demand("debug", pins=(2, 3))
    io = demand("gpio", qty=2, pins=(4, 5))
    startup = demand("startup_pin", qty=1, pins=(7,))
    tck = demand("jtag_tck", pins=(8,))
    tdo = demand("jtag_tdo", pins=(9,))
    boot = demand("boot_n", pins=(11,))


class Esp32C5Board(RadioBoard, intent="esp32_c5_board"):
    core = use(Esp32C5Core)
    left = use(C5Left)
    right = use(C5Right)
