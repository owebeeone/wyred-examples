"""Libre Solar MPPT 2420 HC part vocabulary — the M4 flagship library.

Kind-keyed builders for the real parts of the Libre Solar MPPT 2420 HC
24 V / 20 A solar charge controller (third-party/libre-solar-mppt-2420-hc,
upstream b1c11fe / v0.2.3), registered on import (law 1). Each builder
returns a ``Realization``: the role's primary part(s) plus its GENERATED
application circuit (gate networks, snubber, bootstrap, dividers, filters,
decoupling, testpoints), with terminal-accurate structured fields — pad
numbers as terminal names, datasheet labels as free-form ``function`` text,
electrical meaning ONLY in role/req_v/prov_v/iface fields per
EMIT_CONTRACT.

Identity + pad tables are BACK-ANNOTATION (the confessed M3 channel): every
proto carries the real board's refdes, and the pad->net topology was derived
from the LVS golden (``pcb_extract`` on kicad/mppt-2420-hc.kicad_pcb) plus
the legacy EESchema sheets read as text — the schematic hierarchy is not
headlessly netlistable, so the PCB extraction is the board's one machine
denotation and this library aligns with it node-for-node. Values follow the
PCB value fields (the golden) on EVERY part; the one genuine PCB-vs-BOM
disagreement is C1/C2 (board fields 390µF vs BOM+schematic 560µF), which is
confessed in the two parts' own ``derived`` strings and in
rl/ga019/mppt-encoding-notes.md, never silently reconciled. (R16/R25 carry
the board's 10k/1k — PCB field, schematic and BOM CSV all agree there; an
earlier draft of this library shipped invented 1k/2.2k values for them and
misattributed the mismatch to the board. Caught by the M4 review, fixed,
and recorded in the encoding notes.)

The MCU (STM32G431, LQFP-48) exposes its firmware-assignable functions as
three declared pools — 5 ADC inputs, 4 plain GPIOs, 3 single PWM channels —
plus dedicated bundled interfaces (complementary TIM1 pair, CAN, SPI1/2,
USART1/2, I2C1, SWD, DAC, COMP): WHICH unit serves which demand is the
allocation record, the firmware-facing pin-map the lock machinery governs.
``ADC_UNIT`` / ``GPIO_UNIT`` / ``PWM_UNIT`` map datasheet channel names to
pool unit indexes so layer-2 refinements pin in datasheet vocabulary.

Pure Python 3 stdlib. No harness imports.
"""

from __future__ import annotations

from typing import Any, Dict, List

from wyred.parts import (PartProto, Realization, register_builder, term)

# design nominals (the board: 60 V MPPT input, 24 V battery bus, 12 V gate
# drive, 3.3 V logic)
HV = 60.0
VBAT = 24.0
V12 = 12.0
V33 = 3.3


# ---------------------------------------------------------------------------
# proto helpers (values are the BOARD's PCB value fields)
# ---------------------------------------------------------------------------

def _passive(name: str, refdes: str, value: str, kind: str, derived: str,
             prefix: str, terminals=None, **kw) -> PartProto:
    p = PartProto(
        value=value, kind=kind, prefix=prefix, refdes=refdes,
        name=name, generated=True,
        derived=derived,
        terminals=terminals or [term("1", "passive"), term("2", "passive")])
    for k, v in kw.items():
        setattr(p, k, v)
    return p


def _res(name: str, refdes: str, value: str, derived: str, **kw) -> PartProto:
    return _passive(name, refdes, value, "resistor", derived, "R", **kw)


def _cap(name: str, refdes: str, value: str, derived: str, **kw) -> PartProto:
    return _passive(name, refdes, value, "capacitor", derived, "C", **kw)


def _diode(name: str, refdes: str, value: str, derived: str, **kw) -> PartProto:
    return _passive(name, refdes, value, "diode", derived, "D",
                    terminals=kw.pop("terminals", None) or
                    [term("1", "passive", "K"), term("2", "passive", "A")],
                    **kw)


def _npn(name: str, refdes: str, derived: str, **kw) -> PartProto:
    return _passive(name, refdes, "BC846B", "transistor", derived, "T",
                    terminals=kw.pop("terminals", None) or
                    [term("1", "signal", "B"), term("2", "passive", "E"),
                     term("3", "passive", "C")],
                    **kw)


def _tp(name: str, refdes: str, label: str) -> PartProto:
    return _passive(name, refdes, "1.5mm", "test_point",
                    "board testpoint: %s" % label, "TP",
                    terminals=[term("1", "passive", label)])


def _zener(name: str, refdes: str, value: str, derived: str, **kw) -> PartProto:
    """SOT-23 zener (3 pads, pad 3 NC on the board) — AUTHORED: a clamp
    voltage is a deliberate design decision, and the NC pad may dangle only
    on an authored part."""
    p = PartProto(
        value=value, kind="diode", prefix="D", refdes=refdes, name=name,
        terminals=[term("1", "passive", "K"), term("2", "passive", "A"),
                   term("3", "passive", "NC")])
    for k, v in kw.items():
        setattr(p, k, v)
    return p


def _vdd(role: Dict[str, Any], default: float = V33) -> float:
    for d in role.get("demands", []) or []:
        if d["iface"] == "power" and d.get("volts") is not None:
            return float(d["volts"])
    return default


# ---------------------------------------------------------------------------
# solar input port (J1 + varistor + RF cap), battery port (J2 + fuse holder),
# load output port (J3), peripheral-power port (J6)
# ---------------------------------------------------------------------------

def _build_solar(role, pools) -> Realization:
    j1 = PartProto(
        value="MKDS 5/ 2-9,5", kind="connector", prefix="J", refdes="J1",
        terminals=[term("1", "power_out", "SOLAR+", prov_v=HV),
                   term("2", "passive", "SOLAR-", iface="hv_return",
                        iface_member="provide")],
        rail_pins=[("1", HV, "HV")])
    parts = [
        j1,                                                       # 0
        _passive("varistor", "RV2", "82V", "varistor",
                 "solar-input surge varistor (board value)", "RV"),   # 1
        _cap("rf_bypass", "C17", "10nF", "solar-input RF bypass across the "
             "terminals (board value)"),                          # 2
        _tp("tap_return", "TP5",
            "HV-"),  # 3
        _tp("tap_hv", "TP7", "HV+"),                                        # 4
    ]
    return Realization(
        parts=parts,
        edges=[("HV_BUS", [(0, "1"), (1, "1"), (2, "1"), (4, "1")]),
               ("HV_RET", [(0, "2"), (1, "2"), (2, "2"), (3, "1")])],
        provide_ports={"hv_return": [{"ret": (0, "2")}]})


