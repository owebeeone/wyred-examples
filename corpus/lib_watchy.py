"""Watchy (SQFMI, v3.0 root tree) part vocabulary — the M3 real-design
library.

Kind-keyed builders for the real parts of the Watchy ESP32-S3 e-paper watch
(third-party/watchy, root == v3.0), registered on import
(``parts.register_builder`` — declaration = registration, law 1). Each
builder returns a ``Realization``: the role's primary part(s) plus its
GENERATED application circuit (the passives every datasheet reference
design brings — charge-programming resistor, boost network, load caps,
pull-ups), with terminal-accurate structured fields (pad numbers as
terminal names, datasheet pin labels as free-form ``function`` text,
electrical meaning ONLY in role/req_v/prov_v/iface fields per
EMIT_CONTRACT).

Identity: every proto carries the REAL BOARD's refdes (PartProto.refdes —
back-annotation data of this L2 library realization, aligning the emitted
netlist with the physical board so the cross-artifact agreement is
measurable node-for-node). The L1 intent (corpus/watchy_v1.py) still
authors only roles/rails/demands: no refdes, pin name or part number
appears at layer 1.

The MCU's usable GPIO matrix is ONE declared pool ("gpio", 37 units in pad
order); WHICH pad serves which demand is the allocation record — the
firmware-facing pin-map. ``GPIO_UNIT`` maps datasheet GPIO names to pool
unit indexes so a layer-2 refinement can pin allocations in datasheet
vocabulary (an authored, recorded L2 decision — the ladder's author rung).

Pure Python 3 stdlib. No harness imports.
"""

from __future__ import annotations

from typing import Any, Dict, List

from wyred.parts import (PartProto, Realization, register_builder, term)


# ---------------------------------------------------------------------------
# small proto helpers (values are the REAL board's BOM values)
# ---------------------------------------------------------------------------

def _passive(name: str, refdes: str, value: str, kind: str, derived: str,
             prefix: str, terminals=None) -> PartProto:
    return PartProto(
        value=value, kind=kind, prefix=prefix, refdes=refdes,
        name=name, generated=True,
        derived=derived,
        terminals=terminals or [term("1", "passive"), term("2", "passive")])


def _res(name: str, refdes: str, value: str, derived: str, **kw) -> PartProto:
    p = _passive(name, refdes, value, "resistor", derived, "R")
    for k, v in kw.items():
        setattr(p, k, v)
    return p


def _cap(name: str, refdes: str, value: str, derived: str, **kw) -> PartProto:
    p = _passive(name, refdes, value, "capacitor", derived, "C")
    for k, v in kw.items():
        setattr(p, k, v)
    return p


def _diode(name: str, refdes: str, value: str, derived: str, **kw) -> PartProto:
    p = _passive(name, refdes, value, "diode", derived, "D",
                 terminals=[term("1", "passive", "K"),
                            term("2", "passive", "A")])
    for k, v in kw.items():
        setattr(p, k, v)
    return p


def _vdd(role: Dict[str, Any], default: float = 3.3) -> float:
    for d in role.get("demands", []) or []:
        if d["iface"] == "power" and d.get("volts") is not None:
            return float(d["volts"])
    return default


# ---------------------------------------------------------------------------
# ESP32-S3 module (U4) + its application circuit
# ---------------------------------------------------------------------------

# pad -> datasheet label for the QFN-56 (labels are HUMAN text only).
_ESP_FN = {
    "1": "LNA_IN/RF", "2": "VDD3P3", "3": "VDD3P3", "4": "CHIP_PU/RESET",
    "20": "VDD3P3_RTC", "21": "GPIO15/XTAL_32K_P", "22": "GPIO16/XTAL_32K_N",
    "25": "GPIO19/USB_D-", "26": "GPIO20/USB_D+", "29": "VDD_SPI",
    "46": "VDD3P3_CPU", "49": "U0TXD/GPIO43", "50": "U0RXD/GPIO44",
    "53": "XTAL_N", "54": "XTAL_P", "55": "VDDA", "56": "VDDA", "57": "GND",
}

