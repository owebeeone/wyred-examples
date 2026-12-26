"""The ESP32-S31 board: 25.4 x 56 mm without the aerial, which reaches 6 mm further.

The circuit comes from ``easyduino_corpus/esp32_s31_board.py``; ``radio_board.py`` holds
everything that does not depend on the module. The module's datasheet is preliminary.
"""

from wyred_layout import AtEdge, Label, Near, rounded_rectangle
from radio_board import MODULE, RadioBoard


class Esp32S31(RadioBoard):
    circuit = "esp32_s31_board"
    title = "wyred ESP32-S31"
    outline = rounded_rectangle(25.4, 56, corner=1)

    module = AtEdge(MODULE, "north", angle=0, overhang=6)
    usb_lines = [Near(MODULE + "/r_dm.1", MODULE + ".IO33", 6), Near(MODULE + "/r_dp.1", MODULE + ".IO34", 6)]

    name = Label("ESP32-S31", at=(0.5, 0.6), side="bottom", size=1.2, font="hershey/futuram")
    status = Label("IO35", beside="status_led/led", size=0.8)