def _build_battery(role, pools) -> Realization:
    j2 = PartProto(
        value="MKDS 5/ 2-9,5", kind="connector", prefix="J", refdes="J2",
        terminals=[term("1", "power_out", "BAT+", prov_v=VBAT),
                   term("2", "ground", "BAT-")],
        ground_pins=["2"])
    xf1 = PartProto(
        value="Fuse_Holder", kind="fuse_holder", prefix="XF", refdes="XF1",
        name="fuse_holder",
        terminals=[term("1", "power_out", "OUT", prov_v=VBAT),
                   term("2", "passive", "IN")],
        rail_pins=[("1", VBAT, "VBUS")])
    parts = [
        j2,                                                       # 0
        xf1,                                                      # 1
        _cap("rf_bypass", "C8",
             "10nF", "battery-terminal RF bypass (board value)",
             ground_pins=["2"]),                                  # 2
    ]
    return Realization(
        parts=parts,
        edges=[("BAT_P", [(0, "1"), (1, "2"), (2, "1")])])


def _build_load_out(role, pools) -> Realization:
    j3 = PartProto(
        value="MKDS 5/ 2-9,5", kind="connector", prefix="J", refdes="J3",
        terminals=[term("1", "signal", "LOAD+", iface="load_out",
                        iface_member="require"),
                   term("2", "ground", "LOAD-")],
        ground_pins=["2"])
    return Realization(
        parts=[j3],
        demand_ports={"load_out": [{"out": (0, "1")}]})


def _build_pwr_info(role, pools) -> Realization:
    j6 = PartProto(
        value="JST PH", kind="connector", prefix="J", refdes="J6",
        terminals=[term("1", "signal", "PWR_INFO", iface="gpio",
                        iface_member="require"),
                   term("2", "ground", "GND"),
                   term("3", "signal", "MEAS_LV+", iface="meas_lv",
                        iface_member="require")],
        ground_pins=["2"])
    return Realization(
        parts=[j6],
        demand_ports={"gpio#flag": [{"io": (0, "1")}],
                      "meas_lv": [{"out": (0, "3")}]})


# ---------------------------------------------------------------------------
# the synchronous-buck power stage (the #8 half-bridge lineage, generalized:
# the board's driver is ONE dual-channel LM5107, so the leg pair realizes as
# a single multi-part role instead of two per-leg driver bindings)
# ---------------------------------------------------------------------------