# The declared GPIO pool: usable-matrix pads in pad order (pads dedicated
# to power/RF/EN/I2C/32k-xtal/USB/VDD_SPI/40M-xtal/U0-prog are NOT units).
_ESP_GPIO_PADS = [
    ("5", "GPIO0"), ("6", "GPIO1"), ("7", "GPIO2"), ("8", "GPIO3"),
    ("9", "GPIO4"), ("10", "GPIO5"), ("11", "GPIO6"), ("12", "GPIO7"),
    ("13", "GPIO8"), ("14", "GPIO9"), ("15", "GPIO10"), ("18", "GPIO13"),
    ("19", "GPIO14"), ("23", "GPIO17"), ("24", "GPIO18"), ("27", "GPIO21"),
    ("28", "GPIO26"), ("30", "GPIO27"), ("31", "GPIO28"), ("32", "GPIO29"),
    ("33", "GPIO30"), ("34", "GPIO31"), ("35", "GPIO32"), ("36", "GPIO48"),
    ("37", "GPIO47"), ("38", "GPIO33"), ("39", "GPIO34"), ("40", "GPIO35"),
    ("41", "GPIO36"), ("42", "GPIO37"), ("43", "GPIO38"), ("44", "GPIO39"),
    ("45", "GPIO40"), ("47", "GPIO41"), ("48", "GPIO42"), ("51", "GPIO45"),
    ("52", "GPIO46"),
]

#: datasheet GPIO name -> pool unit index (the refinement's pin vocabulary).
GPIO_UNIT: Dict[str, int] = {
    name: idx for idx, (_pad, name) in enumerate(_ESP_GPIO_PADS)}

_ESP_PWR_PADS = ("2", "3", "20", "46", "55", "56")


def _build_esp32s3(role, pools) -> Realization:
    vdd = _vdd(role)
    terms = []
    for pad in _ESP_PWR_PADS:
        terms.append(term(pad, "power_in", _ESP_FN[pad], req_v=vdd))
    terms.append(term("57", "ground", "GND"))
    terms.append(term("29", "power_out", "VDD_SPI", prov_v=vdd))
    terms.append(term("1", "signal", _ESP_FN["1"], iface="rf",
                      iface_member="provide"))
    terms.append(term("4", "signal", _ESP_FN["4"], iface="esp_en",
                      iface_member="provide"))
    terms.append(term("16", "signal", "GPIO11/SCL", iface="i2c",
                      iface_member="scl"))
    terms.append(term("17", "signal", "GPIO12/SDA", iface="i2c",
                      iface_member="sda"))
    for pad, member in (("25", "dm"), ("26", "dp")):
        terms.append(term(pad, "signal", _ESP_FN[pad], iface="usb",
                          iface_member="provide"))
    for pad in ("21", "22"):
        terms.append(term(pad, "passive", _ESP_FN[pad], iface="osc32",
                          iface_member="require"))
    for pad in ("54", "53"):
        terms.append(term(pad, "passive", _ESP_FN[pad], iface="osc40",
                          iface_member="require"))
    for pad in ("49", "50"):
        terms.append(term(pad, "signal", _ESP_FN[pad], iface="prog_uart",
                          iface_member="provide"))
    for pad, name in _ESP_GPIO_PADS:
        terms.append(term(pad, "signal", name, iface="gpio",
                          iface_member="provide"))

    u4 = PartProto(
        value="ESP32-S3", kind="mcu", prefix="U", refdes="U4",
        terminals=terms,
        attrs={"module": "ESP32-S3"},
        power_pins=[(pad, vdd) for pad in _ESP_PWR_PADS],
        ground_pins=["57"],
        i2c_pins={"sda": "17", "scl": "16"},
        demand_units={"osc40": [{"xp": "54", "xn": "53"}],
                      "osc32": [{"xp": "21", "xn": "22"}]},
        provide_units={"esp_en": [{"en": "4"}],
                       "usb": [{"dp": "26", "dm": "25"}],
                       "rf": [{"rf": "1"}],
                       "prog_uart": [{"tx": "49", "rx": "50"}]},
        pool_units={"gpio": [{"io": pad} for pad, _n in _ESP_GPIO_PADS]})

    app = "ESP32-S3 application circuit"
    parts = [
        u4,                                                    # 0
        _res("en_pullup", "R1", "10K", "%s: CHIP_PU pull-up" % app,
             power_pins=[("2", vdd)]),                         # 1
        _cap("en_delay", "C2", "1uF", "%s: CHIP_PU reset delay" % app,
             ground_pins=["2"]),                               # 2
        _cap("vdd3p3_1", "C3", "1uF", "%s: VDD3P3 decoupling" % app,
             power_pins=[("1", vdd)], ground_pins=["2"]),      # 3
        _cap("vdd3p3_2", "C4", "1uF", "%s: VDD3P3 decoupling" % app,
             power_pins=[("1", vdd)], ground_pins=["2"]),      # 4
        _cap("vdd3p3_3", "C5", "100nF", "%s: VDD3P3 decoupling" % app,
             power_pins=[("1", vdd)], ground_pins=["2"]),      # 5
        _cap("vdd3p3_4", "C6", "100nF", "%s: VDD3P3 decoupling" % app,
             power_pins=[("1", vdd)], ground_pins=["2"]),      # 6
        _cap("bulk", "C10", "10uF", "%s: 3V3 bulk" % app,
             power_pins=[("1", vdd)], ground_pins=["2"]),      # 7
        _cap("vdd_spi_1", "C13", "100nF", "%s: VDD_SPI decoupling" % app,
             ground_pins=["2"]),                               # 8
        _cap("vdd_spi_2", "C15", "1uF", "%s: VDD_SPI decoupling" % app,
             ground_pins=["2"]),                               # 9
        _res("sda_pullup", "R18", "10K", "I2C bus pull-up (SDA), 3V3 logic",
             power_pins=[("2", vdd)]),                         # 10
        _res("scl_pullup", "R20", "10K", "I2C bus pull-up (SCL), 3V3 logic",
             power_pins=[("2", vdd)]),                         # 11
    ]
    edges = [
        ("EN", [(0, "4"), (1, "1"), (2, "1")]),
        ("VDD_SPI", [(0, "29"), (8, "1"), (9, "1")]),
        ("SDA_PU", [(0, "17"), (10, "1")]),
        ("SCL_PU", [(0, "16"), (11, "1")]),
    ]
    return Realization(parts=parts, edges=edges)


