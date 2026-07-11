"""Watchy (SQFMI v3.0) — the first REAL-design encoding at intent altitude.

Layer 1 authors ONLY roles, rails, buses and symbolic demands: "an ESP32-S3
module role with a 37-unit GPIO pool", "a button bank demanding four GPIOs
and the reset line", "an e-paper display demanding power + six GPIOs", "a
LiPo charge/power chain across VBUS / +BATT / +3V3". No part numbers, no
refdes, no pin names. The Watchy LIBRARY (corpus/lib_watchy.py) realizes
each role as the real board's parts + application circuits; WHICH GPIO pad
serves which demand is the ALLOCATION record — the firmware-facing pin-map
the lock machinery governs.

Lifecycle rehearsal (Gen4 section 2.5), on a REAL revision-history change:
between the fetched v1.5 and v2.0 trees the third button's MCU pin moved
(BTN_3: U1 pin 12 -> pin 11 in revisions/v1.5 vs revisions/v2.0 — see
watchy-encoding-notes.md). The same class of change — "btn3 moves to a
different MCU GPIO" — is expressed here TWICE against the v3 encoding:

  * UNLOCKED path: ``WatchyDraft`` (rev-A working state, accel INTs left
    solver-sticky) -> ``WatchyDraftBtn3`` re-pins btn3 to GPIO37 with
    ``incumbents`` seeding the re-solve: the sticky allocations survive
    minimally-disturbed and the emitted pin-map diff shows only the change.
  * LOCKED path: ``WatchyRevA`` freezes external-interface@1 +
    firmware-facing@1 at ITS emit (all 16 GPIO decisions author-pinned to
    the real board's map — the artifact the agreement measurement runs
    on). Editing btn3 after that freeze requires ``fork`` (break_lock ->
    series B, ``forked_from`` recorded, artifacts restamped): that is
    ``WatchyRevB``. The runner verifies the fork against rev-A's EXTERNAL
    baseline and counter-probes the tamper shapes (a locked edit without a
    fork must flag LOCK_VIOLATION; a hand-edited series must flag
    SERIES_UNJUSTIFIED).
"""

from wyred import (Module, Refinement, bind, bus, demand, ground, late,
                      lock_group, param, pin, pool, provide, rail, use)
from corpus.lib_watchy import GPIO_UNIT


# ---------------------------------------------------------------------------
# role vocabulary (layer 1 — symbolic, part-free)
# ---------------------------------------------------------------------------

class WatchyMcu(Module):
    """The ESP32-S3 module role: I2C master, USB device pins, RF feed,
    programming UART, reset line, two oscillator demands, and ONE declared
    pool of 37 equivalent GPIO-matrix units (which unit serves which
    consumer is the engine's allocation, never the author's prose)."""

    kind = "esp32s3_module"
    supply_volts = param(3.3)
    gpio_count = param(37)
    pwr = demand("power", volts=late("supply_volts"))
    i2c = provide("i2c_master")
    en = provide("esp_en")
    usb = provide("usb")
    rf = provide("rf")
    prog = provide("prog_uart")
    osc_main = demand("osc40")
    osc_rtc = demand("osc32")
    gpios = pool("gpio", units=late("gpio_count"))


class Xtal40M(Module):
    kind = "xtal_40m"
    osc = provide("osc40")


class Xtal32K(Module):
    kind = "xtal_32k"
    osc = provide("osc32")


class Bma423(Module):
    """I2C accelerometer at a declared bus address with two interrupt
    lines demanded symbolically from the MCU pool."""

    kind = "bma423_accel"
    addr = param(0x18)
    bus_name = param("I2C0")
    pwr = demand("power", volts=3.3)
    i2c = demand("i2c", bus=late("bus_name"), i2c_addr=late("addr"))
    int1 = demand("gpio")
    int2 = demand("gpio")


class ButtonBank(Module):
    """Four user buttons + the reset supervisor (long-press power cycle):
    four symbolic GPIO demands and the MCU reset line."""

    kind = "watchy_buttons"
    pwr = demand("power", volts=3.3)
    btn1 = demand("gpio")
    btn2 = demand("gpio")
    btn3 = demand("gpio")
    btn4 = demand("gpio")
    en = demand("esp_en")


class EpaperDisplay(Module):
    """The 1.54" e-paper panel behind its FPC-24 connector: power + six
    control/data GPIOs (SPI is GPIO-matrix-routed on the ESP32-S3, so all
    six are pool allocations — exactly what the firmware pin-map freezes)."""

    kind = "epaper_spi_display"
    pwr = demand("power", volts=3.3)
    busy = demand("gpio")
    res = demand("gpio")
    dc = demand("gpio")
    cs = demand("gpio")
    sck = demand("gpio")
    mosi = demand("gpio")


class VibrationMotor(Module):
    kind = "vibra_motor"
    pwr = demand("power", volts=3.3)
    pwm = demand("gpio")


class UsbPort(Module):
    """Micro-USB: sources the VBUS rail, demands the MCU's USB data pins,
    and a GPIO for VBUS detection."""

    kind = "usb_port"
    out = provide("power", volts=5.0, rail="VBUS")
    pwr = demand("power", volts=5.0)
    data = demand("usb")
    det = demand("gpio")


class LipoCharger(Module):
    kind = "lipo_charger"
    vin = demand("power", volts=5.0)
    out = provide("power", volts=3.7, rail="+BATT")
    stat = demand("gpio")


class LipoBattery(Module):
    kind = "lipo_battery"
    out = provide("power", volts=3.7, rail="+BATT")


class WatchyPmu(Module):
    """USB-vs-battery power path + the 3V3 LDO: consumes both input rails,
    drives the logic rail."""

    kind = "watchy_pmu"
    vbus = demand("power", volts=5.0)
    vbat = demand("power", volts=3.7)
    out = provide("power", volts=3.3, rail="+3V3")