def _build_dcdc(role, pools) -> Realization:
    u1 = PartProto(
        value="LM5107", kind="gate_driver", prefix="U", refdes="U1",
        terminals=[term("1", "power_in", "VDD", req_v=V12),
                   term("2", "signal", "HI", iface="pwm_pair",
                        iface_member="require"),
                   term("3", "signal", "LI", iface="pwm_pair",
                        iface_member="require"),
                   term("4", "ground", "VSS"),
                   term("5", "signal", "LO"),
                   term("6", "passive", "HS"),
                   term("7", "signal", "HO"),
                   term("8", "passive", "HB")],
        power_pins=[("1", V12)], ground_pins=["4"])

    def fet(name: str, refdes: str, d_role="passive", d_req=None, s_role="passive",
            gnd_pins=None, iface=None) -> PartProto:
        return PartProto(
            value="IPA045N10N3G", kind="mosfet", prefix="Q", refdes=refdes,
            name=name,
            terminals=[term("1", "signal", "G"),
                       term("2", d_role, "D", req_v=d_req,
                            iface=iface,
                            iface_member="require" if iface else None),
                       term("3", s_role, "S"),
                       term("4", "passive", "TAB")],
            power_pins=[("2", d_req)] if d_req else [],
            ground_pins=gnd_pins or [])

    q1 = fet("hs_fet", "Q1", d_role="power_in", d_req=HV)          # HS switch
    q2 = fet("ls_fet", "Q2", gnd_pins=["3"], s_role="ground")      # LS switch
    q3 = fet("return_fet", "Q3", gnd_pins=["3"], s_role="ground",      # reverse-polarity
             iface="hv_return")                          # return switch
    l1 = PartProto(
        value="53µH", kind="inductor", prefix="L", refdes="L1",
        name="inductor",
        terminals=[term("1", "passive", "SW"), term("2", "passive", "OUT")])
    r6 = PartProto(
        value="2m", kind="resistor", prefix="R", refdes="R6", name="shunt",
        terminals=[term("1", "power_in", "VBUS", req_v=VBAT),
                   term("2", "passive", "SHUNT")],
        power_pins=[("1", VBAT)])
    u3 = PartProto(
        value="INA186", kind="current_sense", prefix="U", refdes="U3",
        name="sense_amp",
        terminals=[term("1", "signal", "REF", iface="dac",
                        iface_member="require"),
                   term("2", "ground", "GND"),
                   term("3", "power_in", "VS", req_v=V33),
                   term("4", "passive", "IN+"),
                   term("5", "passive", "IN-"),
                   term("6", "signal", "OUT")],
        power_pins=[("3", V33)], ground_pins=["2"])

    drv = "LM5107 half-bridge gate-drive network (datasheet application)"
    snub = "switch-node RC snubber (board values)"
    sense = "inductor-side shunt sense, INA186 application (board values)"
    parts = [
        u1,                                                       # 0
        q1,                                                       # 1
        q2,                                                       # 2
        q3,                                                       # 3
        l1,                                                       # 4
        r6,                                                       # 5
        u3,                                                       # 6
        _res("hs_gate", "R1",
             "3R3", "%s: HS gate resistor" % drv),  # 7
        _res("ls_gate", "R2",
             "3R3", "%s: LS gate resistor" % drv),  # 8
        _res("boot_feed", "R3", "3R3", "%s: bootstrap feed" % drv,
             power_pins=[("2", V12)]),                            # 9
        _res("boot_series", "R5",
             "3R3", "%s: bootstrap series" % drv),  # 10
        _diode("boot_diode", "D16",
               "1N4148", "%s: bootstrap diode" % drv),  # 11
        _cap("boot_cap", "C10",
             "100nF", "%s: bootstrap cap" % drv),  # 12
        _diode("hs_speedup", "D14",
               "SS14FL", "%s: HS gate speed-up" % drv),  # 13
        _diode("ls_speedup", "D15",
               "SS14FL", "%s: LS gate speed-up" % drv),  # 14
        _diode("return_charge", "D7",
               "SS14FL", "reverse-protection gate charge "
               "from the LS drive (board topology)"),             # 15
        _res("return_bleed", "R56", "1M", "reverse-protection gate bleed",
             ground_pins=["2"]),                                  # 16
        _cap("snub_cap", "C6",
             "2.2nF", snub),  # 17
        _res("snub_1", "R4",
             "4R7", snub, ground_pins=["1"]),  # 18
        _res("snub_2", "R12",
             "4R7", snub, ground_pins=["1"]),  # 19
        _cap("hv_bulk_1", "C1",
             "390µF", "HV input bulk (board value; BOM says "
             "560µF — confessed discrepancy)",
             power_pins=[("1", HV)], ground_pins=["2"]),          # 20
        _cap("hv_bulk_2", "C2",
             "390µF", "HV input bulk (board value; BOM says "
             "560µF — confessed discrepancy)",
             power_pins=[("1", HV)], ground_pins=["2"]),          # 21
        _cap("hv_ceramic_1", "C3", "1µF", "HV input ceramic",
             power_pins=[("1", HV)], ground_pins=["2"]),          # 22
        _cap("hv_ceramic_2", "C4", "100nF", "HV input ceramic",
             power_pins=[("1", HV)], ground_pins=["2"]),          # 23
        _cap("bat_bulk_1", "C5", "680µF", "battery-side bulk",
             power_pins=[("1", VBAT)], ground_pins=["2"]),        # 24
        _cap("bat_bulk_2", "C27", "680µF", "battery-side bulk",
             power_pins=[("1", VBAT)], ground_pins=["2"]),        # 25
        _cap("film_vbus", "C44", "0.22µF", "%s: film cap, VBUS side" % sense,
             power_pins=[("2", VBAT)], ground_pins=["1"]),        # 26
        _cap("film_inductor", "C42",
             "0.22µF", "%s: film cap, inductor side" % sense,
             ground_pins=["2"]),                                  # 27
        _res("sense_p", "R8",
             "10R", "%s: IN+ filter" % sense),  # 28
        _res("sense_n", "R9", "10R", "%s: IN- filter" % sense,
             power_pins=[("1", VBAT)]),                           # 29
        _cap("sense_filter", "C11",
             "1nF", "%s: differential filter" % sense),  # 30
        _res("i_adc_series", "R10", "1k", "%s: ADC series" % sense,
             terminals=[term("1", "passive"),
                        term("2", "signal", "I_DCDC", iface="adc",
                             iface_member="require")]),           # 31
        _cap("i_adc_filter", "C15", "1nF", "%s: ADC filter" % sense,
             ground_pins=["2"]),                                  # 32
        _res("v_hv_top", "R13", "100k", "HV voltage divider 100k/2.2k (board "
             "values)", power_pins=[("1", HV)],
             terminals=[term("1", "passive"),
                        term("2", "signal", "V_DCDC_H", iface="adc",
                             iface_member="require")]),           # 33
        _res("v_hv_low", "R14", "2.2k", "HV voltage divider 100k/2.2k",
             ground_pins=["2"]),                                  # 34
        _cap("v_hv_filter", "C14", "10nF", "HV divider filter",
             ground_pins=["2"]),                                  # 35
        _res("v_lv_top", "R17", "100k", "battery voltage divider 100k/5.6k "
             "(board values)", power_pins=[("1", VBAT)],
             terminals=[term("1", "passive"),
                        term("2", "signal", "V_DCDC_L", iface="adc",
                             iface_member="require")]),           # 36
        _res("v_lv_low", "R18", "5.6k", "battery voltage divider 100k/5.6k",
             ground_pins=["2"]),                                  # 37
        _cap("v_lv_filter", "C16", "10nF", "battery divider filter",
             ground_pins=["2"]),                                  # 38
        _cap("sense_decouple", "C13", "100nF", "INA186 supply decoupling",
             power_pins=[("1", V33)], ground_pins=["2"]),         # 39
        _tp("tap_i", "TP1", "I_DCDC"),                                     # 40
        _tp("tap_v_hv", "TP3",
            "V_DCDC_H"),  # 41
        _tp("tap_v_lv", "TP6",
            "V_DCDC_L"),  # 42
        _tp("tap_vbus", "TP8",
            "VBUS"),  # 43
        _tp("tap_pwm_hs", "TP21",
            "PWM_HS"),  # 44
        _tp("tap_pwm_ls", "TP22",
            "PWM_LS"),  # 45
    ]
    edges = [
        ("HS_DRV", [(0, "7"), (7, "2"), (13, "1")]),
        ("HS_GATE", [(1, "1"), (7, "1"), (13, "2")]),
        ("LS_DRV", [(0, "5"), (8, "2"), (14, "1"), (15, "2")]),
        ("LS_GATE", [(2, "1"), (8, "1"), (14, "2")]),
        ("Q3_GATE", [(3, "1"), (15, "1"), (16, "1")]),
        ("SW_NODE", [(0, "6"), (1, "3"), (2, "2"), (4, "1"),
                     (12, "2"), (17, "1")]),
        ("SNUB", [(17, "2"), (18, "2"), (19, "2")]),
        ("BOOT_D", [(9, "1"), (11, "2")]),
        ("BOOT", [(0, "8"), (10, "1"), (11, "1")]),
        ("BOOT_C", [(10, "2"), (12, "1")]),
        ("SHUNT_P", [(4, "2"), (5, "2"), (27, "1"), (28, "1")]),
        ("SENSE_P", [(28, "2"), (30, "1"), (6, "4")]),
        ("SENSE_N", [(29, "2"), (30, "2"), (6, "5")]),
        ("I_OUT", [(6, "6"), (31, "1")]),
        ("I_ADC", [(31, "2"), (32, "1"), (40, "1")]),
        ("VHV_DIV", [(33, "2"), (34, "1"), (35, "1"), (41, "1")]),
        ("VLV_DIV", [(36, "2"), (37, "1"), (38, "1"), (42, "1")]),
        ("VBUS_TAP", [(5, "1"), (43, "1")]),
        ("PWM_HS_TAP", [(0, "2"), (44, "1")]),
        ("PWM_LS_TAP", [(0, "3"), (45, "1")]),
    ]
    return Realization(
        parts=parts, edges=edges,
        demand_ports={"pwm_pair": [{"h": (0, "2"), "l": (0, "3")}],
                      "dac#i_ref": [{"out": (6, "1")}],
                      "adc#i_dcdc": [{"io": (31, "2")}],
                      "adc#v_hv": [{"io": (33, "2")}],
                      "adc#v_lv": [{"io": (36, "2")}],
                      "hv_return": [{"ret": (3, "2")}]})


# ---------------------------------------------------------------------------
# the multi-rail supply chain: HV harvest FET -> SUPPLY_INPUT, 12V zener
# follower, LMR16006X 3V3 buck, discrete charge pump for the HS load switch
# ---------------------------------------------------------------------------

