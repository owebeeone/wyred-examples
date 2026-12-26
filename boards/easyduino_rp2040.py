"""The Easyduino RP2040 as a physical board: 21 x 51 mm, four copper layers.

The circuit comes from ``easyduino_corpus/easyduino_rp2040.py`` and the parts from
wyred-parts. Everything else about the board is said here. Sizes were chosen to match the
real Easyduino; its header rows are 17.78 mm apart (700 mils), as its designer intended,
where the real board has 17.907 mm by mistake.
"""

from wyred_layout import (AtEdge, Beside, Board, Checks, Column, Facing, Factory, Group, Label,
                          Layers, Mounting, Near, PartNumbers, PinLabels, Pour, Rows, Side,
                          SolidJoint, Spacing, Tracks, Width, Within, rounded_rectangle)
import blocks

CHIP = "core/chip"


class EasyduinoRP2040(Board):
    circuit = "easyduino_rp2040_reva"
    title = "Easyduino RP2040"

    # shape and layers
    outline = rounded_rectangle(21, 51, corner=1)
    layers = Layers(copper=("top", "In1", "In2", "bottom"), planes={"In1": "GND", "In2": "+3V3"},
                    thickness=1.6, mask="Black", lettering="White")
    made_by = Factory("standard_4_layer")
    screws = [Mounting("mountinghole/mountinghole_2.2mm_m2", corner, inset=(4, 2.3))
              for corner in (("north", "west"), ("north", "east"), ("south", "west"),
                             ("south", "east"))]

    # what the hand and the cable meet
    usb = AtEdge("usb", "north", angle=180, overhang=0.3)
    debug = AtEdge("debug_pins", "south", angle=90, overhang=-0.15)
    headers = Rows("left", "right", spacing=17.78, angle=180, side="bottom")
    buttons = [Within(("boot_button", "reset_button"), x=(0, 0.286)),
               Column(("reset_button", "boot_button"), pitch=(5.0, 5.7)),
               Facing(("boot_button", "reset_button"), 90),
               Group(("boot_button", "reset_button")),
               Near(CHIP + "/r_run.2", "reset_button.2", 4)]
    lights = [Within(("power_led/led", "led_a/led", "led_b/led"), x=(0.69, 1)),
              Column(("power_led/led", "led_b/led", "led_a/led"), pitch=(1.0, 1.0)),
              Facing(("power_led/led", "led_a/led", "led_b/led"), 180),
              Facing(("power_led", "led_a/r", "led_b/r"), 0),
              Beside("power_led", "left", "power_led/led"), Beside("led_a/r", "left", "led_a/led"),
              Beside("led_b/r", "left", "led_b/led"),
              Group(("power_led", "power_led/led", "led_a/r", "led_a/led", "led_b/r",
                     "led_b/led"))]
    # every test pad is underneath, where one fixture can reach them all
    probes = Side(blocks.RP2040_PROBES + ("taps", "taps/v33", "taps/gnd1", "taps/gnd2"), "bottom")

    # the rules each block brings
    core = blocks.rp2040_core("core")
    regulator = blocks.regulator_3v3("reg")
    port = blocks.usb_c_port("usb")
    sense = blocks.supply_sense("usb_sense", CHIP + ".36")
    feed = [Near("feed.A", "usb.A4", 7), Near("reg.VI", "feed.K", 6)]
    cable = [Near("debug_cable.1", "debug_pins.1", 7), Facing(("debug_cable",), 0)]
    spacing = Spacing(0.3)

    # copper
    tracks = Tracks(width=0.2, clearance=0.15, via=0.6, via_hole=0.3)
    supply_width = Width(("VBUS", "VSYS"), 0.5, name="supply")
    ground = Pour("GND", ("top", "bottom"), inset=0.5, join="relief_through_only")
    core_supply = Pour("+1V1", ("In2",), around=CHIP, join="relief")
    shell = SolidJoint("usb", ("SH",))

    # lettering
    pin_names = PinLabels(("left", "right"), of=CHIP, side="bottom", size=0.7,
                          rename=(("GPIO", "GP"), ("_ADC", "_A"), ("+3V3", "3.3V")))
    debug_names = PinLabels(("debug_pins",), of=CHIP, side="bottom", size=0.7,
                            rename=(("SWD", "SWDIO"),))
    name = Label("Easyduino RP2040", at=(0.5, 0.5), side="bottom", size=1.0, angle=90,
                 font="hershey/futuram")
    maker = Label("wyred", at=(0.5, 0.2), side="bottom", size=1.2, font="hershey/scripts")
    reset = Label("RST", beside="reset_button", size=0.8)
    boot = Label("BT", beside="boot_button", size=0.8)
    numbers = PartNumbers(size=0.7)

    crowded = Checks("ignore", ("courtyards_overlap",),
                     why="small parts stand closer than KiCad's usual margin; `spacing` sets ours")
    screw_heads = Checks("ignore", ("npth_inside_courtyard", "pth_inside_courtyard"),
                         why="a screw head overlaps the header's plastic, as on the real board")