# ---------------------------------------------------------------------------
# crystals (Y2 40 MHz main, Y1 32.768 kHz RTC) + load networks
# ---------------------------------------------------------------------------

def _build_xtal40(role, pools) -> Realization:
    y2 = PartProto(
        value="40MHz", kind="crystal", prefix="Y", refdes="Y2",
        terminals=[term("1", "passive", "X1", iface="osc40",
                        iface_member="provide"),
                   term("2", "ground", "GND"),
                   term("3", "passive", "X2", iface="osc40",
                        iface_member="provide"),
                   term("4", "ground", "GND")],
        ground_pins=["2", "4"])
    parts = [
        y2,                                                     # 0
        _cap("load_p", "C16", "22pF", "40MHz crystal load cap (board value)",
             ground_pins=["2"]),                                # 1
        _cap("load_n", "C19", "22pF", "40MHz crystal load cap (board value)",
             ground_pins=["2"]),                                # 2
        _res("damping", "R12",
             "TBD", "XTAL_P series damping (board: value TBD)"),  # 3
    ]
    return Realization(
        parts=parts,
        edges=[("40M_P", [(0, "1"), (1, "1"), (3, "2")]),
               ("40M_N", [(0, "3"), (2, "1")])],
        provide_ports={"osc40": [{"xp": (3, "1"), "xn": (0, "3")}]})


def _build_xtal32(role, pools) -> Realization:
    y1 = PartProto(
        value="32.768KHz", kind="crystal", prefix="Y", refdes="Y1",
        terminals=[term("1", "passive", "X1", iface="osc32",
                        iface_member="provide"),
                   term("2", "passive", "X2", iface="osc32",
                        iface_member="provide")])
    parts = [
        y1,                                                     # 0
        _cap("load_p", "C17",
             "18pF", "32.768kHz crystal load cap (board value)",
             ground_pins=["2"]),                                # 1
        _cap("load_n", "C18",
             "18pF", "32.768kHz crystal load cap (board value)",
             ground_pins=["2"]),                                # 2
    ]
    return Realization(
        parts=parts,
        edges=[("32K_P", [(0, "1"), (1, "1")]),
               ("32K_N", [(0, "2"), (2, "1")])],
        provide_ports={"osc32": [{"xp": (0, "1"), "xn": (0, "2")}]})


# ---------------------------------------------------------------------------
# BMA423 accelerometer (U6) on the I2C bus
# ---------------------------------------------------------------------------

