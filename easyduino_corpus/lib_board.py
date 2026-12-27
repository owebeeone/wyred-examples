"""Reusable blocks for small USB development boards. Nothing here knows which
processor is used: blocks ask for "usb", "reset_n", "boot_n", "debug", "gpio"
and "adc", and any core that offers them will do.

Pins come from the wyred-parts database. Values come from the Easyduino RP2040
schematic and its readme.md; none was checked against a datasheet.
"""

from wyred import Module, demand, late, param, provide
from wyred.parts import register_builder
from easyduino_corpus.kit import GND, Kit, Rail, attr, by_label, db_pins


# --- USB-C socket: drives VBUS, asks the core for its USB data pair ---------

class UsbCPort(Module):
    kind = "usb_c_port"
    vbus = provide("power", volts=5.0, rail="VBUS")
    data = demand("usb")


def _usb_c(role, pools):
    vbus = role["capabilities"][0]
    ends = {"VBUS": Rail(vbus["volts"], vbus["rail"]), "GND": GND,
            "SHIELD": GND, "D+": "DP", "D-": "DM", "CC1": "CC1", "CC2": "CC2"}
    k = Kit(role)
    k.part("port", "USB_C_Receptacle_USB2.0", "connector", "J",
           part="shou-han/type-c-16pin-2md-073", pins=
           [(n, name, ends.get(name))
            for name, nums in db_pins(
                "components/shou-han/type/type-c-16pin-2md-073").items()
            for n in nums])
    for cc in ("CC1", "CC2"):
        k.res(cc.lower(), "5.1k", cc, GND,
              "USB-C device: 5.1k from each CC pin to ground")
    if role["kind"] == "usb_c_port_guarded":
        for line, end in (("vbus", ends["VBUS"]), ("dp", "DP"), ("dm", "DM")):
            k.part("surge_" + line, "LESD5D5.0CT1G", "tvs_diode", "D",
                   [("1", "", end), ("2", "", GND)],
                   "a surge diode at the socket on each line a finger can reach",
                   part="lrc/lesd5d5.0ct1g")
    k.need("usb", {"dp": "DP", "dm": "DM"})
    return k.done()


class GuardedUsbCPort(UsbCPort):
    """The same socket with a surge diode on the supply and on both data lines, as on
    Espressif's own boards."""

    kind = "usb_c_port_guarded"


# --- supplies ---------------------------------------------------------------

class DiodeFeed(Module):
    """Feeds one supply from another through a Schottky diode, so that an
    outside supply cannot push current back. The 0.3 V drop is an estimate."""

    kind = "diode_feed"
    vin_volts = param(5.0)
    vout_volts = param(4.7)
    rail_name = param("VSYS")
    vin = demand("power", volts=late("vin_volts"))
    out = provide("power", volts=late("vout_volts"), rail=late("rail_name"))


def _diode_feed(role, pools):
    out = role["capabilities"][0]
    k = Kit(role)
    k.part("diode", "D_Schottky", "diode", "D",
           part="jscj/b5819w-sl", pins=
           [("1", "K", Rail(out["volts"], out["rail"])),
            ("2", "A", by_label(role)["vin"]["volts"])])
    return k.done()


class Regulator33(Module):
    """XC6206P332MR and its two capacitors. The Easyduino readme gives 200 mA
    as the most it can supply; no check in wyred reads that number."""

    kind = "regulator_3v3"
    vin_volts = param(4.7)
    vin = demand("power", volts=late("vin_volts"))
    out = provide("power", volts=3.3, rail="+3V3", max_ma=200)


def _regulator(role, pools):
    vin, out = by_label(role)["vin"]["volts"], role["capabilities"][0]
    drive = Rail(out["volts"], out["rail"])
    ends = {"VI": vin, "VO": drive, "GND": GND}
    k = Kit(role)
    k.part("ldo", "XC6206P332MR", "ldo", "U",
           part="umw/xc6206p332mr", pins=
           [(nums[0], name, ends[name]) for name, nums in db_pins(
               "components/umw/xc/xc6206p332mr").items()])
    k.cap("c_in", "1uF", vin, "XC6206: 1uF at the input (readme)")
    k.cap("c_out", "1uF", drive, "XC6206: 1uF at the output (readme)")
    return k.done()


class Buck33(Module):
    """TLV62569 step-down switcher: enough for a radio module, which needs 0.6 A. The chip
    and its coil could give 1.9 A; the feed diode allows 1 A in, and a plain USB port less.
    Values from TI's datasheet (SLVSDG1C, section 8.2), checked against it, and the feedback
    parts from Espressif's S31-Function-CoreBoard-1, which has the same regulator."""

    kind = "buck_3v3"
    vin_volts = param(4.7)
    vin = demand("power", volts=late("vin_volts"))
    out = provide("power", volts=3.3, rail="+3V3", max_ma=1000)


