"""The real Easyduino RP2040 board's reference designators, by role.

Back-annotation data only: the circuit rules never read it to decide anything.
Keys are role ids, then the name a rule gave the part. A role that is not
listed gets names minted by the engine. The ESP32-S3 core has no real board;
its names only fill the gaps that the RP2040 core leaves.
"""

REFDES = {
    "usb": {"port": "J1", "cc1": "R1", "cc2": "R2"},
    "feed": {"diode": "D1"},
    "reg": {"ldo": "U1", "c_in": "C13", "c_out": "C14"},
    "usb_sense": {"top": "R3", "low1": "R6", "low2": "R7"},
    "power_led": {"r": "R12", "led": "D2"},
    "led_a": {"r": "R14", "led": "D4"},
    "led_b": {"r": "R13", "led": "D3"},
    "boot_button": {"sw": "SW1"},
    "reset_button": {"sw": "SW2"},
    "left": {"j": "J3"},
    "right": {"j": "J4"},
    "debug_pins": {"j": "J5"},
    "debug_cable": {"j": "J6"},
    "taps": {"vsys": "TP1", "v33": "TP2", "gnd1": "TP7", "gnd2": "TP14"},
    # RP2040 core
    "core.chip": {
        "chip": "U2",
        "decouple/DVDD_23": "C1", "decouple/DVDD_50": "C2", "decouple/VREG_VOUT_45": "C3",
        "decouple/VREG_IN_44": "C4", "decouple/IOVDD_1": "C5", "decouple/IOVDD_10": "C6",
        "decouple/IOVDD_22": "C7", "decouple/IOVDD_33": "C8", "decouple/IOVDD_42": "C9",
        "decouple/IOVDD_49": "C10", "decouple/USB_VDD_48": "C11", "decouple/ADC_AVDD_43": "C12",
        "r_dp": "R4", "r_dm": "R5", "r_run": "R11", "r_boot": "R15",
        "tp_d0": "TP5", "tp_d1": "TP6"},
    "core.flash": {
        "flash": "U3", "c": "C15", "r_cs": "R10",
        "tp_cs": "TP8", "tp_clk": "TP9", "tp_io0": "TP10",
        "tp_io1": "TP11", "tp_io2": "TP12", "tp_io3": "TP13"},
    "core.crystal": {
        "xtal": "Y1", "c_in": "C16", "c_out": "C17",
        "r_feedback": "R8", "r_series": "R9", "tp_in": "TP3",
        "tp_out": "TP4"},
    # ESP32-S3 core (no real board)
    "core.module": {
        "module": "U2", "c_bulk": "C1", "c_fast": "C2", "c_en": "C3",
        "r_en": "R4", "r_boot": "R5"},
}