def _build_bma423(role, pools) -> Realization:
    vdd = _vdd(role)
    attrs: Dict[str, Any] = {}
    for d in role.get("demands", []) or []:
        if "i2c_addr" in (d.get("attrs", {}) or {}):
            attrs["i2c_addr"] = d["attrs"]["i2c_addr"]
    u6 = PartProto(
        value="BMA423", kind="sensor", prefix="U", refdes="U6",
        terminals=[term("1", "ground", "SDO"),
                   term("2", "signal", "SDX", iface="i2c",
                        iface_member="sda"),
                   term("3", "power_in", "VDDIO", req_v=vdd),
                   term("4", "signal", "ASDA"),
                   term("5", "signal", "INT1"),
                   term("6", "signal", "INT2"),
                   term("7", "power_in", "VDD", req_v=vdd),
                   term("8", "ground", "GNDIO"),
                   term("9", "ground", "GND"),
                   term("10", "power_in", "CSB", req_v=vdd),
                   term("11", "signal", "ASCL"),
                   term("12", "signal", "SCX", iface="i2c",
                        iface_member="scl")],
        attrs=attrs,
        power_pins=[("3", vdd), ("7", vdd), ("10", vdd)],
        ground_pins=["1", "8", "9"],
        i2c_pins={"sda": "2", "scl": "12"})
    parts = [
        u6,                                                     # 0
        _cap("bulk", "C1", "10uF", "BMA423 supply bulk (board value)",
             power_pins=[("1", vdd)], ground_pins=["2"]),       # 1
    ]
    return Realization(
        parts=parts,
        demand_ports={"gpio#int1": [{"io": (0, "5")}],
                      "gpio#int2": [{"io": (0, "6")}]})


# ---------------------------------------------------------------------------
# button bank (SW1-SW4) + SR2HARU reset supervisor (U1)
# ---------------------------------------------------------------------------

def _sw(name: str, refdes: str, value: str) -> PartProto:
    return PartProto(
        value=value, kind="switch", prefix="SW", refdes=refdes, name=name,
        terminals=[term("1", "signal", "A", iface="gpio",
                        iface_member="require"),
                   term("2", "ground", "B")],
        ground_pins=["2"])


def _build_buttons(role, pools) -> Realization:
    vdd = _vdd(role)
    u1 = PartProto(
        value="SR2HARU", kind="supervisor", prefix="U", refdes="U1",
        name="supervisor",
        terminals=[term("1", "ground", "VSS"),
                   term("2", "signal", "~SR1"),
                   term("3", "signal", "~RST", iface="esp_en",
                        iface_member="require"),
                   term("4", "passive", "NC"),
                   term("5", "signal", "~SR0"),
                   term("6", "power_in", "VCC", req_v=vdd)],
        power_pins=[("6", vdd)], ground_pins=["1"])
    tp3 = PartProto(
        value="BOOT", kind="test_point", prefix="TP", refdes="TP3",
        name="tap_boot",
        terminals=[term("1", "passive", "BOOT")])
    pull = "button pull-up to 3V3 (board value)"
    parts = [
        _sw("btn2", "SW1", "BTN2"),                                     # 0
        _sw("btn1", "SW2", "BTN1"),                                     # 1
        _sw("btn3", "SW3", "BTN3"),                                     # 2
        _sw("btn4", "SW4", "BTN4"),                                     # 3
        u1,                                                     # 4
        tp3,                                                    # 5
        _res("btn1_pullup", "R4",
             "100K", pull, power_pins=[("2", vdd)]),  # 6
        _res("btn2_pullup", "R7",
             "100K", pull, power_pins=[("2", vdd)]),  # 7
        _res("btn3_pullup", "R10",
             "100K", pull, power_pins=[("2", vdd)]),  # 8
        _res("btn4_pullup", "R11",
             "100K", pull, power_pins=[("2", vdd)]),  # 9
    ]
    edges = [
        ("BTN1", [(1, "1"), (6, "1")]),
        ("BTN2", [(0, "1"), (7, "1"), (4, "2")]),
        ("BTN3", [(2, "1"), (8, "1"), (4, "5"), (5, "1")]),
        ("BTN4", [(3, "1"), (9, "1")]),
    ]
    return Realization(
        parts=parts, edges=edges,
        demand_ports={"gpio#btn1": [{"io": (1, "1")}],
                      "gpio#btn2": [{"io": (0, "1")}],
                      "gpio#btn3": [{"io": (2, "1")}],
                      "gpio#btn4": [{"io": (3, "1")}],
                      "esp_en": [{"en": (4, "3")}]})


# ---------------------------------------------------------------------------
# e-paper display: FPC-24 panel connector (J3) + gate-drive boost supply
# ---------------------------------------------------------------------------

