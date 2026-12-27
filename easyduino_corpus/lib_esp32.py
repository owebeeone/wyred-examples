"""What a board needs around an Espressif radio module, whichever module it is.

A module's own file gives its pins, by the names in its datasheet; everything else here is
the same for each of them. The pins a program can use come in four kinds, so that a block
gets only what it asks for:

  "gpio"         ordinary pins
  "adc"          pins that can also measure a voltage
  "startup_pin"  read by the chip when it starts: nothing may pull on them then
  "status_io"    one ordinary pin that a light may share with a header

A light asks for "gpio" or "status_io", so it can never be put on a start-up pin.
The pins a factory jig needs are kept apart as well, each under its own name: "jtag_tms",
"jtag_tdi", "jtag_tck", "jtag_tdo", and "loop_a" and "loop_b" for a test of ordinary pins. A
header and a bare pad may share them. Nothing else may: the C5 reads two of them at its start.
Values are from Espressif's module datasheets (section 9) and hardware design guides.
"""

from wyred.parts import register_builder
from easyduino_corpus.kit import GND, Kit, by_label, db_pins


def esp32_module(kind, entry, part, value, usb, boot, gpio, adc, startup, status,
                 jtag, loop):
    """Register the part builder for one module. Pins are given by datasheet name;
    ``usb`` is (D-, D+), ``jtag`` is (TMS, TDI, TCK, TDO), and ``loop`` is two
    ordinary pins."""
    pins = db_pins(entry)
    pools = {"gpio": gpio, "adc": adc, "startup_pin": startup}
    used = [*usb, boot, status, *gpio, *adc, *startup, *jtag, *loop, "TX0", "RX0", "EN"]
    if len(set(used)) != len(used):
        raise ValueError("%s: a pin is given two uses" % kind)

    def build(role, _pools):
        v33 = by_label(role)["pwr"]["volts"]
        ends = {name: name for name in used}
        ends.update({"GND": GND, "EPAD": GND, "3V3": v33})
        k = Kit(role)
        k.part("module", value, "mcu", "U", part=part, pins=
               [(n, name, ends.get(name)) for name, nums in pins.items() for n in nums],
               pool_units={iface: [{"io": pins[p][0]} for p in names]
                           for iface, names in pools.items()})
        for t in k.parts[0].terminals:
            for iface in pools:
                if {"io": t["name"]} in k.parts[0].pool_units[iface]:
                    t["iface"], t["iface_member"] = iface, "provide"
        k.cap("c_bulk", "22uF", v33, "module supply: 22uF and 0.1uF",
              part="samsung/cl21a226maqnnne")
        k.cap("c_fast", "100nF", v33, "module supply: 22uF and 0.1uF")
        k.res("r_en", "10k", v33, "EN", "EN must not float; 10k and 1uF let the supply settle")
        k.cap("c_en", "1uF", "EN", "EN must not float; 10k and 1uF let the supply settle")
        k.res("r_boot", "10k", v33, boot, "pull-up at the boot pin, as the design guide advises")
        for sig, pin in zip(("dm", "dp"), usb):
            k.res("r_" + sig, "33R", pin, "USB_" + sig, "series resistor in each USB line")
        k.give("usb", {"dp": "USB_dp", "dm": "USB_dm"})
        k.give("reset_n", {"line": "EN"})
        k.give("boot_n", {"line": boot})
        k.give("debug", {"d0": "TX0", "d1": "RX0"})     # a serial port
        k.give("status_io", {"io": status})
        for iface, pin in zip(("jtag_tms", "jtag_tdi", "jtag_tck", "jtag_tdo", "loop_a", "loop_b"),
                              (*jtag, *loop)):
            k.give(iface, {"io": pin})
        return k.done()

    register_builder(kind, build)