def _build_psu(role, pools) -> Realization:
    u4 = PartProto(
        value="LMR16006X", kind="buck_regulator", prefix="U", refdes="U4",
        terminals=[term("1", "passive", "BOOT"),
                   term("2", "ground", "GND"),
                   term("3", "passive", "FB"),
                   term("4", "power_in", "VIN"),
                   term("5", "passive", "EN"),
                   term("6", "passive", "SW")],
        ground_pins=["2"])
    q4 = PartProto(
        value="BUK98180-100A", kind="mosfet", prefix="Q", refdes="Q4",
        name="harvest_fet",
        terminals=[term("1", "signal", "G"),
                   term("2", "power_in", "D", req_v=HV),
                   term("3", "passive", "S")],
        power_pins=[("2", HV)])
    t10 = PartProto(
        value="BC846B", kind="transistor", prefix="T", refdes="T10",
        name="v12_follower",
        terminals=[term("1", "signal", "B"),
                   term("2", "power_out", "E", prov_v=V12),
                   term("3", "passive", "C")],
        rail_pins=[("2", V12, "+12V")])
    d10 = PartProto(
        value="1N4148", kind="diode", prefix="D", refdes="D10",
        name="v12_diode",
        terminals=[term("1", "passive", "K"),
                   term("2", "power_in", "A", req_v=VBAT)],
        power_pins=[("2", VBAT)])

    hv_sup = "HV supply harvest (Q4 source follower, board topology)"
    v12s = "12V zener-follower rail (board topology)"
    buck = "LMR16006X 3V3 buck (datasheet application, board values)"
    cp = "discrete charge pump for the HS gate rails (board topology)"
    parts = [
        u4,                                                       # 0
        q4,                                                       # 1
        t10,                                                      # 2
        d10,                                                      # 3
        _zener("v12_zener", "D5",
               "12V", v12s, ground_pins=["2"]),  # 4
        _res("v12_bias", "R64",
             "10k", "%s: zener bias" % v12s),  # 5
        _passive("in_inductor", "L2", "4.7µH", "inductor",
                 "%s: input filter" % buck, "L"),                 # 6
        _cap("in_bulk", "C18", "1µF", "supply-input bulk",
             ground_pins=["2"]),                                  # 7
        _cap("in_ceramic", "C40", "1µF", "supply-input ceramic",
             ground_pins=["2"]),                                  # 8
        _cap("v12_out_1", "C12", "2.2µF", "%s: output cap" % v12s,
             ground_pins=["2"]),                                  # 9
        _cap("v12_out_2", "C41", "4.7µF", "%s: output cap" % v12s,
             ground_pins=["2"]),                                  # 10
        _cap("buck_in", "C19", "4.7µF", "%s: VIN cap" % buck,
             ground_pins=["2"]),                                  # 11
        _cap("buck_boot", "C20",
             "100nF", "%s: BOOT cap" % buck),  # 12
        _diode("buck_catch", "D1", "SS16FP", "%s: catch diode" % buck,
               ground_pins=["2"]),                                # 13
        _passive("buck_inductor", "L3",
                 "47µH", "inductor", "%s: inductor" % buck, "L",
                 terminals=[term("1", "passive", "SW"),
                            term("2", "power_out", "VOUT", prov_v=V33)],
                 rail_pins=[("2", V33, "+3V3")]),                 # 14
        _res("fb_top", "R23",
             "33k", "%s: FB divider 33k/10k" % buck),  # 15
        _res("fb_low", "R24", "10k", "%s: FB divider 33k/10k" % buck,
             ground_pins=["2"]),                                  # 16
        _cap("buck_out_1", "C21", "10µF", "%s: output cap" % buck,
             ground_pins=["2"]),                                  # 17
        _cap("buck_out_2", "C23", "10µF", "%s: output cap" % buck,
             ground_pins=["2"]),                                  # 18
        _zener("harvest_clamp", "D9", "47V", "%s: gate clamp" % hv_sup,
               ground_pins=["2"]),                                # 19
        _res("harvest_pullup", "R60", "100k", "%s: gate pull-up" % hv_sup,
             power_pins=[("2", HV)]),                             # 20
        _res("harvest_series", "R66",
             "1k", "%s: gate pull-down series" % hv_sup),  # 21
        _npn("cutoff", "T2", "%s: cutoff when the charge pump runs" % hv_sup,
             power_pins=[("2", VBAT)]),                           # 22
        _res("cutoff_bias", "R19", "10k", "%s: T2 base bias" % hv_sup,
             power_pins=[("1", VBAT)]),                           # 23
        _res("cutoff_feedback", "R65",
             "100k", "%s: CP_OUT feedback into T2" % hv_sup),  # 24
        _res("pump_idle", "R15", "1M", "%s: PWM idle pull-down" % cp,
             ground_pins=["1"]),                                  # 25
        _res("pump_base", "R16", "10k", "%s: PWM base series" % cp,
             terminals=[term("1", "passive"),
                        term("2", "signal", "CP_PWM", iface="pwm_ch",
                             iface_member="require")]),           # 26
        _npn("pump_shifter", "T1",
             "%s: level shifter" % cp, ground_pins=["2"]),  # 27
        _res("pump_pullup", "R22", "100k", "%s: push-pull pull-up" % cp,
             power_pins=[("2", VBAT)]),                           # 28
        _res("pump_drive", "R25",
             "1k", "%s: push-pull base series" % cp),  # 29
        _npn("pump_push", "T3",
             "%s: push" % cp, power_pins=[("3", VBAT)]),  # 30
        _passive("pump_pull", "T4",
                 "BC856B", "transistor", "%s: pull" % cp, "T",
                 terminals=[term("1", "signal", "B"),
                            term("2", "passive", "E"),
                            term("3", "ground", "C")],
                 ground_pins=["3"]),                              # 31
        _cap("pump_flying", "C25",
             "10nF", "%s: flying cap" % cp),  # 32
        _diode("pump_rectifier", "D4",
               "BAS70-04", "%s: dual-schottky rectifier "
               "(+12V -> CP_OUT)" % cp,
               terminals=[term("1", "power_in", "A1", req_v=V12),
                          term("2", "signal", "CP_OUT", iface="cp_rail",
                               iface_member="provide"),
                          term("3", "passive", "COM")]),          # 33
        _cap("pump_out", "C24", "100nF", "%s: CP_OUT reservoir (returns to "
             "VBUS, board topology)" % cp,
             power_pins=[("2", VBAT)]),                           # 34
        _tp("tap_v12", "TP4",
            "+12V"),  # 35
        _tp("tap_input", "TP9",
            "SUPPLY_INPUT"),  # 36
        _tp("tap_cp", "TP10",
            "CP_OUT"),  # 37
        _tp("tap_v33", "TP11",
            "+3V3"),  # 38
    ]
    edges = [
        ("SUPPLY_IN", [(1, "3"), (2, "3"), (3, "1"), (5, "2"),
                       (6, "1"), (7, "1"), (8, "1"), (36, "1")]),
        ("ZENER12", [(2, "1"), (4, "1"), (5, "1")]),
        ("V12_LOCAL", [(2, "2"), (9, "1"), (10, "1"), (33, "1"),
                       (35, "1")]),
        ("VIN_BUCK", [(6, "2"), (11, "1"), (0, "4"), (0, "5")]),
        ("BOOT", [(12, "1"), (0, "1")]),
        ("SW", [(12, "2"), (13, "1"), (14, "1"), (0, "6")]),
        ("FB", [(15, "2"), (16, "1"), (0, "3")]),
        ("V33_LOCAL", [(14, "2"), (15, "1"), (17, "1"), (18, "1"),
                       (38, "1")]),
        ("Q4_GATE", [(1, "1"), (19, "1"), (20, "1"), (21, "2")]),
        ("T2_C", [(21, "1"), (22, "3")]),
        ("T2_B", [(22, "1"), (23, "2"), (24, "1")]),
        ("CP_PWM_PD", [(26, "2"), (25, "2")]),
        ("T1_B", [(26, "1"), (27, "1")]),
        ("T1_C", [(27, "3"), (28, "1"), (29, "1")]),
        ("PP_B", [(29, "2"), (30, "1"), (31, "1")]),
        ("CP_SW", [(32, "2"), (30, "2"), (31, "2")]),
        ("CP_FLY", [(32, "1"), (33, "3")]),
        ("CP_OUT", [(33, "2"), (34, "1"), (24, "2"), (37, "1")]),
    ]
    return Realization(
        parts=parts, edges=edges,
        demand_ports={"pwm_ch#cp_pwm": [{"pwm": (26, "2")}]},
        provide_ports={"cp_rail": [{"cp": (33, "2")}]})