def _build_epaper(role, pools) -> Realization:
    vdd = _vdd(role)
    j3_terms = []
    for pad in range(1, 25):
        p = str(pad)
        if p in ("8", "17"):
            j3_terms.append(term(p, "ground", "GND"))
        elif p in ("15", "16"):
            j3_terms.append(term(p, "power_in", "VDD" if p == "16"
                                 else "VDDIO", req_v=vdd))
        elif p == "9":
            j3_terms.append(term(p, "signal", "BUSY", iface="gpio",
                                 iface_member="require"))
        elif p == "10":
            j3_terms.append(term(p, "signal", "RES#", iface="gpio",
                                 iface_member="require"))
        elif p == "11":
            j3_terms.append(term(p, "signal", "D/C#", iface="gpio",
                                 iface_member="require"))
        elif p == "12":
            j3_terms.append(term(p, "signal", "CS#", iface="gpio",
                                 iface_member="require"))
        elif p == "13":
            j3_terms.append(term(p, "signal", "SCLK", iface="gpio",
                                 iface_member="require"))
        elif p == "14":
            j3_terms.append(term(p, "signal", "SDIN", iface="gpio",
                                 iface_member="require"))
        else:
            j3_terms.append(term(p, "passive", "Pin_%s" % p))
    j3 = PartProto(
        value="FPC24(0.5MM)", kind="connector", prefix="J", refdes="J3",
        terminals=j3_terms,
        power_pins=[("15", vdd), ("16", vdd)],
        ground_pins=["8", "17"])

    boost = "e-paper gate-drive boost (panel reference design)"
    parts = [
        j3,                                                             # 0
        PartProto(value="AO3400A", kind="mosfet", prefix="Q",
                  refdes="Q3", name="boost_fet", generated=True,
                  derived="%s: switch FET" % boost,
                  terminals=[term("1", "signal", "G"),
                             term("2", "passive", "S"),
                             term("3", "passive", "D")]),               # 1
        _passive("boost_inductor", "L2",
                 "47uH 0.5A", "inductor", "%s: boost inductor"
                 % boost, "L"),                                         # 2
        _diode("prevgl_diode", "D3",
               "MBR0530", "%s: PREVGL rectifier" % boost),  # 3
        _diode("clamp_diode", "D4",
               "MBR0530", "%s: negative-rail clamp" % boost,
               ground_pins=["1"]),                                      # 4
        _diode("prevgh_diode", "D5",
               "MBR0530", "%s: PREVGH rectifier" % boost),  # 5
        _cap("boost_in", "C20", "4.7uF/50V", "%s: input bulk" % boost,
             power_pins=[("1", vdd)], ground_pins=["2"]),               # 6
        _cap("flying_cap", "C21",
             "4.7uF/50V", "%s: flying cap" % boost),  # 7
        _cap("prevgh_cap", "C22", "1uF/50V", "%s: PREVGH reservoir" % boost,
             ground_pins=["2"]),                                        # 8
        _cap("panel_5", "C23", "1uF/50V", "panel VCOM/driver cap (pin 5)",
             ground_pins=["2"]),                                        # 9
        _cap("panel_18", "C24", "1uF/50V", "panel driver cap (pin 18)",
             ground_pins=["2"]),                                        # 10
        _cap("panel_20", "C25", "1uF/50V", "panel driver cap (pin 20)",
             ground_pins=["2"]),                                        # 11
        _cap("panel_22", "C26", "1uF/50V", "panel driver cap (pin 22)",
             ground_pins=["2"]),                                        # 12
        _cap("panel_24", "C27", "1uF/50V", "panel driver cap (pin 24)",
             ground_pins=["2"]),                                        # 13
        _cap("panel_supply", "C28", "1uF/50V", "panel supply decoupling",
             power_pins=[("1", vdd)], ground_pins=["2"]),               # 14
        _cap("prevgl_cap", "C29", "1uF/50V", "%s: PREVGL reservoir" % boost,
             ground_pins=["1"]),                                        # 15
        _res("gate_bleed", "R16", "1M", "%s: GDR bleed" % boost,
             ground_pins=["2"]),                                        # 16
        _res("current_sense", "R17", "2.2", "%s: RESE current sense" % boost,
             ground_pins=["1"]),                                        # 17
        _res("res_pullup", "R19", "100K", "panel RES# pull-up (board value)",
             power_pins=[("1", vdd)]),                                  # 18
    ]
    edges = [
        ("GDR", [(1, "1"), (16, "1"), (0, "2")]),
        ("RESE", [(1, "2"), (17, "2"), (0, "3")]),
        ("BOOST_SW", [(1, "3"), (2, "1"), (5, "2"), (7, "2")]),
        ("PREVGH", [(5, "1"), (0, "21"), (8, "1")]),
        ("FLY", [(4, "2"), (7, "1"), (3, "1")]),
        ("PREVGL", [(3, "2"), (0, "23"), (15, "2")]),
        ("PANEL_5", [(0, "5"), (9, "1")]),
        ("PANEL_18", [(0, "18"), (10, "1")]),
        ("PANEL_20", [(0, "20"), (11, "1")]),
        ("PANEL_22", [(0, "22"), (12, "1")]),
        ("PANEL_24", [(0, "24"), (13, "1")]),
        ("RES_PU", [(0, "10"), (18, "2")]),
    ]
    # the boost inductor feeds from the 3V3 rail
    parts[2].power_pins = [("2", vdd)]
    return Realization(
        parts=parts, edges=edges,
        demand_ports={"gpio#busy": [{"io": (0, "9")}],
                      "gpio#res": [{"io": (0, "10")}],
                      "gpio#dc": [{"io": (0, "11")}],
                      "gpio#cs": [{"io": (0, "12")}],
                      "gpio#sck": [{"io": (0, "13")}],
                      "gpio#mosi": [{"io": (0, "14")}]})


