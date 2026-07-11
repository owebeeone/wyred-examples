"""Libre Solar MPPT 2420 HC — the M4 FLAGSHIP encoding at intent altitude.

Layer 1 authors ONLY roles, rails, buses and symbolic demands: "a
synchronous-buck power stage between the solar HV bus and the battery bus,
commanded by a complementary PWM pair" (the corpus-#8 half-bridge lineage,
generalized to the board's single dual-channel driver), "a multi-rail
supply chain driving +12V and +3V3", "a charge-controller MCU with declared
ADC / GPIO / PWM pools", "a CAN interface", "a high-side load switch fed by
a charge-pump rail". No part numbers, no refdes, no pin names. The MPPT
LIBRARY (corpus/lib_mppt.py) realizes each role as the real board's parts +
application circuits via the confessed back-annotation channel; WHICH pool
unit serves which demand is the ALLOCATION record — the firmware-facing
pin-map the lock machinery governs.

Rails and grounds (design vocabulary, KiCad style): HV (60 V nominal solar
input), VBUS (24 V battery bus), +12V (gate drive), +3V3 (logic); one
unified GND. The solar return is NOT a ground — it is the hv_return
interface switched to GND by the power stage's reverse-polarity leg,
exactly the board's topology.

Two artifacts: the base intent emits standalone with a 100%-solver-chosen
allocation map (the genuine-intent property); ``MpptRevA`` author-pins the
real board's 12-row firmware map, binds the headline parts, and fires BOTH
lock groups at its emit — external-interface now freezes the board's REAL
connector-pinout rows (M3 carry-item closed), firmware-facing freezes the
allocation record — with the external baselines retained by the runner.
"""

from wyred import (Module, Refinement, bind, bus, demand, ground,
                      lock_group, late, param, pin, pool, provide, rail, use)
from corpus.lib_mppt import ADC_UNIT, GPIO_UNIT, PWM_UNIT


# ---------------------------------------------------------------------------
# role vocabulary (layer 1 — symbolic, part-free)
# ---------------------------------------------------------------------------

class SolarInput(Module):
    """The PV input port: sources the HV bus and exposes the switched
    solar-return interface (the minus terminal is NOT ground)."""

    kind = "solar_input_port"
    hv_volts = param(60.0)
    out = provide("power", volts=late("hv_volts"), rail="HV")
    ret = provide("hv_return")


class BatteryPort(Module):
    kind = "battery_port"
    bus_volts = param(24.0)
    out = provide("power", volts=late("bus_volts"), rail="VBUS")


class SyncBuck(Module):
    """The synchronous-buck power stage (the #8 half-bridge leg lineage,
    generalized: the two legs share ONE dual-channel gate driver, so the
    leg pair binds as one multi-part role). Demands the HV and battery
    buses, 12V gate drive, a complementary PWM pair, a DAC reference for
    bidirectional current sense, three ADC telemetry channels, and the
    solar-return interface for its reverse-polarity leg."""

    kind = "mppt_sync_buck"
    hv_volts = param(60.0)
    bus_volts = param(24.0)
    drv_volts = param(12.0)
    hv = demand("power", volts=late("hv_volts"))
    vbat = demand("power", volts=late("bus_volts"))
    drv = demand("power", volts=late("drv_volts"))
    amp = demand("power", volts=3.3)
    pwm = demand("pwm_pair")
    i_ref = demand("dac")
    i_dcdc = demand("adc")
    v_hv = demand("adc")
    v_lv = demand("adc")
    hv_ret = demand("hv_return")


class SupplyChain(Module):
    """The multi-rail supply: harvests the HV bus (or the battery bus)
    into a supply input, drives the +12V gate rail and the +3V3 logic
    rail, and pumps the above-battery charge-pump rail the load switch's
    high-side gate needs (commanded by one PWM channel)."""

    kind = "mppt_supply_chain"
    hv = demand("power", volts=60.0)
    vbat = demand("power", volts=24.0)
    cp_pwm = demand("pwm_ch")
    v12 = provide("power", volts=12.0, rail="+12V")
    v33 = provide("power", volts=3.3, rail="+3V3")
    cp = provide("cp_rail")


