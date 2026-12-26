"""Placement rules that come with a circuit block, on whatever board uses it.

Each function takes the block's path in the circuit and returns board words.
"""

from wyred_layout import Group, Near, PadVias, Room

#: The test pads of the RP2040 core, as paths on a board that calls the core "core".
RP2040_PROBES = tuple("core/" + pad for pad in (
    "chip/tp_d0", "chip/tp_d1", "crystal/tp_in", "crystal/tp_out", "flash/tp_cs", "flash/tp_clk",
    "flash/tp_io0", "flash/tp_io1", "flash/tp_io2", "flash/tp_io3"))


def rp2040_core(core, room=1.3, reach=4.2):
    """Chip, flash, crystal and their small parts, as in ``easyduino_corpus.lib_rp2040``."""
    chip, flash, xtal = core + "/chip", core + "/flash", core + "/crystal"
    supply_pins = ["IOVDD_1", "IOVDD_10", "IOVDD_22", "IOVDD_33", "IOVDD_42", "IOVDD_49",
                   "USB_VDD_48", "ADC_AVDD_43", "DVDD_23", "DVDD_50", "VREG_IN_44", "VREG_VOUT_45"]
    capacitors = [Near("%s/decouple/%s.1" % (chip, pin), "%s.%s" % (chip, pin.rsplit("_")[-1]), reach)
                  for pin in supply_pins]
    return capacitors + [
        Room(chip, room),                                    # tracks must get out of the chip
        PadVias(chip, "57"),                                 # its ground, straight to the plane
        Room(flash, 0.45),
        Near(flash + "/c.1", flash + ".VCC", 2.0),
        Near(flash + ".CLK", chip + ".QSPI_SCLK", 9.0),
        Near(flash + "/r_cs.2", flash + ".1", 4.0),          # the flash's select pin
        Near(chip + "/r_boot.1", flash + ".1", 4.0),
        Near(chip + "/r_dp.2", chip + ".USB_DP", 4.0),
        Near(chip + "/r_dm.2", chip + ".USB_DM", 4.0),
        Near(xtal + ".1", chip + ".XIN", 9.0),
        Near(xtal + "/r_series.2", chip + ".XOUT", 6.0),
        Near(xtal + "/c_in.1", xtal + ".1", 2.5),
        Near(xtal + "/c_out.1", xtal + ".3", 2.5),
        Near(xtal + "/r_feedback.1", xtal + ".1", 4.0),
        Group((xtal, xtal + "/c_in", xtal + "/c_out", xtal + "/r_feedback", xtal + "/r_series")),
        Group((flash, flash + "/c", flash + "/r_cs", chip + "/r_boot"))]


def regulator_3v3(reg):
    return [Near(reg + "/c_in.1", reg + ".VI", 2.0), Near(reg + "/c_out.1", reg + ".VO", 2.0),
            Group((reg, reg + "/c_in", reg + "/c_out"))]


def usb_c_port(usb):
    return [Room(usb, 0.4), Near(usb + "/cc1.1", usb + ".CC1", 4.0),
            Near(usb + "/cc2.1", usb + ".CC2", 4.0)]


def supply_sense(sense, pin):
    """The divider sits by the processor pin that reads it."""
    return [Near(sense + "/low1.2", pin, 7.0), Near(sense + "/top.1", sense + "/low1.2", 3.0),
            Near(sense + "/low2.2", sense + "/low1.1", 3.0)]


def buck_3v3(reg):
    """TI's layout advice for the TLV62569: capacitors and coil close, feedback parts at the
    feedback pin."""
    coil, feedback = reg + "/coil", reg + ".FB"
    return [Near(reg + "/c_in.1", reg + ".VIN", 2.6), Near(coil + ".1", reg + ".SW", 3.0),
            Near(reg + "/c_out.1", coil + ".2", 3.0), Near(reg + "/r_low.1", feedback, 2.5),
            Near(reg + "/r_top.2", feedback, 2.5), Near(reg + "/c_ff.2", feedback, 3.5),
            Group((reg, coil, reg + "/c_in", reg + "/c_out", reg + "/r_low", reg + "/r_top",
                   reg + "/c_ff"))]


def guarded_usb_c_port(usb):
    """The surge diodes stand at the socket, before anything else."""
    return usb_c_port(usb) + [Near(usb + "/surge_dp.1", usb + ".A6", 5.0),
                              Near(usb + "/surge_dm.1", usb + ".A7", 5.0),
                              Near(usb + "/surge_vbus.1", usb + ".B4", 5.0)]


def esp32_core(core):
    """An Espressif radio module, as in ``easyduino_corpus.lib_esp32``.

    The small capacitor stands at the module's supply pin, the large one anywhere near its
    lower end: whole layers of copper for ground and 3.3 V join that one to the pin.
    The reset filter stands right below the module, since a long wire at EN catches noise."""
    module = core + "/module"
    return [Room(module, 0.4), Near(module + "/c_fast.1", module + ".3V3", 3.0),
            Near(module + "/c_bulk.1", module + ".3V3", 24.0),
            Near(module + "/c_en.1", module + "/r_en.2", 4.0),
            Near(module + "/c_en.1", module + ".EN", 21.0),
            Group((module + "/c_en", module + "/r_en")),
            Group((module + "/r_dm", module + "/r_dp"))]