# ---------------------------------------------------------------------------
# vibration motor (M1) + low-side driver
# ---------------------------------------------------------------------------

def _build_motor(role, pools) -> Realization:
    vdd = _vdd(role)
    m1 = PartProto(
        value="Vibration_Motor", kind="motor", prefix="M", refdes="M1",
        terminals=[term("1", "power_in", "+", req_v=vdd),
                   term("2", "passive", "-")],
        power_pins=[("1", vdd)])
    drv = "low-side NPN motor driver (board reference design)"
    parts = [
        m1,                                                     # 0
        PartProto(value="S8050", kind="transistor", prefix="Q",
                  refdes="Q2", name="switch", generated=True,
                  derived="%s: switch" % drv,
                  terminals=[term("1", "signal", "B"),
                             term("2", "ground", "E"),
                             term("3", "passive", "C")],
                  ground_pins=["2"]),                           # 1
        _res("base", "R13", "1K", "%s: base resistor" % drv,
             terminals=[term("1", "passive"),
                        term("2", "signal", "VIB_PWM", iface="gpio",
                             iface_member="require")]),         # 2
        _diode("flyback", "D2", "1N4001", "%s: flyback clamp" % drv,
               power_pins=[("1", vdd)]),                        # 3
        _cap("snubber", "C14", "100nF", "%s: motor snubber" % drv,
             power_pins=[("1", vdd)]),                          # 4
    ]
    edges = [
        ("VIB_B", [(2, "1"), (1, "1")]),
        ("VIB_SW", [(0, "2"), (1, "3"), (4, "2"), (3, "2")]),
    ]
    return Realization(
        parts=parts, edges=edges,
        demand_ports={"gpio#pwm": [{"io": (2, "2")}]})


# ---------------------------------------------------------------------------
# USB port (J2 + USBLC6 protection + VBUS detect divider)
# ---------------------------------------------------------------------------

def _build_usb(role, pools) -> Realization:
    vin = 5.0
    j2 = PartProto(
        value="Micro USB", kind="connector", prefix="J", refdes="J2",
        terminals=[term("1", "power_out", "VBUS", prov_v=vin),
                   term("2", "passive", "D-"),
                   term("3", "passive", "D+"),
                   term("4", "passive", "ID"),
                   term("5", "ground", "GND"),
                   term("6", "passive", "Shield")],
        rail_pins=[("1", vin, "VBUS")],
        ground_pins=["5"])
    u5 = PartProto(
        value="USBLC6-2P6", kind="usb_protection", prefix="U", refdes="U5",
        name="esd",
        terminals=[term("1", "signal", "I/O1", iface="usb",
                        iface_member="require"),
                   term("2", "ground", "GND"),
                   term("3", "signal", "I/O2", iface="usb",
                        iface_member="require"),
                   term("4", "passive", "I/O2"),
                   term("5", "power_in", "VBUS", req_v=vin),
                   term("6", "passive", "I/O1")],
        power_pins=[("5", vin)], ground_pins=["2"])
    det = "VBUS-detect divider 51K/100K (board values)"
    parts = [
        j2,                                                     # 0
        u5,                                                     # 1
        _cap("vbus_decouple", "C12", "100nF", "VBUS decoupling (board value)",
             power_pins=[("1", vin)], ground_pins=["2"]),       # 2
        _res("vbus_bleed", "R2", "100K", "VBUS bleed (board value)",
             power_pins=[("1", vin)], ground_pins=["2"]),       # 3
        _res("detect_top", "R14",
             "51K", det, power_pins=[("1", vin)]),  # 4
        _res("detect_low", "R15",
             "100K", det, ground_pins=["2"]),  # 5
    ]
    edges = [
        ("DN", [(0, "2"), (1, "4")]),
        ("DP", [(0, "3"), (1, "6")]),
        ("USB_DET", [(4, "2"), (5, "1")]),
    ]
    return Realization(
        parts=parts, edges=edges,
        demand_ports={"usb": [{"dp": (1, "1"), "dm": (1, "3")}],
                      "gpio#det": [{"io": (4, "2")}]})


