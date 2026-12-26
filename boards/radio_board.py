"""What the boards for Espressif radio modules share, whichever module they carry.

Two rows of header pins 22.86 mm (0.9 inch) apart, as on Espressif's DevKitC boards, with
the module between them. The module's aerial hangs past the north edge, as Espressif
advises, so that no board and no copper is near it. The USB socket is at the south edge.
The circuit is ``RadioBoard`` in ``easyduino_corpus/esp32_c5_board.py``.
"""

from wyred_layout import (AtEdge, Beside, Board, Checks, Facing, Factory, Group, Label, Layers,
                          Near, PartNumbers, PinLabels, Pour, Rows, Side, SolidJoint, Spacing,
                          Tracks, Width, Within)
import blocks

MODULE = "core/module"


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
    probes = Side(("taps", "taps/v33", "taps/gnd1", "taps/gnd2"), "bottom")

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
    numbers = PartNumbers(size=0.7)

    crowded = Checks("ignore", ("courtyards_overlap",),
                     why="small parts stand closer than KiCad's usual margin; `spacing` sets ours")
