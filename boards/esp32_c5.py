"""The ESP32-C5 board: 25.4 x 48 mm without the aerial, which reaches 6.5 mm further.

The circuit comes from ``easyduino_corpus/esp32_c5_board.py``; ``radio_board.py`` holds
everything that does not depend on the module.
"""

from wyred_layout import AtEdge, Label, Near, rounded_rectangle
from radio_board import MODULE, RadioBoard


class Esp32C5(RadioBoard):
    circuit = "esp32_c5_board"
    title = "wyred ESP32-C5"
    outline = rounded_rectangle(25.4, 48, corner=1)

    module = AtEdge(MODULE, "north", angle=0, overhang=6.5)
    usb_lines = [Near(MODULE + "/r_dm.1", MODULE + ".IO13", 6), Near(MODULE + "/r_dp.1", MODULE + ".IO14", 6)]

    name = Label("ESP32-C5", at=(0.5, 0.6), side="bottom", size=1.2, font="hershey/futuram")
    status = Label("IO10", beside="status_led/led", size=0.8)