# ---------------------------------------------------------------------------
# LiPo charger (TP4054, U3)
# ---------------------------------------------------------------------------

def _build_charger(role, pools) -> Realization:
    vin, vbat = 5.0, 3.7
    for d in role.get("demands", []) or []:
        if d["iface"] == "power" and d.get("volts") is not None:
            vin = float(d["volts"])
    for c in role.get("capabilities", []) or []:
        if c["iface"] == "power" and c.get("volts") is not None:
            vbat = float(c["volts"])
    u3 = PartProto(
        value="TP4054", kind="charger", prefix="U", refdes="U3",
        terminals=[term("1", "signal", "STAT"),
                   term("2", "ground", "VSS"),
                   term("3", "power_out", "VBAT", prov_v=vbat),
                   term("4", "power_in", "VDD", req_v=vin),
                   term("5", "passive", "PROG")],
        power_pins=[("4", vin)],
        rail_pins=[("3", vbat, "+BATT")],
        ground_pins=["2"])
    app = "TP4054 application circuit"
    parts = [
        u3,                                                     # 0
        _res("prog", "R3", "10K", "%s: PROG charge-current set" % app,
             ground_pins=["1"]),                                # 1
        _res("stat_top", "R5", "51K", "%s: STAT level divider (to VBUS)" % app,
             power_pins=[("1", vin)]),                          # 2
        _res("stat_series", "R6",
             "100K", "%s: STAT level divider (series)" % app,
             terminals=[term("1", "signal", "STAT", iface="gpio",
                             iface_member="require"),
                        term("2", "passive")]),                 # 3
    ]
    edges = [
        ("STAT", [(2, "2"), (3, "1")]),
        ("U3_STAT", [(0, "1"), (3, "2")]),
        ("PROG", [(0, "5"), (1, "2")]),
    ]
    return Realization(
        parts=parts, edges=edges,
        demand_ports={"gpio#stat": [{"io": (3, "1")}]})


# ---------------------------------------------------------------------------
# battery connector, power path + 3V3 LDO
# ---------------------------------------------------------------------------

def _build_battery(role, pools) -> Realization:
    vbat = 3.7
    for c in role.get("capabilities", []) or []:
        if c["iface"] == "power" and c.get("volts") is not None:
            vbat = float(c["volts"])
    j1 = PartProto(
        value="Battery", kind="connector", prefix="J", refdes="J1",
        terminals=[term("1", "power_out", "BAT+", prov_v=vbat),
                   term("2", "ground", "BAT-"),
                   term("3", "passive", "MP"),
                   term("4", "passive", "MP")],
        rail_pins=[("1", vbat, "+BATT")],
        ground_pins=["2"])
    return Realization(parts=[j1])


def _build_pmu(role, pools) -> Realization:
    vin, vbat, vout = 5.0, 3.7, 3.3
    for c in role.get("capabilities", []) or []:
        if c["iface"] == "power" and c.get("volts") is not None:
            vout = float(c["volts"])
    q1 = PartProto(
        value="CJ2301", kind="mosfet", prefix="Q", refdes="Q1",
        name="path_fet",
        terminals=[term("1", "signal", "G"),
                   term("2", "passive", "S"),
                   term("3", "power_in", "D", req_v=vbat)],
        power_pins=[("1", vin), ("3", vbat)])
    d1 = PartProto(
        value="MBR0530", kind="diode", prefix="D", refdes="D1",
        name="vbus_diode",
        terminals=[term("1", "passive", "K"),
                   term("2", "power_in", "A", req_v=vin)],
        power_pins=[("2", vin)])
    u2 = PartProto(
        value="RT908033", kind="ldo", prefix="U", refdes="U2", name="ldo",
        terminals=[term("1", "power_in", "VIN"),
                   term("2", "ground", "GND"),
                   term("3", "signal", "EN"),
                   term("4", "passive", "NC"),
                   term("5", "power_out", "VOUT", prov_v=vout)],
        rail_pins=[("5", vout, "+3V3")],
        ground_pins=["2"])
    return Realization(
        parts=[q1, d1, u2],
        edges=[("VSYS", [(0, "2"), (2, "1"), (2, "3"), (1, "1")])])


# ---------------------------------------------------------------------------
# battery-voltage sense divider (all application circuit, no primary part)
# ---------------------------------------------------------------------------