# ---------------------------------------------------------------------------
# STM32G431 MCU (U2) + its application circuit; the three declared pools
# ---------------------------------------------------------------------------

# pool unit tables (pad order == unit index; the refinement's vocabulary)
_ADC_PADS = (("8", "ADC12_IN1"), ("9", "ADC12_IN2"), ("16", "ADC1_IN15"),
             ("17", "ADC1_IN12"), ("26", "ADC1_IN11"))
_GPIO_PADS = (("3", "PC14"), ("4", "PC15"), ("18", "PB2"), ("22", "PB10"))
_PWM_PADS = (("14", "TIM16_CH1"), ("45", "TIM8_CH2"), ("46", "TIM17_CH1"))

ADC_UNIT: Dict[str, int] = {n: i for i, (_p, n) in enumerate(_ADC_PADS)}
GPIO_UNIT: Dict[str, int] = {n: i for i, (_p, n) in enumerate(_GPIO_PADS)}
PWM_UNIT: Dict[str, int] = {n: i for i, (_p, n) in enumerate(_PWM_PADS)}

_MCU_PWR = ("1", "24", "36", "48")
_MCU_GND = ("19", "23", "35", "47")


def _build_mcu(role, pools) -> Realization:
    vdd = _vdd(role)
    terms = []
    for pad in _MCU_PWR:
        terms.append(term(pad, "power_in", "VDD", req_v=vdd))
    for pad in _MCU_GND:
        terms.append(term(pad, "ground", "VSS"))
    terms.append(term("21", "power_in", "VDDA"))
    terms.append(term("20", "passive", "VREF+"))
    terms.append(term("44", "signal", "PB7/I2C1_SDA", iface="i2c",
                      iface_member="sda"))
    terms.append(term("39", "signal", "PB6? I2C1_SCL", iface="i2c",
                      iface_member="scl"))
    for pad, fn in (("5", "OSC_IN"), ("6", "OSC_OUT")):
        terms.append(term(pad, "passive", fn, iface="osc8",
                          iface_member="require"))
    for pad, fn in (("37", "SWDIO"), ("38", "SWCLK"), ("7", "NRST")):
        terms.append(term(pad, "signal", fn, iface="swd",
                          iface_member="provide"))
    for pad, fn in (("30", "TIM1_CH1"), ("2", "TIM1_CH1N")):
        terms.append(term(pad, "signal", fn, iface="pwm_pair",
                          iface_member="provide"))
    for pad, fn in (("34", "FDCAN1_TX"), ("33", "FDCAN1_RX"),
                    ("25", "CAN_STB")):
        terms.append(term(pad, "signal", fn, iface="can_ctrl",
                          iface_member="provide"))
    for pad, fn in (("13", "SPI2_CS"), ("27", "SPI2_SCK"),
                    ("28", "SPI2_MISO"), ("29", "SPI2_MOSI")):
        terms.append(term(pad, "signal", fn, iface="spi2",
                          iface_member="provide"))
    for pad, fn in (("40", "SPI1_SCK"), ("41", "SPI1_MISO"),
                    ("42", "SPI1_MOSI"), ("43", "SPI1_SSEL")):
        terms.append(term(pad, "signal", fn, iface="spi1",
                          iface_member="provide"))
    for pad, fn in (("31", "USART1_TX"), ("32", "USART1_RX")):
        terms.append(term(pad, "signal", fn, iface="usart1",
                          iface_member="provide"))
    for pad, fn in (("10", "USART2_TX"), ("11", "USART2_RX")):
        terms.append(term(pad, "signal", fn, iface="usart2",
                          iface_member="provide"))
    terms.append(term("12", "signal", "DAC1_OUT1", iface="dac",
                      iface_member="provide"))
    terms.append(term("15", "signal", "COMP2_INP", iface="comp",
                      iface_member="provide"))
    for pad, name in _ADC_PADS:
        terms.append(term(pad, "signal", name, iface="adc",
                          iface_member="provide"))
    for pad, name in _GPIO_PADS:
        terms.append(term(pad, "signal", name, iface="gpio",
                          iface_member="provide"))
    for pad, name in _PWM_PADS:
        terms.append(term(pad, "signal", name, iface="pwm_ch",
                          iface_member="provide"))

    u2 = PartProto(
        value="STM32G431CBTx", kind="mcu", prefix="U", refdes="U2",
        terminals=terms,
        power_pins=[(p, vdd) for p in _MCU_PWR],
        ground_pins=list(_MCU_GND),
        i2c_pins={"sda": "44", "scl": "39"},
        demand_units={"osc8": [{"xi": "5", "xo": "6"}]},
        provide_units={"swd": [{"dio": "37", "clk": "38", "rst": "7"}],
                       "pwm_pair": [{"h": "30", "l": "2"}],
                       "can_ctrl": [{"tx": "34", "rx": "33", "stb": "25"}],
                       "spi2": [{"cs": "13", "sck": "27", "miso": "28",
                                 "mosi": "29"}],
                       "spi1": [{"sck": "40", "miso": "41", "mosi": "42",
                                 "ssel": "43"}],
                       "usart1": [{"tx": "31", "rx": "32"}],
                       "usart2": [{"tx": "10", "rx": "11"}],
                       "dac": [{"out": "12"}],
                       "comp": [{"in": "15"}]},
        pool_units={"adc": [{"io": p} for p, _n in _ADC_PADS],
                    "gpio": [{"io": p} for p, _n in _GPIO_PADS],
                    "pwm_ch": [{"pwm": p} for p, _n in _PWM_PADS]})

    app = "STM32G431 application circuit"
    parts = [
        u2,                                                       # 0
        _cap("vdd_1", "C22", "100nF", "%s: VDD decoupling" % app,
             power_pins=[("1", vdd)], ground_pins=["2"]),         # 1
        _cap("vdd_2", "C30", "100nF", "%s: VDD decoupling" % app,
             power_pins=[("1", vdd)], ground_pins=["2"]),         # 2
        _cap("vdd_3", "C31", "100nF", "%s: VDD decoupling" % app,
             power_pins=[("1", vdd)], ground_pins=["2"]),         # 3
        _cap("vdd_4", "C32", "100nF", "%s: VDD decoupling" % app,
             power_pins=[("1", vdd)], ground_pins=["2"]),         # 4
        _cap("vdd_bulk", "C33", "2.2µF", "%s: VDD bulk" % app,
             power_pins=[("1", vdd)], ground_pins=["2"]),         # 5
        _res("vdda_feed", "R40", "47R", "%s: VDDA feed" % app,
             power_pins=[("2", vdd)]),                            # 6
        _cap("vdda", "C34", "10nF", "%s: VDDA decoupling" % app,
             ground_pins=["2"]),                                  # 7
        _cap("vdda_bulk", "C39", "2.2µF", "%s: VDDA bulk" % app,
             ground_pins=["2"]),                                  # 8
        _cap("vref", "C48", "100nF", "%s: VREF+ decoupling" % app,
             ground_pins=["2"]),                                  # 9
        _cap("vref_bulk", "C49", "2.2µF", "%s: VREF+ bulk" % app,
             ground_pins=["2"]),                                  # 10
        _cap("nrst_filter", "C29", "100nF", "%s: NRST filter" % app,
             ground_pins=["2"]),                                  # 11
        _res("scl_pullup", "R20", "2.2k", "I2C1 bus pull-up (SCL), 3V3 logic "
             "(board value)", power_pins=[("2", vdd)]),           # 12
        _res("sda_pullup", "R21", "2.2k", "I2C1 bus pull-up (SDA), 3V3 logic "
             "(board value)", power_pins=[("2", vdd)]),           # 13
    ]
    edges = [
        ("VDDA", [(0, "21"), (6, "1"), (7, "1"), (8, "1")]),
        ("VREF", [(0, "20"), (9, "1"), (10, "1")]),
        ("NRST", [(0, "7"), (11, "1")]),
        ("SCL_PU", [(0, "39"), (12, "1")]),
        ("SDA_PU", [(0, "44"), (13, "1")]),
    ]
    return Realization(parts=parts, edges=edges)


