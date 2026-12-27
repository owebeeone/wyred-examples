"""The ESP32-S31 version of the radio board: the same ``RadioBoard``, with the S31's core and
headers of 20 pins that follow the module's own edges. No other board has this order."""

from wyred import demand, param, use
from easyduino_corpus.esp32_c5_board import RadioBoard
from easyduino_corpus.lib_board import ModuleHeader
from easyduino_corpus.lib_esp32s31 import Esp32S31Core


class S31Header(ModuleHeader):
    positions = param(20)
    part = param("Conn_01x20")


class S31Left(S31Header):
    v33 = demand("power", volts=3.3, pins=(1,))
    reset = demand("reset_n", pins=(2,))
    io = demand("gpio", qty=12, pins=(3, 4, 5, 6, 7, 8, 12, 13, 14, 15, 16, 17))
    loop_a = demand("loop_a", pins=(9,))
    loop_b = demand("loop_b", pins=(10,))
    status = demand("status_io", pins=(11,))
    vsys = demand("power", volts=4.7, pins=(18,))


class S31Right(S31Header):
    tms = demand("jtag_tms", pins=(2,))
    tdi = demand("jtag_tdi", pins=(3,))
    tck = demand("jtag_tck", pins=(6,))
    tdo = demand("jtag_tdo", pins=(7,))
    analog = demand("adc", qty=6, pins=(8, 9, 10, 11, 12, 13))
    debug = demand("debug", pins=(4, 5))
    boot = demand("boot_n", pins=(14,))
    startup = demand("startup_pin", qty=2, pins=(15, 19))
    io = demand("gpio", qty=3, pins=(16, 17, 18))


class Esp32S31Board(RadioBoard, intent="esp32_s31_board"):
    core = use(Esp32S31Core)
    left = use(S31Left)
    right = use(S31Right)