class ChargeMcu(Module):
    """The charge-controller MCU role: complementary PWM pair, CAN,
    SPI/USART/I2C/SWD interfaces, DAC + comparator, and three declared
    pools — 5 ADC inputs, 4 GPIOs, 3 PWM channels. Which unit serves
    which demand is the engine's allocation, never the author's prose."""

    kind = "stm32g431_mcu"
    supply_volts = param(3.3)
    adc_count = param(5)
    gpio_count = param(4)
    pwm_count = param(3)
    pwr = demand("power", volts=late("supply_volts"))
    osc = demand("osc8")
    i2c = provide("i2c_master")
    hb = provide("pwm_pair")
    can = provide("can_ctrl")
    spi_a = provide("spi1")
    spi_b = provide("spi2")
    ser_a = provide("usart1")
    ser_b = provide("usart2")
    dbg = provide("swd")
    dac = provide("dac")
    comp = provide("comp")
    adc = pool("adc", units=late("adc_count"), ports=("io:in",))
    gpio = pool("gpio", units=late("gpio_count"))
    pwm = pool("pwm_ch", units=late("pwm_count"), ports=("pwm:out",))


class Resonator8M(Module):
    kind = "ceramic_resonator_8m"
    osc = provide("osc8")


class SpiFlash(Module):
    kind = "spi_flash_8m"
    pwr = demand("power", volts=3.3)
    bus = demand("spi2")


class UextPort(Module):
    """Olimex UEXT expansion: 3V3 power + USART2 + I2C1 + SPI1."""

    kind = "uext_port"
    bus_name = param("I2C1")
    pwr = demand("power", volts=3.3)
    ser = demand("usart2")
    spi = demand("spi1")
    i2c = demand("i2c", bus=late("bus_name"))


class ConsolePort(Module):
    kind = "console_port"
    ser = demand("usart1")


class SwdPort(Module):
    kind = "swd_port"
    pwr = demand("power", volts=3.3)
    dbg = demand("swd")


class NtcSense(Module):
    kind = "ntc_sense"
    pwr = demand("power", volts=3.3)
    tap = demand("adc")


class StatusLeds(Module):
    """Two dual-colour LEDs: a GPIO selects the colour, a timer PWM
    channel dims — four symbolic pool demands."""

    kind = "dual_led_indicator"
    led1_sel = demand("gpio")
    led1_pwm = demand("pwm_ch")
    led2_sel = demand("gpio")
    led2_pwm = demand("pwm_ch")


class CanInterface(Module):
    """TCAN334 behind dual RJ45 with switchable termination; feeds fused
    battery power onto the bus connectors."""

    kind = "can_interface"
    pwr = demand("power", volts=3.3)
    bus_pwr = demand("power", volts=24.0)
    ctrl = demand("can_ctrl")


class LoadSwitch(Module):
    """The high-side load switch: shunt-sensed battery-bus pass FET whose
    gate rides the charge-pump rail, disabled by a GPIO, telemetered to
    an ADC channel and the overcurrent comparator."""

    kind = "hs_load_switch"
    vbus = demand("power", volts=24.0)
    amp = demand("power", volts=3.3)
    cp = demand("cp_rail")
    dis = demand("gpio")
    i_load = demand("adc")
    i_comp = demand("comp")
    out = provide("load_out")
    meas = provide("meas_lv")


class PwrInfoPort(Module):
    """Monitored peripheral-power connector (e.g. a GSM board): the
    measured LV rail plus a status GPIO."""

    kind = "power_info_port"
    flag = demand("gpio")
    meas = demand("meas_lv")


class LoadOutPort(Module):
    kind = "load_output_port"
    out = demand("load_out")


