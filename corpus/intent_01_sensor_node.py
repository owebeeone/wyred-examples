"""Corpus #1 — sensor node at intent altitude.

A scope with VBUS (5 V) and a demanded +3V3 rail; a regulator ROLE bridging
them; an MCU role that is an I2C master; two sensor roles at 0x48/0x49 on the
bus. No part numbers, no pins, no allocations — layer 1 only. Expected
layer-1 verdict: clean.
"""

from wyred import Module, bus, ground, rail, use
from corpus.lib_parts import I2cMcu, Ldo, Supply, TempSensor


class SensorNode(Module, intent="intent_01_sensor_node"):
    expected_l1 = ()

    vbus = rail("VBUS", 5.0)
    v33 = rail("+3V3", 3.3)
    gnd = ground("GND")
    i2c0 = bus("I2C0", "i2c", companions=("i2c_pullup_pair",),
               i2c_speed="fast")   # the lever: fast-mode pull-up values

    supply = use(Supply, volts=5.0, rail_name="VBUS")
    reg = use(Ldo)                       # defaults: 5V in -> 3.3V on +3V3
    mcu = use(I2cMcu)
    sensor_a = use(TempSensor)           # default addr 0x48
    sensor_b = use(TempSensor, addr=0x49)
