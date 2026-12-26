"""The RP2040 core: chip, flash, crystal, 1.1 V supply and decoupling.

What every core offers to a board: "usb", "reset_n", "boot_n", "debug", a pool
of "gpio" and a pool of "adc" pins; what it asks for is one 3.3 V supply.

Pins come from the wyred-parts database, which read them from the Easyduino
schematic. Values come from that schematic and its readme.md, which quotes the
RP2040 datasheet by page; the datasheet itself was not available here.
"""

from wyred import Module, demand, late, param, pool, provide, rail, use
from wyred.parts import register_builder
from easyduino_corpus.kit import GND, Kit, Rail, by_label, db_pins


class PrivateRail(Module):
    """A supply that belongs to one block. It lives in a scope of its own: a
    rail on the core itself would hide the core's pins from the board."""

    kind = "private_rail"
    rail_name = param("+1V1")
    volts = param(1.1)
    here = rail(late("rail_name"), late("volts"))


class Rp2040Chip(Module):
    kind = "rp2040"
    pwr = demand("power", volts=3.3)
    core_pwr = demand("power", volts=1.1, default="+1V1")
    core_out = provide("power", volts=1.1, rail="+1V1")
    clock = demand("osc")
    qspi = provide("qspi")
    usb = provide("usb")
    reset = provide("reset_n")
    boot = provide("boot_n")
    debug = provide("debug")
    gpios = pool("gpio", units=26)                       # GPIO0..GPIO25
    adcs = pool("adc", units=4, ports=("io:bidir",))     # GPIO26..GPIO29


# supply pin -> its capacitor (readme.md, "References / RP2040")
_DECOUPLING = {"IOVDD": "100nF", "USB_VDD": "100nF", "ADC_AVDD": "100nF",
               "DVDD": "100nF", "VREG_IN": "1uF", "VREG_VOUT": "1uF"}


def _rp2040(role, pools):
    v33 = by_label(role)["pwr"]["volts"]
    v11 = by_label(role)["core_pwr"]["volts"]
    out = next(c for c in role["capabilities"] if c["iface"] == "power")
    supply = {"IOVDD": v33, "USB_VDD": v33, "ADC_AVDD": v33, "VREG_IN": v33,
              "DVDD": v11, "VREG_VOUT": Rail(out["volts"], out["rail"])}
    pins = db_pins("components/raspberry-pi/rp/rp2040")
    k = Kit(role)
    k.part("chip", "RP2040", "mcu", "U", part="raspberry-pi/rp2040", pins=
           [(n, name, supply.get(
               name, GND if name in ("GND", "TESTEN") else name))
            for name, nums in pins.items() for n in nums],
           pool_units={
               "gpio": [{"io": pins["GPIO%d" % g][0]} for g in range(26)],
               "adc": [{"io": pins["GPIO%d_ADC%d" % (26 + a, a)][0]}
                       for a in range(4)]})
    for name, value in _DECOUPLING.items():
        for n in pins[name]:
            k.cap("decouple/%s_%s" % (name, n), value, supply[name],
                  "RP2040: %s at each %s pin (readme)" % (value, name))
    for sig, name in (("dp", "USB_DP"), ("dm", "USB_DM")):
        k.res("r_" + sig, "27R", "%s_OUT" % name, name,
              "RP2040: 27 ohm in each USB data line (readme)")
    k.res("r_run", "1k", v33, "RUN", "RUN pull-up, not fitted on this board",
          fitted=False)
    k.res("r_boot", "1k", "QSPI_SS", "BOOT",
          "RP2040 boots over USB when flash select is held low; the resistor "
          "keeps the button from shorting the select output")
    k.pad("tp_d0", "SWCLK", "test pad on the debug clock")
    k.pad("tp_d1", "SWD", "test pad on the debug data")

    for t in k.parts[0].terminals:
        for iface in ("gpio", "adc"):
            if {"io": t["name"]} in k.parts[0].pool_units[iface]:
                t["iface"], t["iface_member"] = iface, "provide"
    k.need("osc", {"xin": "XIN", "xout": "XOUT"})
    k.give("qspi", {"cs": "QSPI_SS", "clk": "QSPI_SCLK", "io0": "QSPI_SD0",
                    "io1": "QSPI_SD1", "io2": "QSPI_SD2", "io3": "QSPI_SD3"})
    k.give("usb", {"dp": "USB_DP_OUT", "dm": "USB_DM_OUT"})
    k.give("reset_n", {"line": "RUN"})
    k.give("boot_n", {"line": "BOOT"})
    k.give("debug", {"d0": "SWCLK", "d1": "SWD"})
    return k.done()


class QspiFlash(Module):
    kind = "qspi_flash"
    pwr = demand("power", volts=3.3)
    qspi = demand("qspi")


def _qspi_flash(role, pools):
    v33 = by_label(role)["pwr"]["volts"]
    ends = {"VCC": v33, "GND": GND, "~{CS}": "cs", "CLK": "clk",
            "DI(IO0)": "io0", "DO(IO1)": "io1", "IO2": "io2", "IO3": "io3"}
    k = Kit(role)
    k.part("flash", "W25Q16JVUXIQ", "flash", "U",
           part="winbond/w25q16jvuxiq", pins=
           [(nums[0], name, ends.get(name)) for name, nums in db_pins(
               "components/winbond/w/w25q16jvuxiq").items()])
    k.cap("c", "100nF", v33, "flash decoupling (readme)")
    k.res("r_cs", "1k", v33, "cs", "select pull-up, not fitted on this board",
          fitted=False)
    for sig in ("cs", "clk", "io0", "io1", "io2", "io3"):
        k.pad("tp_" + sig, sig, "test pad on each flash line")
    k.need("qspi", {s: s for s in ("cs", "clk", "io0", "io1", "io2", "io3")})
    return k.done()


class Crystal12M(Module):
    kind = "crystal_12m"
    osc = provide("osc")


def _crystal(role, pools):
    k = Kit(role)
    k.part("xtal", "12MHz", "crystal", "Y",
           part="generic/crystal/3225-4/12mhz", pins=
           [("1", "1", "XIN"), ("2", "G", GND),
            ("3", "3", "XTAL_OUT"), ("4", "G", GND)])
    for name, wire in (("c_in", "XIN"), ("c_out", "XTAL_OUT")):
        k.cap(name, "27p", wire, "crystal load capacitor (board value; the "
              "crystal's own load figure is not known here)")
    k.res("r_feedback", "1k", "XIN", "XTAL_OUT",
          "across the crystal, not fitted on this board",
          fitted=False)
    k.res("r_series", "1k", "XTAL_OUT", "XOUT",
          "limits the crystal drive (board value)")
    k.pad("tp_in", "XIN", "test pad on the clock")
    k.pad("tp_out", "XTAL_OUT", "test pad on the clock")
    k.give("osc", {"xin": "XIN", "xout": "XOUT"})
    return k.done()


class Rp2040Core(Module):
    """Everything an RP2040 needs. Only the chip talks to the board."""

    kind = "rp2040_core"
    v11 = use(PrivateRail)
    chip = use(Rp2040Chip)
    flash = use(QspiFlash)
    crystal = use(Crystal12M)


register_builder("rp2040", _rp2040)
register_builder("qspi_flash", _qspi_flash)
register_builder("crystal_12m", _crystal)