class BoardHardware(Module):
    """Mounting holes + fiducials — the board's authored mechanical
    features (no demands; their pads land on no net, like the board)."""

    kind = "board_hardware"


# ---------------------------------------------------------------------------
# the intent root
# ---------------------------------------------------------------------------

class Mppt2420Hc(Module, intent="mppt_2420_hc"):
    """MPPT 2420 HC at intent altitude: four rails, one ground, one I2C
    bus, seventeen roles. Lock groups declared UP FRONT (section 2.5):
    external-interface (connector pinouts — REAL rows) and firmware-facing
    (pool allocations + the pin-map)."""

    expected_l1 = ()

    hv = rail("HV", 60.0)
    vbus = rail("VBUS", 24.0)
    v12 = rail("+12V", 12.0)
    v33 = rail("+3V3", 3.3)
    gnd = ground("GND")
    i2c1 = bus("I2C1", "i2c")

    solar = use(SolarInput)
    battery = use(BatteryPort)
    dcdc = use(SyncBuck)
    psu = use(SupplyChain)
    mcu = use(ChargeMcu)
    xtal = use(Resonator8M)
    flash = use(SpiFlash)
    uext = use(UextPort)
    console = use(ConsolePort)
    swd = use(SwdPort)
    temp = use(NtcSense)
    leds = use(StatusLeds)
    can = use(CanInterface)
    load = use(LoadSwitch)
    info = use(PwrInfoPort)
    loadout = use(LoadOutPort)
    mech = use(BoardHardware)

    ext = lock_group("external-interface", covers=("connector_pinout",),
                     owner="hw-team", sync_point="spin-release")
    fw = lock_group("firmware-facing",
                    covers=("pool_allocation", "pin_map"),
                    owner="fw-team", sync_point="firmware-freeze")


# ---------------------------------------------------------------------------
# layer-2 refinement (pins in datasheet vocabulary; zero L1 edits)
# ---------------------------------------------------------------------------

# the real board's firmware-facing map (v0.2.3), demand -> MCU channel
_BOARD_MAP = (
    ("dcdc.i_dcdc", ADC_UNIT["ADC12_IN1"]),
    ("dcdc.v_hv", ADC_UNIT["ADC1_IN15"]),
    ("dcdc.v_lv", ADC_UNIT["ADC1_IN12"]),
    ("load.i_load", ADC_UNIT["ADC12_IN2"]),
    ("temp.tap", ADC_UNIT["ADC1_IN11"]),
    ("load.dis", GPIO_UNIT["PB2"]),
    ("info.flag", GPIO_UNIT["PB10"]),
    ("leds.led1_sel", GPIO_UNIT["PC14"]),
    ("leds.led2_sel", GPIO_UNIT["PC15"]),
    ("leds.led1_pwm", PWM_UNIT["TIM16_CH1"]),
    ("leds.led2_pwm", PWM_UNIT["TIM17_CH1"]),
    ("psu.cp_pwm", PWM_UNIT["TIM8_CH2"]),
)

_BINDS = (
    bind("mcu", part="STM32G431CBTx"),
    bind("dcdc", part="LM5107"),
    bind("can", part="TCAN334"),
    bind("flash", part="W25Q80DVS"),
)


class MpptRevA(Refinement, of="mppt_2420_hc", emits="mppt_2420_hc_reva"):
    """Rev A as shipped (upstream v0.2.3): the full 12-row board pin-map
    author-pinned; BOTH lock groups fire at THIS emit, so every artifact
    is stamped (series A, external-interface@1, firmware-facing@1), the
    connector-pinout rows are frozen for real, and the runner retains the
    external baselines. This is the board-agreement artifact
    (rl/ga019/mppt_agreement.py measures it against the PCB golden and
    the shipped BOM CSVs)."""

    ops = _BINDS + tuple(pin(did, unit=u) for did, u in sorted(_BOARD_MAP))
    freeze = ("external-interface", "firmware-facing")