def _build_resonator(role, pools) -> Realization:
    y1 = PartProto(
        value="8MHz", kind="resonator", prefix="Y", refdes="Y1",
        terminals=[term("1", "passive", "X1", iface="osc8",
                        iface_member="provide"),
                   term("2", "ground", "GND"),
                   term("3", "passive", "X2", iface="osc8",
                        iface_member="provide")],
        ground_pins=["2"])
    return Realization(
        parts=[y1],
        provide_ports={"osc8": [{"xo": (0, "1"), "xi": (0, "3")}]})


# ---------------------------------------------------------------------------
# SPI flash (U6, W25Q80DVS) with series/pull resistors
# ---------------------------------------------------------------------------

def _build_flash(role, pools) -> Realization:
    vdd = _vdd(role)
    u6 = PartProto(
        value="W25Q80DVS", kind="flash", prefix="U", refdes="U6",
        terminals=[term("1", "signal", "CS#", iface="spi2",
                        iface_member="require"),
                   term("2", "signal", "DO"),
                   term("3", "power_in", "WP#", req_v=vdd),
                   term("4", "ground", "GND"),
                   term("5", "signal", "DI"),
                   term("6", "signal", "CLK"),
                   term("7", "power_in", "HOLD#", req_v=vdd),
                   term("8", "power_in", "VCC", req_v=vdd)],
        power_pins=[("3", vdd), ("7", vdd), ("8", vdd)],
        ground_pins=["4"])
    ser = "SPI2 series termination (board values)"
    parts = [
        u6,                                                       # 0
        _res("mosi_series", "R27", "47R", ser,
             terminals=[term("1", "signal", "MOSI", iface="spi2",
                             iface_member="require"),
                        term("2", "passive")]),                   # 1
        _res("miso_series", "R28", "47R", ser,
             terminals=[term("1", "signal", "MISO", iface="spi2",
                             iface_member="require"),
                        term("2", "passive")]),                   # 2
        _res("sck_series", "R32", "47R", ser,
             terminals=[term("1", "passive"),
                        term("2", "signal", "SCK", iface="spi2",
                             iface_member="require")]),           # 3
        _res("sck_pulldown", "R30", "100k", "SCK idle pull-down (board value)",
             ground_pins=["1"]),                                  # 4
        _res("cs_pullup", "R31", "2.2k", "CS# pull-up (board value)",
             power_pins=[("2", vdd)]),                            # 5
    ]
    edges = [
        ("CS_PU", [(0, "1"), (5, "1")]),
        ("MOSI_F", [(1, "2"), (0, "5")]),
        ("MISO_F", [(2, "2"), (0, "2")]),
        ("SCK_F", [(3, "1"), (4, "2"), (0, "6")]),
    ]
    return Realization(
        parts=parts, edges=edges,
        demand_ports={"spi2": [{"cs": (0, "1"), "sck": (3, "2"),
                                "miso": (2, "1"), "mosi": (1, "1")}]})


# ---------------------------------------------------------------------------
# expansion / debug / console ports
# ---------------------------------------------------------------------------

def _build_uext(role, pools) -> Realization:
    vdd = _vdd(role)
    j7 = PartProto(
        value="UEXT", kind="connector", prefix="J", refdes="J7",
        terminals=[term("1", "power_in", "+3.3V", req_v=vdd),
                   term("2", "ground", "GND"),
                   term("3", "signal", "TXD", iface="usart2",
                        iface_member="require"),
                   term("4", "signal", "RXD", iface="usart2",
                        iface_member="require"),
                   term("5", "signal", "SCL", iface="i2c",
                        iface_member="scl"),
                   term("6", "signal", "SDA", iface="i2c",
                        iface_member="sda"),
                   term("7", "signal", "MISO", iface="spi1",
                        iface_member="require"),
                   term("8", "signal", "MOSI", iface="spi1",
                        iface_member="require"),
                   term("9", "signal", "SCK", iface="spi1",
                        iface_member="require"),
                   term("10", "signal", "SSEL", iface="spi1",
                        iface_member="require")],
        power_pins=[("1", vdd)], ground_pins=["2"],
        i2c_pins={"sda": "6", "scl": "5"})
    return Realization(
        parts=[j7],
        demand_ports={"usart2": [{"tx": (0, "3"), "rx": (0, "4")}],
                      "spi1": [{"miso": (0, "7"), "mosi": (0, "8"),
                                "sck": (0, "9"), "ssel": (0, "10")}]})


def _build_console(role, pools) -> Realization:
    p1 = PartProto(
        value="CONN_01X02", kind="connector", prefix="P", refdes="P1",
        terminals=[term("1", "signal", "TX", iface="usart1",
                        iface_member="require"),
                   term("2", "signal", "RX", iface="usart1",
                        iface_member="require")])
    return Realization(
        parts=[p1],
        demand_ports={"usart1": [{"tx": (0, "1"), "rx": (0, "2")}]})


def _build_swd(role, pools) -> Realization:
    vdd = _vdd(role)
    swd1 = PartProto(
        value="ST_Nucleo_SWD", kind="connector", prefix="SWD",
        refdes="SWD1",
        terminals=[term("1", "power_in", "VDD_TARGET", req_v=vdd),
                   term("2", "signal", "SWCLK", iface="swd",
                        iface_member="require"),
                   term("3", "ground", "GND"),
                   term("4", "signal", "SWDIO", iface="swd",
                        iface_member="require"),
                   term("5", "signal", "NRST", iface="swd",
                        iface_member="require")],
        power_pins=[("1", vdd)], ground_pins=["3"])
    return Realization(
        parts=[swd1],
        demand_ports={"swd": [{"clk": (0, "2"), "dio": (0, "4"),
                               "rst": (0, "5")}]})


# ---------------------------------------------------------------------------
# NTC temperature sense, dual-LED indicators
# ---------------------------------------------------------------------------

