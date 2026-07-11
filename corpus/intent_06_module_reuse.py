"""Corpus #6 — a reusable composite module instantiated twice, drawing its
rail from the enclosing scope.

``SensorWithDecoupling`` is a COMPOSITE that is-a Module (closure, law 4):
it wraps a TempSensor and cascades its own params into the child via
``late()`` injection (law 3). Instantiated twice with only the deviation
stated (s2's address); both instances' power demands satisfy from the ROOT
scope's +3V3 rail (the cascade). Identity is minted per instance path —
s1.sensor / s2.sensor can never collide. Expected verdict: clean.
"""

from wyred import Module, bus, ground, late, param, rail, use
from corpus.lib_parts import I2cMcu, Supply, TempSensor


class SensorWithDecoupling(Module):
    """The reusable module role: a sensor plus its declared decoupling
    companion (carried on the sensor's power demand), drawing power from
    whatever compatible rail the enclosing scope provides."""

    kind = "sensor_module"
    addr = param(0x48)
    supply_volts = param(3.3)
    sensor = use(TempSensor, addr=late("addr"),
                 supply_volts=late("supply_volts"))


class SensorPair(Module, intent="intent_06_module_reuse"):
    expected_l1 = ()

    v33 = rail("+3V3", 3.3)
    gnd = ground("GND")
    i2c0 = bus("I2C0", "i2c", companions=("i2c_pullup_pair",))

    supply = use(Supply)
    mcu = use(I2cMcu)
    s1 = use(SensorWithDecoupling)            # 0x48 by default
    s2 = use(SensorWithDecoupling, addr=0x49)  # say only the deviation
