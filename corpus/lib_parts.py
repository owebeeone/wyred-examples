"""Shared part/role vocabulary for the probe corpus.

Every class is a plain ``Module`` (closure: each composes anywhere), fully
defaulted (law 2 — zero-arg instantiable), parameterized with ``param`` +
``late`` injection (law 3 — say only the non-default). Declaring a class
here registers it; the corpus intents compose these with ``use()``.

Companion declarations (``companions=...``) are the demand-driven generation
hooks (law 7): declared NOW so layer-1 documents carry them; the M2
elaborator fills them.
"""

from wyred import Module, demand, late, param, pool, provide


class Supply(Module):
    """A power source driving one design rail. Defaults exemplify a +3V3
    source; deviations are stated per use (``use(Supply, volts=5.0,
    rail_name="VBUS")``)."""

    kind = "supply"
    volts = param(3.3)
    rail_name = param("+3V3")
    out = provide("power", volts=late("volts"), rail=late("rail_name"))


class Ldo(Module):
    """A regulator role bridging an input rail to the rail it drives."""

    kind = "regulator"
    vin_volts = param(5.0)
    vout_volts = param(3.3)
    rail_name = param("+3V3")
    vin = demand("power", volts=late("vin_volts"))
    vout = provide("power", volts=late("vout_volts"), rail=late("rail_name"),
                   companions=("input_cap", "output_cap"))


class Mcu(Module):
    """The base MCU role: one supply demand with a declared decoupling
    companion. Peripheral flavors subclass it (a subclass is still the ONE
    Module base — pools/capabilities layer on by declaration)."""

    kind = "mcu"
    supply_volts = param(3.3)
    pwr = demand("power", volts=late("supply_volts"),
                 companions=("decoupling_cap",))


class I2cMcu(Mcu):
    """An MCU that is an I2C master."""

    i2c = provide("i2c_master")


class UartMcu(Mcu):
    """An MCU providing a POOL of declared-equivalent UARTs. The pool name
    is minted from the instance path ("mcu.uarts"); the typed port signature
    of one unit derives from the uart concept (tx:out, rx:in)."""

    uart_count = param(3)
    uarts = pool("uart", units=late("uart_count"))


class PwmMcu(Mcu):
    """An MCU providing a pool of PWM channels — which channel drives which
    consumer is the ENGINE's allocation, never the author's."""

    pwm_count = param(6)
    pwms = pool("pwm", units=late("pwm_count"))


class TempSensor(Module):
    """An I2C temperature sensor role: power (with decoupling companion) +
    an addressed attachment to a named I2C bus."""

    kind = "sensor"
    addr = param(0x48)
    bus_name = param("I2C0")
    supply_volts = param(3.3)
    pwr = demand("power", volts=late("supply_volts"),
                 companions=("decoupling_cap",))
    i2c = demand("i2c", bus=late("bus_name"), i2c_addr=late("addr"))


class UartPeripheral(Module):
    """A peripheral demanding one UART — symbolically ("a uart"), never a
    unit name; the ladder decides (allocation or escalation)."""

    kind = "uart_device"
    supply_volts = param(3.3)
    pwr = demand("power", volts=late("supply_volts"))
    uart = demand("uart")


class Load(Module):
    """A generic rail load."""

    kind = "load"
    volts = param(3.3)
    pwr = demand("power", volts=late("volts"))


class Crystal(Module):
    """An oscillator source; binding it at M2 expands the declared load-cap
    companions."""

    kind = "crystal"
    osc = provide("oscillator", companions=("load_cap", "load_cap"))
