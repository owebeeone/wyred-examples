"""What the boards for Espressif radio modules share, whichever module they carry.

Two rows of header pins 22.86 mm (0.9 inch) apart, as on Espressif's DevKitC boards, with
the module between them. The module's aerial hangs past the north edge, as Espressif
advises, so that no board and no copper is near it. The USB socket is at the south edge.
The circuit is ``RadioBoard`` in ``easyduino_corpus/esp32_c5_board.py``.
"""

from wyred_layout import (AtEdge, Beside, Board, Checks, Facing, Factory, Group, Label, Layers,
                          Mounting, Near, PartNumbers, PinLabels, Pour, Rows, SolidJoint, Spacing, Tracks,
                          Width, Within)
import blocks

MODULE = "core/module"

#: The jig's pads, lowest row first: (part, printed name), from left to right seen from the
#: top. A radio board of any length has them in the same places, measured from the USB edge,
#: so that one jig fits all. 3.2 mm apart leaves room for ordinary 2.54 mm probes.
JIG = ((("vsys", "5V"), ("dm", "D-"), ("dp", "D+"), ("", "VBUS")),
       (("v33", "3V3"), ("gnd1", "GND"), ("gnd2", "GND"), ("boot", "BOOT")),
       (("reset", "EN"), ("io_a", "A"), ("rx", "RX"), ("tx", "TX")),
       (("tms", "TMS"), ("tdi", "TDI"), ("tck", "TCK"), ("tdo", "TDO")),
       (("io_b", "B"), ("status", "LED")))
JIG_Y, JIG_ACROSS, JIG_UP, JIG_BODY = 14.0, 3.2, 3.8, 1.25


def jig_pads():
    """Every pad at its place on the back, and its name below it."""
    words = []
    for n, row in enumerate(JIG):
        for k, (pad, text) in enumerate(row):
            part = "jig/" + pad if pad else "jig"
            words += [AtEdge(part, "south", angle=0, overhang=JIG_BODY - JIG_Y - n * JIG_UP,
                             shift=(1.5 - k) * JIG_ACROSS, side="bottom"),
                      Label(text, beside=part, where="below", side="bottom", size=0.7,
                            line=0.12)]
    return words


JIG_PARTS = tuple("jig/" + pad if pad else "jig" for row in JIG for pad, _ in row)


class RadioBoard(Board):
    layers = Layers(copper=("top", "In1", "In2", "bottom"), planes={"In1": "GND", "In2": "+3V3"},
                    thickness=1.6, mask="Black", lettering="White")
    made_by = Factory("standard_4_layer")

    # what the hand and the cable meet
    usb = AtEdge("usb", "south", angle=0, overhang=0.3)
    headers = Rows("left", "right", spacing=22.86, angle=180, side="bottom")
    buttons = [Within(("boot_button",), x=(0.1, 0.3), y=(0, 0.25)),
               Within(("reset_button",), x=(0.7, 0.9), y=(0, 0.25)),
               Facing(("boot_button", "reset_button"), 90)]
    lights = [Beside("power_led", "left", "power_led/led"),
              Beside("status_led/r", "left", "status_led/led"),
              Facing(("power_led", "status_led/r"), 0),
              Facing(("power_led/led", "status_led/led"), 180),
              Group(("power_led", "power_led/led")), Group(("status_led/r", "status_led/led"))]
    jig = jig_pads()
    # Two dowel pins of the jig set the board's place. 15 mm apart, below the last pin names.
    registration = [Mounting("wyred/registration_hole_2.1mm", ("south", side), inset=(5.2, 2.2))
                    for side in ("west", "east")]

    # the rules each block brings
    core = blocks.esp32_core("core")
    supply = blocks.buck_3v3("reg")
    port = blocks.guarded_usb_c_port("usb")
    feed = [Near("feed.A", "usb.A4", 9), Near("reg.VIN", "feed.K", 8)]
    spacing = Spacing(0.3)

    # copper
    tracks = Tracks(width=0.2, clearance=0.15, via=0.6, via_hole=0.3)
    supply_width = Width(("VBUS", "VSYS", "+3V3", "reg.SW"), 0.5, name="supply")
    ground = Pour("GND", ("top", "bottom"), inset=0.5, join="relief_through_only")
    shell = SolidJoint("usb", ("SH",))

    # lettering
    pin_names = PinLabels(("left", "right"), of=MODULE, side="bottom", size=0.8,
                          rename=(("+3V3", "3.3V"), ("VSYS", "5V")))
    maker = Label("wyred", at=(0.5, 0.2), side="bottom", size=1.2, font="hershey/scripts")
    reset = Label("RESET", beside="reset_button", size=0.8)
    boot = Label("BOOT", beside="boot_button", size=0.8)
    on = Label("ON", beside="power_led/led", size=0.8)
    numbers = PartNumbers(size=0.7, skip=JIG_PARTS)

    crowded = Checks("ignore", ("courtyards_overlap",),
                     why="small parts stand closer than KiCad's usual margin; `spacing` sets ours")
