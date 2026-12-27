"""The ESP32-S31 core: an ESP32-S31-WROOM-1 module (datasheet v0.5, PRELIMINARY).

Espressif may still change this module. Compare the pins again before a board is ordered.
Left out on purpose: IO36 sets the memory's voltage at start-up and is already pulled up
inside the module, and the 20 pads underneath carry 18 more pins and the fast USB port.
"""

from wyred import Module, demand, pool, provide, use
from easyduino_corpus.lib_esp32 import esp32_module

# In the order in which a board's demands receive them.
GPIO = tuple("IO%d" % n for n in (2, 3, 4, 5, 0, 1, 20, 21, 22, 23, 24, 25, 40, 39, 38))
ADC = tuple("IO%d" % n for n in (47, 46, 45, 44, 43, 42))
STARTUP = ("IO60", "IO37")                                  # section 4, table 4-1

esp32_module(
    "esp32_s31_wroom_1", "components/espressif/esp/esp32-s31-wroom-1-n16r8v",
    "espressif/esp32-s31-wroom-1-n16r8v", "ESP32-S31-WROOM-1", usb=("IO33", "IO34"),
    boot="IO61", gpio=GPIO, adc=ADC, startup=STARTUP, status="IO35",
    jtag=("IO57", "IO56", "IO55", "IO54"), loop=("IO6", "IO7"))  # section 3.2, table 3-1


class Esp32S31Module(Module):
    kind = "esp32_s31_wroom_1"
    pwr = demand("power", volts=3.3)
    usb = provide("usb")
    reset = provide("reset_n")
    boot = provide("boot_n")
    debug = provide("debug")
    status = provide("status_io")
    tms = provide("jtag_tms")
    tdi = provide("jtag_tdi")
    tck = provide("jtag_tck")
    tdo = provide("jtag_tdo")
    loop_a = provide("loop_a")
    loop_b = provide("loop_b")
    gpios = pool("gpio", units=len(GPIO))
    adcs = pool("adc", units=len(ADC), ports=("io:bidir",))
    startup = pool("startup_pin", units=len(STARTUP), ports=("io:bidir",))


class Esp32S31Core(Module):
    kind = "esp32_s31_core"
    module = use(Esp32S31Module)