def _build_vsense(role, pools) -> Realization:
    vbat = _vdd(role, default=3.7)
    div = "battery ADC sense divider 100K/360K + filter (board values)"
    parts = [
        _res("top", "R8", "100K", div, power_pins=[("1", vbat)]),      # 0
        _res("low", "R9", "360K", div,
             terminals=[term("1", "signal", "ADC", iface="gpio",
                             iface_member="require"),
                        term("2", "ground")],
             ground_pins=["2"]),                                # 1
        _cap("filter", "C11", "100nF", "%s: filter" % div,
             ground_pins=["2"]),                                # 2
    ]
    return Realization(
        parts=parts,
        edges=[("ADC", [(0, "2"), (1, "1"), (2, "1")])],
        demand_ports={"gpio#tap": [{"io": (0, "2")}]})


# ---------------------------------------------------------------------------
# 2.4 GHz chip antenna + matching network
# ---------------------------------------------------------------------------

def _build_antenna(role, pools) -> Realization:
    ae1 = PartProto(
        value="Antenna_Chip", kind="antenna", prefix="AE", refdes="AE1",
        terminals=[term("1", "passive", "FEED"),
                   term("2", "ground", "GND")],
        ground_pins=["2"])
    match = "RF pi matching network (board: values TBD)"
    parts = [
        ae1,                                                    # 0
        _passive("match_series", "L1", "TBD", "inductor", match, "L",
                 terminals=[term("1", "passive"),
                            term("2", "passive", "LNA_IN", iface="rf",
                                 iface_member="require")]),     # 1
        _cap("match_antenna", "C7",
             "TBD", match, ground_pins=["2"]),  # 2
        _cap("match_chip", "C9",
             "TBD", match, ground_pins=["2"]),  # 3
    ]
    return Realization(
        parts=parts,
        edges=[("ANT_FEED", [(1, "1"), (0, "1"), (2, "1")]),
               ("LNA", [(1, "2"), (3, "1")])],
        demand_ports={"rf": [{"rf": (1, "2")}]})


# ---------------------------------------------------------------------------
# debug testpoints (real BOM items: TX/RX/3V3/GND/SCL/SDA taps)
# ---------------------------------------------------------------------------

def _tp(name: str, refdes: str, label: str, **kw) -> PartProto:
    return PartProto(
        value=label, kind="test_point", prefix="TP", refdes=refdes, name=name,
        terminals=kw.pop("terminals", [term("1", "passive", label)]), **kw)


def _build_debug(role, pools) -> Realization:
    vdd = _vdd(role)
    parts = [
        _tp("tx", "TP1", "TX",
            terminals=[term("1", "signal", "TX", iface="prog_uart",
                            iface_member="require")]),          # 0
        _tp("rx", "TP2", "RX",
            terminals=[term("1", "signal", "RX", iface="prog_uart",
                            iface_member="require")]),          # 1
        _tp("v33", "TP4", "3V3",
            terminals=[term("1", "power_in", "3V3", req_v=vdd)],
            power_pins=[("1", vdd)]),                           # 2
        _tp("gnd", "TP5", "GND",
            terminals=[term("1", "ground", "GND")],
            ground_pins=["1"]),                                 # 3
        _tp("scl", "TP6", "SCL",
            terminals=[term("1", "signal", "SCL", iface="i2c",
                            iface_member="scl")],
            i2c_pins={"scl": "1"}),                             # 4
        _tp("sda", "TP7", "SDA",
            terminals=[term("1", "signal", "SDA", iface="i2c",
                            iface_member="sda")],
            i2c_pins={"sda": "1"}),                             # 5
    ]
    return Realization(
        parts=parts,
        demand_ports={"prog_uart": [{"tx": (0, "1"), "rx": (1, "1")}]})


# ---------------------------------------------------------------------------
# declaration = registration
# ---------------------------------------------------------------------------

register_builder("esp32s3_module", _build_esp32s3)
register_builder("xtal_40m", _build_xtal40)
register_builder("xtal_32k", _build_xtal32)
register_builder("bma423_accel", _build_bma423)
register_builder("watchy_buttons", _build_buttons)
register_builder("epaper_spi_display", _build_epaper)
register_builder("vibra_motor", _build_motor)
register_builder("usb_port", _build_usb)
register_builder("lipo_charger", _build_charger)
register_builder("lipo_battery", _build_battery)
register_builder("watchy_pmu", _build_pmu)
register_builder("vbat_sense", _build_vsense)
register_builder("chip_antenna", _build_antenna)
register_builder("debug_taps", _build_debug)

__all__ = ["GPIO_UNIT"]