def _build_temp(role, pools) -> Realization:
    vdd = _vdd(role)
    rt1 = PartProto(
        value="10k", kind="thermistor", prefix="RT", refdes="RT1",
        terminals=[term("1", "signal", "TH", iface="adc",
                        iface_member="require"),
                   term("2", "ground", "GND")],
        ground_pins=["2"])
    r7 = PartProto(
        value="10k", kind="resistor", prefix="R", refdes="R7", name="divider",
        terminals=[term("1", "power_in", "+3V3", req_v=vdd),
                   term("2", "passive")],
        power_pins=[("1", vdd)])
    parts = [
        rt1,                                                      # 0
        r7,                                                       # 1
        _cap("filter", "C9", "100nF", "NTC divider filter (board value)",
             ground_pins=["2"]),                                  # 2
        _tp("tap", "TP15", "TEMP_INT"),                                  # 3
    ]
    return Realization(
        parts=parts,
        edges=[("NTC", [(0, "1"), (1, "2"), (2, "1"), (3, "1")])],
        demand_ports={"adc#tap": [{"io": (0, "1")}]})


def _build_leds(role, pools) -> Realization:
    def led(name: str, refdes: str) -> PartProto:
        return PartProto(
            value="LED_Dual_PLCC4", kind="led", prefix="LED", refdes=refdes,
            name=name,
            terminals=[term("1", "passive", "A1"),
                       term("2", "signal", "K1", iface="gpio",
                            iface_member="require"),
                       term("3", "passive", "K2"),
                       term("4", "passive", "A2")])
    drv = "dual-LED drive: GPIO selects colour, timer PWM dims (board " \
          "values)"
    parts = [
        led("led1", "LED1"),                                              # 0
        led("led2", "LED2"),                                              # 1
        _res("led1_series", "R29", "1k", drv,
             terminals=[term("1", "passive"),
                        term("2", "signal", "PWM", iface="pwm_ch",
                             iface_member="require")]),           # 2
        _res("led2_series", "R26", "1k", drv,
             terminals=[term("1", "passive"),
                        term("2", "signal", "PWM", iface="pwm_ch",
                             iface_member="require")]),           # 3
        _tp("tap_led1_a", "TP12",
            "LED1_A"),  # 4
        _tp("tap_led1_k", "TP13",
            "LED1_K"),  # 5
        _tp("tap_led2_a", "TP14",
            "LED2_A"),  # 6
        _tp("tap_led2_k", "TP20",
            "LED2_K"),  # 7
    ]
    edges = [
        ("LED1_A", [(0, "1"), (0, "4"), (2, "1"), (4, "1")]),
        ("LED1_K", [(0, "2"), (0, "3"), (5, "1")]),
        ("LED2_A", [(1, "1"), (1, "4"), (3, "1"), (6, "1")]),
        ("LED2_K", [(1, "2"), (1, "3"), (7, "1")]),
    ]
    return Realization(
        parts=parts, edges=edges,
        demand_ports={"gpio#led1_sel": [{"io": (0, "2")}],
                      "gpio#led2_sel": [{"io": (1, "2")}],
                      "pwm_ch#led1_pwm": [{"pwm": (2, "2")}],
                      "pwm_ch#led2_pwm": [{"pwm": (3, "2")}]})


# ---------------------------------------------------------------------------
# CAN interface (TCAN334 + dual RJ45 + termination jumper + bus power)
# ---------------------------------------------------------------------------

def _rj45(name: str, refdes: str) -> PartProto:
    return PartProto(
        value="8P8C", kind="connector", prefix="J", refdes=refdes, name=name,
        terminals=[term("1", "signal", "CAN_H"),
                   term("2", "signal", "CAN_L"),
                   term("3", "passive", "CAN_GND"),
                   term("4", "passive", "CAN_PWR"),
                   term("5", "passive", "CAN_PWR"),
                   term("6", "passive", "NC"),
                   term("7", "passive", "CAN_GND"),
                   term("8", "passive", "NC")])


def _build_can(role, pools) -> Realization:
    vdd = _vdd(role)
    u7 = PartProto(
        value="TCAN334", kind="can_transceiver", prefix="U", refdes="U7",
        terminals=[term("1", "signal", "TXD", iface="can_ctrl",
                        iface_member="require"),
                   term("2", "ground", "GND"),
                   term("3", "power_in", "VCC", req_v=vdd),
                   term("4", "signal", "RXD", iface="can_ctrl",
                        iface_member="require"),
                   term("5", "passive", "SHDN"),
                   term("6", "signal", "CANL"),
                   term("7", "signal", "CANH"),
                   term("8", "signal", "STB", iface="can_ctrl",
                        iface_member="require")],
        power_pins=[("3", vdd)], ground_pins=["2"])
    d2 = PartProto(
        value="NRVTS260ESFT1G", kind="diode", prefix="D", refdes="D2",
        name="supply_diode",
        terminals=[term("1", "passive", "K"),
                   term("2", "power_in", "A", req_v=VBAT)],
        power_pins=[("2", VBAT)])
    busp = "CAN bus power feed from VBUS (polyfuses + diode, board values)"
    parts = [
        u7,                                                       # 0
        _rj45("port_1", "J4"),                                              # 1
        _rj45("port_2", "J5"),                                              # 2
        d2,                                                       # 3
        _passive("term_jumper", "JP1", "Jumper_NC_Small", "jumper",
                 "CAN termination jumper (normally closed)", "JP"),  # 4
        _res("termination", "R11",
             "120R", "CAN split termination (board value)"),  # 5
        _passive("fuse_1", "F2",
                 "500mA", "fuse", "%s: polyfuse" % busp, "F"),  # 6
        _passive("fuse_2", "F3",
                 "500mA", "fuse", "%s: polyfuse" % busp, "F"),  # 7
        _diode("bus_diode", "D6", "NRVTS260ESFT1G",
               "CAN_GND ground-shift clamp (board topology)",
               ground_pins=["1"]),                                # 8
        _cap("decouple", "C7", "100nF", "TCAN334 supply decoupling",
             power_pins=[("1", vdd)], ground_pins=["2"]),         # 9
        _tp("tap_tx", "TP17",
            "CAN_TX"),  # 10
        _tp("tap_stb", "TP18",
            "CAN_STB"),  # 11
        _tp("tap_rx", "TP19",
            "CAN_RX"),  # 12
    ]
    edges = [
        ("CAN_H", [(0, "7"), (1, "1"), (2, "1"), (4, "1")]),
        ("CAN_L", [(0, "6"), (1, "2"), (2, "2"), (5, "2")]),
        ("TERM", [(4, "2"), (5, "1")]),
        ("CAN_GND", [(1, "3"), (1, "7"), (2, "3"), (2, "7"), (8, "2")]),
        ("CAN_PWR1", [(1, "4"), (1, "5"), (6, "1")]),
        ("CAN_PWR2", [(2, "4"), (2, "5"), (7, "1")]),
        ("CAN_PWR_D", [(6, "2"), (7, "2"), (3, "1")]),
        ("TX_TAP", [(0, "1"), (10, "1")]),
        ("STB_TAP", [(0, "8"), (11, "1")]),
        ("RX_TAP", [(0, "4"), (12, "1")]),
    ]
    return Realization(
        parts=parts, edges=edges,
        demand_ports={"can_ctrl": [{"tx": (0, "1"), "rx": (0, "4"),
                                    "stb": (0, "8")}]})