def _buck(role, pools):
    vin, out = by_label(role)["vin"]["volts"], role["capabilities"][0]
    drive = Rail(out["volts"], out["rail"])
    ends = {"VIN": vin, "EN": vin, "GND": GND, "SW": "SW", "FB": "FB"}
    k = Kit(role)
    k.part("buck", "TLV62569DBV", "buck_regulator", "U", part="ti/tlv62569dbvr", pins=
           [(nums[0], name, ends[name]) for name, nums in db_pins(
               "components/ti/tlv/tlv62569dbvr").items()])
    k.part("coil", "2.2uH", "inductor", "L", [("1", "", "SW"), ("2", "", drive)],
           "TLV62569: 2.2uH", part="sunlord/wpn252012h2r2mt")
    k.cap("c_in", "10uF", vin, "TLV62569: at least 4.7uF at the input",
          part="samsung/cl21a106kaynnne")
    k.cap("c_out", "22uF", drive, "TLV62569: 10uF to 47uF at the output",
          part="samsung/cl21a226maqnnne")
    why = "output = 0.6 V x (1 + 100k / 22.1k) = 3.31 V"
    k.res("r_top", "100k", drive, "FB", why)
    k.res("r_low", "22.1k", "FB", GND, why)
    k.cap("c_ff", "22pF", drive, "passes fast changes to the feedback pin", b="FB")
    return k.done()


class SupplySense(Module):
    """Tells a processor pin whether a supply is present, through a divider
    built from one resistor value."""

    kind = "supply_sense"
    volts = param(5.0)
    logic_volts = param(3.3)
    src = demand("power", volts=late("volts"))
    tap = demand("gpio", logic_volts=late("logic_volts"))


def _supply_sense(role, pools):
    vin, logic = by_label(role)["src"]["volts"], attr(role, "logic_volts")
    low = max(1, round(logic / (vin - logic)))    # equal resistors below tap
    why = "divider %gV to %.2fV from %d equal resistors" % (
        vin, vin * low / (low + 1), low + 1)
    k = Kit(role)
    k.res("top", "5.1k", "TAP", vin, why)
    above = "TAP"
    for n in range(1, low + 1):
        # drawn as on the real board: pin 2 towards the tap
        below = GND if n == low else "DIV%d" % n
        k.res("low%d" % n, "5.1k", below, above, why)
        above = below
    k.need("gpio", {"io": "TAP"})
    return k.done()


# --- lights, buttons, test pads ---------------------------------------------

class StatusLed(Module):
    """A light on the one pin that the core keeps for it. That pin is on a header as well."""

    kind = "indicator_led"
    drive = demand("status_io")


class PowerLed(Module):
    kind = "indicator_led"
    pwr = demand("power", volts=3.3)


class Led(Module):
    kind = "indicator_led"
    drive = demand("gpio")


def _led(role, pools):
    supply = by_label(role).get("pwr")
    k = Kit(role)
    # On a supply, the resistor is the part the design asked to power: the
    # harness wants to see a non-generated part on the supply it demanded.
    k.res("r", "1k", supply["volts"] if supply else "DRIVE", "A",
          None if supply else "LED series resistor (board value)",
          load=bool(supply))
    k.part("led", "LED", "led", "D", [("1", "K", GND), ("2", "A", "A")],
           part="yongyu/szyy0402w")
    if not supply:
        k.need(role["demands"][0]["iface"], {"io": "DRIVE"})
    return k.done()


class ResetButton(Module):
    kind = "button_to_ground"
    press = demand("reset_n")


class BootButton(Module):
    kind = "button_to_ground"
    press = demand("boot_n")


def _button(role, pools):
    k = Kit(role)
    k.part("sw", "SW_Push", "switch", "SW",
           [("1", "", GND), ("2", "", "LINE")],
           part="alps-alpine/skrpace010")
    k.need(role["demands"][0]["iface"], {"line": "LINE"})
    return k.done()


class SupplyTaps(Module):
    """Bare pads for a meter: one on each supply, two on ground."""

    kind = "supply_taps"
    vsys = demand("power", volts=4.7)
    v33 = demand("power", volts=3.3)


def _supply_taps(role, pools):
    k = Kit(role)
    for label, d in by_label(role).items():
        k.pad(label, d["volts"])
    k.pad("gnd1", GND)
    k.pad("gnd2", GND)
    return k.done()


