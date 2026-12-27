"""The ESP32-C5 core: an ESP32-C5-WROOM-1 module with PSRAM (datasheet v1.3)."""

from wyred import Module, demand, pool, provide, use
from easyduino_corpus.lib_esp32 import esp32_module

# In the order in which a board's demands receive them.
GPIO = ("IO0", "IO24", "IO23")
ADC = ("IO1", "IO6")
STARTUP = ("IO7", "IO26", "IO25", "IO27")                   # section 4, table 4-1

esp32_module(
    "esp32_c5_wroom_1", "components/espressif/esp/esp32-c5-wroom-1-n8r8",
    "espressif/esp32-c5-wroom-1-n8r8", "ESP32-C5-WROOM-1", usb=("IO13", "IO14"), boot="IO28",
    gpio=GPIO, adc=ADC, startup=STARTUP, status="IO10",
    jtag=("IO2", "IO3", "IO4", "IO5"), loop=("IO8", "IO9"))      # section 3.2, table 3-1


class Esp32C5Module(Module):
    kind = "esp32_c5_wroom_1"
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


class Esp32C5Core(Module):
    kind = "esp32_c5_core"
    module = use(Esp32C5Module)
