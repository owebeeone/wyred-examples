"""The ESP32-S3 core: a WROOM-1 module, which holds its own flash and crystal.

NOT CHECKED AGAINST A DATASHEET. The pin table is KiCad 10's symbol
RF_Module:ESP32-S3-WROOM-1. The parts around the module and the notes about
special pins are common practice written from memory.
"""

from wyred import Module, demand, pool, provide, use
from wyred.parts import register_builder
from easyduino_corpus.kit import GND, Kit, by_label

_PIN_NAMES = (
    "GND 3V3 EN IO4 IO5 IO6 IO7 IO15 IO16 IO17 IO18 IO8 USB_D- USB_D+ IO3 "
    "IO46 IO9 IO10 IO11 IO12 IO13 IO14 IO21 IO47 IO48 IO45 IO0 IO35 IO36 IO37 "
    "IO38 IO39 IO40 IO41 IO42 RXD0 TXD0 IO2 IO1 GND GND").split()
_PINS = [(str(n), name) for n, name in enumerate(_PIN_NAMES, 1)]

# The order is the only way to steer the pin chooser. IO45, IO46 and IO3 are
# read at start-up, and IO35..IO37 are taken on modules with 8-line RAM, so
# they sit in the middle, where the chooser reaches the bare header pins.
_GPIO = ["IO%d" % n for n in (
    6, 7, 15, 16, 17, 18, 8, 9, 10, 11, 12, 13, 14, 21, 47, 48,
    35, 36, 37, 45, 46, 38, 39, 40, 41, 42, 3)]
_ADC = ["IO1", "IO2", "IO4", "IO5"]


class Esp32S3Module(Module):
    kind = "esp32_s3_wroom_1"
    pwr = demand("power", volts=3.3)
    usb = provide("usb")
    reset = provide("reset_n")
    boot = provide("boot_n")
    debug = provide("debug")
    gpios = pool("gpio", units=len(_GPIO))
    adcs = pool("adc", units=len(_ADC), ports=("io:bidir",))


def _esp32s3(role, pools):
    v33 = by_label(role)["pwr"]["volts"]
    number = {name: n for n, name in _PINS}
    k = Kit(role)
    k.part("module", "ESP32-S3-WROOM-1", "mcu", "U",
           [(n, name, {"GND": GND, "3V3": v33}.get(name, name))
            for n, name in _PINS],
           pool_units={"gpio": [{"io": number[g]} for g in _GPIO],
                       "adc": [{"io": number[a]} for a in _ADC]})
    for t in k.parts[0].terminals:
        for iface in ("gpio", "adc"):
            if {"io": t["name"]} in k.parts[0].pool_units[iface]:
                t["iface"], t["iface_member"] = iface, "provide"
    k.cap("c_bulk", "22uF", v33, "module supply (common practice)")
    k.cap("c_fast", "100nF", v33, "module supply (common practice)")
    k.res("r_en", "10k", v33, "EN", "EN pull-up (common practice)")
    k.cap("c_en", "1uF", "EN", "EN start-up delay (common practice)")
    k.res("r_boot", "10k", v33, "IO0", "IO0 pull-up (common practice)")
    k.give("usb", {"dp": "USB_D+", "dm": "USB_D-"})
    k.give("reset_n", {"line": "EN"})
    k.give("boot_n", {"line": "IO0"})
    # a serial port, not a debugger: the module debugs over its USB pins
    k.give("debug", {"d0": "TXD0", "d1": "RXD0"})
    return k.done()


class Esp32S3Core(Module):
    kind = "esp32_s3_core"
    module = use(Esp32S3Module)


register_builder("esp32_s3_wroom_1", _esp32s3)