class JigPads(Module):
    """Bare pads for the probes of a factory jig: enough to power a radio board, load its
    program by USB or by the serial port, debug it by JTAG, and test that it works.

    ``loop_a`` and ``loop_b`` are ordinary pins: a test program drives one and reads the other.
    The light's pin is there so that the jig can see the light's signal. All of these are on a
    header or the socket too; a pad only saves the jig from touching those."""

    kind = "jig_pads"
    vbus = demand("power", volts=5.0)
    vsys = demand("power", volts=4.7)
    v33 = demand("power", volts=3.3)
    usb = demand("usb")
    reset = demand("reset_n")
    boot = demand("boot_n")
    debug = demand("debug")
    tms = demand("jtag_tms")
    tdi = demand("jtag_tdi")
    tck = demand("jtag_tck")
    tdo = demand("jtag_tdo")
    loop_a = demand("loop_a")
    loop_b = demand("loop_b")
    status = demand("status_io")


#: Signals of each connection a jig probes, with the pad each one gets.
JIG = {"usb": {"dp": "dp", "dm": "dm"}, "reset_n": {"line": "reset"}, "boot_n": {"line": "boot"},
       "debug": {"d0": "tx", "d1": "rx"}, "status_io": {"io": "status"},
       "jtag_tms": {"io": "tms"}, "jtag_tdi": {"io": "tdi"}, "jtag_tck": {"io": "tck"},
       "jtag_tdo": {"io": "tdo"}, "loop_a": {"io": "io_a"}, "loop_b": {"io": "io_b"}}


def _jig_pads(role, pools):
    big = {"footprint": "testpoint/testpoint_pad_d1.5mm"}     # 1.5 mm across
    k = Kit(role)
    for label, d in by_label(role).items():
        if d["iface"] == "power":
            k.pad(label, d["volts"], **big)
    for name in ("gnd1", "gnd2"):
        k.pad(name, GND, **big)
    for iface, wires in JIG.items():
        for pad in wires.values():
            k.pad(pad, pad, **big)
        k.need(iface, wires)
    return k.done()


# --- connectors that carry the core's signals -------------------------------

HEADERS = {                       # value on the schematic -> database part
    "Conn_01x03": "generic/pin_header/2.54mm/1x03",
    "Conn_01x16": "generic/pin_header/2.54mm/1x16",
    "Conn_01x20": "generic/pin_header/2.54mm/1x20",
    "Conn_01x03_MountingPin": "jst/bm03b-srss-tb"}


class PinHeader(Module):
    """A connector row. Each demand names the positions it takes with
    ``pins=``; every position that nothing takes is ground."""

    kind = "pin_header"
    positions = param(3)
    part = param("Conn_01x03")
    mount = param(())
    body = provide("connector_body", positions=late("positions"),
                   part=late("part"), mount=late("mount"))


class ModuleHeader(PinHeader):
    """One side of a radio board. ``idle`` positions join nothing: another maker's board has
    a signal there, so ground could short an accessory made for it."""

    positions = param(16)
    part = param("Conn_01x16")
    idle = param(())
    body = provide("connector_body", positions=late("positions"),
                   part=late("part"), mount=late("mount"), idle=late("idle"))


#: What a header calls the wire of a one-wire signal.
WIRE = {"reset_n": "line", "boot_n": "line"}


class DebugHeader(PinHeader):
    debug = demand("debug", pins=(1, 3))


def _pin_header(role, pools):
    ends, ports = {}, []
    for label, d in by_label(role).items():
        pins = d["attrs"]["pins"]
        if d["iface"] == "power":
            ends.update({p: d["volts"] for p in pins})
        else:
            ends.update({p: "%s%d" % (label, p) for p in pins})
            wires = [ends[p] for p in pins]
            ports.append(("%s#%s" % (d["iface"], label),
                          [{"d%d" % n: w for n, w in enumerate(wires)}]
                          if d["iface"] == "debug"
                          else [{WIRE.get(d["iface"], "io"): w} for w in wires]))
    ends.update({p: None for p in attr(role, "idle", ())})
    rows = [(str(p), "Pin_%d" % p, ends.get(p, GND))
            for p in range(1, attr(role, "positions") + 1)]
    rows += [(m, "Mount", GND) for m in attr(role, "mount")]
    k = Kit(role)
    value = attr(role, "part")
    k.part("j", value, "connector", "J", rows, part=HEADERS[value])
    for key, units in ports:
        k.need(key, *units)
    return k.done()


register_builder("usb_c_port", _usb_c)
register_builder("usb_c_port_guarded", _usb_c)
register_builder("buck_3v3", _buck)
register_builder("diode_feed", _diode_feed)
register_builder("regulator_3v3", _regulator)
register_builder("supply_sense", _supply_sense)
register_builder("indicator_led", _led)
register_builder("button_to_ground", _button)
register_builder("supply_taps", _supply_taps)
register_builder("jig_pads", _jig_pads)
register_builder("pin_header", _pin_header)