# ---------------------------------------------------------------------------
# high-side load switch (Q7 + INA186 shunt sense + charge-pump gate)
# ---------------------------------------------------------------------------

def _build_load_switch(role, pools) -> Realization:
    vdd = V33            # the role demands BOTH buses; VS is the logic rail
    q7 = PartProto(
        value="IPA045N10N3G", kind="mosfet", prefix="Q", refdes="Q7",
        terminals=[term("1", "signal", "G"),
                   term("2", "passive", "D", iface="meas_lv",
                        iface_member="provide"),
                   term("3", "signal", "S", iface="load_out",
                        iface_member="provide"),
                   term("4", "passive", "TAB")])
    u5 = PartProto(
        value="INA186", kind="current_sense", prefix="U", refdes="U5",
        name="sense_amp",
        terminals=[term("1", "ground", "REF"),
                   term("2", "ground", "GND"),
                   term("3", "power_in", "VS", req_v=vdd),
                   term("4", "power_in", "IN+", req_v=VBAT),
                   term("5", "passive", "IN-"),
                   term("6", "signal", "OUT")],
        power_pins=[("3", vdd), ("4", VBAT)], ground_pins=["1", "2"])
    r62 = PartProto(
        value="2m", kind="resistor", prefix="R", refdes="R62", name="shunt",
        terminals=[term("1", "passive", "SHUNT"),
                   term("2", "power_in", "VBUS", req_v=VBAT)],
        power_pins=[("2", VBAT)])
    gate = "HS load-switch gate network from CP_OUT (board topology)"
    parts = [
        q7,                                                       # 0
        u5,                                                       # 1
        r62,                                                      # 2
        _zener("gate_clamp", "D3",
               "12V", "%s: gate-source clamp" % gate),  # 3
        _res("gate_series", "R58", "100k", "%s: CP_OUT series" % gate,
             terminals=[term("1", "signal", "CP_OUT", iface="cp_rail",
                             iface_member="require"),
                        term("2", "passive")]),                   # 4
        _res("gate_pull", "R59",
             "10k", "%s: disable pull" % gate),  # 5
        _res("gate_bleed", "R61",
             "1M", "%s: gate-source bleed" % gate),  # 6
        _npn("disable_switch", "T5",
             "%s: disable switch" % gate, ground_pins=["2"]),  # 7
        _res("disable_base", "R57", "2.2k", "%s: disable base series" % gate,
             terminals=[term("1", "signal", "LOAD_DIS", iface="gpio",
                             iface_member="require"),
                        term("2", "passive")]),                   # 8
        _cap("rf_bypass", "C37", "10nF", "load-output RF bypass",
             ground_pins=["2"]),                                  # 9
        _res("adc_series", "R44",
             "2.2k", "load-current ADC series (board value)",
             terminals=[term("1", "passive"),
                        term("2", "signal", "I_LOAD", iface="adc",
                             iface_member="require")]),           # 10
        _res("trip_top", "R49",
             "10k", "overcurrent comparator divider 10k/8.2k",
             terminals=[term("1", "signal", "I_LOAD_COMP", iface="comp",
                             iface_member="require"),
                        term("2", "passive")]),                   # 11
        _res("trip_low", "R50",
             "8.2k", "overcurrent comparator divider 10k/8.2k",
             ground_pins=["1"]),                                  # 12
        _cap("adc_filter", "C26", "10nF", "load-current ADC filter",
             ground_pins=["2"]),                                  # 13
        _cap("trip_filter", "C45", "10nF", "comparator input filter",
             ground_pins=["2"]),                                  # 14
        _cap("sense_decouple", "C28", "100nF", "INA186 supply decoupling",
             power_pins=[("1", vdd)], ground_pins=["2"]),         # 15
        _tp("tap_i", "TP2", "I_LOAD"),                                     # 16
        _tp("tap_out", "TP16",
            "LOAD+"),  # 17
    ]
    edges = [
        ("GATE", [(0, "1"), (3, "1"), (4, "2"), (5, "2"), (6, "1")]),
        ("LOAD_P", [(0, "3"), (3, "2"), (6, "2"), (9, "1"), (17, "1")]),
        ("MEAS", [(0, "2"), (2, "1"), (1, "5")]),
        ("PULL", [(5, "1"), (7, "3")]),
        ("CMD", [(8, "2"), (7, "1")]),
        ("I_DIV", [(1, "6"), (10, "1"), (11, "2")]),
        ("I_ADC", [(10, "2"), (13, "1"), (16, "1")]),
        ("I_COMP", [(11, "1"), (12, "2"), (14, "1")]),
    ]
    return Realization(
        parts=parts, edges=edges,
        demand_ports={"cp_rail": [{"cp": (4, "1")}],
                      "gpio#dis": [{"io": (8, "1")}],
                      "adc#i_load": [{"io": (10, "2")}],
                      "comp#i_comp": [{"in": (11, "1")}]},
        provide_ports={"load_out": [{"out": (0, "3")}],
                       "meas_lv": [{"out": (0, "2")}]})


# ---------------------------------------------------------------------------
# board hardware (mounting holes + fiducials; pads on no net, like the board)
# ---------------------------------------------------------------------------

def _build_mech(role, pools) -> Realization:
    parts: List[PartProto] = []
    for refdes, name in (("MK1", "hole_1"), ("MK2", "hole_2"),
                         ("MK3", "hole_3"), ("MK4", "hole_4")):
        parts.append(PartProto(
            value="Mounting_Hole", kind="mechanical", prefix="MK",
            refdes=refdes,
            name=name, terminals=[term("1", "passive", "HOLE")]))
    for refdes, name in (("FID1", "fiducial_1"), ("FID2", "fiducial_2"),
                         ("FID3", "fiducial_3")):
        parts.append(PartProto(
            value="Fiducial", kind="fiducial", prefix="FID",
            refdes=refdes, name=name, terminals=[term("1", "passive", "FID")]))
    return Realization(parts=parts)


# ---------------------------------------------------------------------------
# declaration = registration
# ---------------------------------------------------------------------------

register_builder("solar_input_port", _build_solar)
register_builder("battery_port", _build_battery)
register_builder("load_output_port", _build_load_out)
register_builder("power_info_port", _build_pwr_info)
register_builder("mppt_sync_buck", _build_dcdc)
register_builder("mppt_supply_chain", _build_psu)
register_builder("stm32g431_mcu", _build_mcu)
register_builder("ceramic_resonator_8m", _build_resonator)
register_builder("spi_flash_8m", _build_flash)
register_builder("uext_port", _build_uext)
register_builder("console_port", _build_console)
register_builder("swd_port", _build_swd)
register_builder("ntc_sense", _build_temp)
register_builder("dual_led_indicator", _build_leds)
register_builder("can_interface", _build_can)
register_builder("hs_load_switch", _build_load_switch)
register_builder("board_hardware", _build_mech)

__all__ = ["ADC_UNIT", "GPIO_UNIT", "PWM_UNIT", "HV", "VBAT", "V12", "V33"]
