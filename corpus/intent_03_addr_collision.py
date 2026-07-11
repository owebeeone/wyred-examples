"""Corpus #3 — the address collision, caught at LAYER 1.

Three sensor roles on one bus, two of them at 0x48. This is an intent-level
static error: it never reaches binding. The document still emits (layer 1 is
scoreable standalone); the oracle's verdict is the point. Expected verdict:
ADDR_COLLISION.
"""

from wyred import Module, bus, ground, rail, use
from corpus.lib_parts import I2cMcu, Supply, TempSensor


class AddrCollision(Module, intent="intent_03_addr_collision"):
    expected_l1 = ("ADDR_COLLISION",)

    v33 = rail("+3V3", 3.3)
    gnd = ground("GND")
    i2c0 = bus("I2C0", "i2c")

    supply = use(Supply)
    mcu = use(I2cMcu)
    s1 = use(TempSensor)                 # 0x48 (default)
    s2 = use(TempSensor)                 # 0x48 again — the collision
    s3 = use(TempSensor, addr=0x49)