class VbatSense(Module):
    kind = "vbat_sense"
    src = demand("power", volts=3.7)
    tap = demand("gpio")


class ChipAntenna(Module):
    kind = "chip_antenna"
    feed = demand("rf")


class DebugTaps(Module):
    """The board's real testpoints: programming UART, 3V3/GND, I2C taps."""

    kind = "debug_taps"
    pwr = demand("power", volts=3.3)
    prog = demand("prog_uart")
    i2c = demand("i2c", bus="I2C0")


# ---------------------------------------------------------------------------
# the intent root
# ---------------------------------------------------------------------------

class Watchy(Module, intent="watchy_v1"):
    """Watchy v3.0 at intent altitude: three rails, one ground, one I2C
    bus, fourteen roles. Lock groups declared UP FRONT (section 2.5):
    external-interface (connector pinouts, owner hw-team, fires at
    spin-release) and firmware-facing (pool allocations + the pin-map,
    owner fw-team, fires at firmware-freeze)."""

    expected_l1 = ()

    vbus = rail("VBUS", 5.0)
    vbat = rail("+BATT", 3.7)
    v33 = rail("+3V3", 3.3)
    gnd = ground("GND")
    i2c0 = bus("I2C0", "i2c")

    battery = use(LipoBattery)
    usb = use(UsbPort)
    charger = use(LipoCharger)
    pmu = use(WatchyPmu)
    mcu = use(WatchyMcu)
    x40 = use(Xtal40M)
    x32 = use(Xtal32K)
    accel = use(Bma423)
    btns = use(ButtonBank)
    display = use(EpaperDisplay)
    motor = use(VibrationMotor)
    vsense = use(VbatSense)
    antenna = use(ChipAntenna)
    debug = use(DebugTaps)

    ext = lock_group("external-interface", covers=("connector_pinout",),
                     owner="hw-team", sync_point="spin-release")
    fw = lock_group("firmware-facing",
                    covers=("pool_allocation", "pin_map"),
                    owner="fw-team", sync_point="firmware-freeze")


# ---------------------------------------------------------------------------
# layer-2 refinements (pins in datasheet GPIO vocabulary; zero L1 edits)
# ---------------------------------------------------------------------------

G = GPIO_UNIT

# the real board's firmware-facing map (v3.0), demand -> GPIO
_BOARD_MAP = (
    ("btns.btn1", G["GPIO7"]),
    ("btns.btn2", G["GPIO6"]),
    ("btns.btn3", G["GPIO0"]),      # BOOT button
    ("btns.btn4", G["GPIO8"]),
    ("vsense.tap", G["GPIO9"]),
    ("charger.stat", G["GPIO10"]),
    ("accel.int2", G["GPIO13"]),
    ("accel.int1", G["GPIO14"]),
    ("motor.pwm", G["GPIO17"]),
    ("usb.det", G["GPIO21"]),
    ("display.mosi", G["GPIO48"]),
    ("display.sck", G["GPIO47"]),
    ("display.cs", G["GPIO33"]),
    ("display.dc", G["GPIO34"]),
    ("display.res", G["GPIO35"]),
    ("display.busy", G["GPIO36"]),
)

_BINDS = (
    bind("mcu", part="ESP32-S3"),
    bind("display", part="FPC24(0.5MM)"),
    bind("accel", part="BMA423"),
)


def _pins(overrides=(), skip=()):
    mapping = dict(_BOARD_MAP)
    mapping.update(dict(overrides))
    return tuple(pin(did, unit=u) for did, u in sorted(mapping.items())
                 if did not in skip)


class WatchyDraft(Refinement, of="watchy_v1", emits="watchy_v1_draft"):
    """The UNLOCKED working state: 14 author pins, the two accelerometer
    interrupts left to the solver (sticky) — nothing frozen yet."""

    ops = _BINDS + _pins(skip=("accel.int1", "accel.int2"))


class WatchyDraftBtn3(Refinement, of="watchy_v1",
                      emits="watchy_v1_draft_btn3"):
    """Lifecycle path (a) — the btn3 GPIO move expressed as an ordinary
    unlocked refinement, re-solved with the draft's record as incumbents:
    the sticky INT allocations must survive untouched and the pin-map diff
    (out/watchy_v1_draft_btn3.pinmapdiff.json) shows only btn3."""

    ops = _BINDS + _pins(overrides=(("btns.btn3", G["GPIO37"]),),
                         skip=("accel.int1", "accel.int2"))
    incumbents = "watchy_v1_draft"


class WatchyRevA(Refinement, of="watchy_v1", emits="watchy_v1_reva"):
    """Rev A as shipped: the full 16-entry board pin-map author-pinned;
    BOTH lock groups fire at THIS emit (the sync points), so every
    artifact of the emit is stamped (series A, external-interface@1,
    firmware-facing@1) and the runner retains the external baseline."""

    ops = _BINDS + _pins()
    freeze = ("external-interface", "firmware-facing")


class WatchyRevB(Refinement, of="watchy_v1", emits="watchy_v1_revb"):
    """Lifecycle path (b) — the SAME btn3 move against the LOCKED rev A:
    legal only through break_lock, i.e. an explicit series fork. The emit
    carries series B + the forked_from record naming series A, refires the
    locks in the new series, and every artifact is restamped."""

    ops = _BINDS + _pins(overrides=(("btns.btn3", G["GPIO37"]),))
    freeze = ("external-interface", "firmware-facing")
    fork = {"of": "watchy_v1_reva", "series": "B",
            "reason": "btn3 GPIO move (the v1.5->v2.0 BTN_3 pin-move "
                      "change class) against locked firmware-facing@1"}
