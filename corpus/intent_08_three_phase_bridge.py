"""Corpus #8 — the stretch discriminator: a three-phase bridge from a module
ladder (leg -> half-bridge -> three-phase bridge).

* ``BridgeLeg`` demands one PWM command channel (symbolic — WHICH of the
  MCU's 6 channels drives which leg is the engine's allocation) and 12V
  gate-drive power.
* ``HalfBridge`` composes two legs and declares its mutual-exclusion
  invariant ONCE over module-relative references ("hs.gate" vs "ls.gate",
  commanded by "hs.cmd"/"ls.cmd"); the engine namespaces the declaration per
  instance, so three bridges mint three invariants.
* ``ThreePhaseBridge`` composes three half-bridges and brings its own power
  island scope: VBUS48/+12V rails and the PGND power-return ground live in
  the island; the root's +3V3 cascades in from outside (nearest-wins).
  Each island rail carries its own AUTHORED supply role (48V bus source,
  12V gate-drive source) so every emitted power net has a real power_out
  driver — a declared rail is never an implicitly-supplied one.
* The gate-drive return is ``Ground(role="power")`` bonded to GND at an
  AUTHORED star point (bond star1) — never an implicit merge. (Ground-role
  ERC is soft this generation.)
* The 6 PWM demands exactly consume the 6-channel pool: the allocation
  record shows the full deterministic bijection; the firmware-facing lock
  group is declared up front. Expected verdict: clean.
"""

from wyred import Module, bond, demand, ground, late, lock_group, \
    mutual_exclusion, param, provide, rail, use
from corpus.lib_parts import PwmMcu, Supply


class BridgeLeg(Module):
    """One switch position: a PWM command in, a gate-drive supply, and the
    abstract signals the interlock invariant anchors on — both DECLARED:
    ``cmd`` is the demand, ``gate`` is a provide, so every invariant signal
    label has a declared existence (M1 deferral closed: the engine rejects
    an undeclared final label as INVARIANT_UNKNOWN_SIGNAL).

    The M2 binding of a leg is MULTI-PART (Gen4 section 3, #8: "bind
    MOSFETs/driver/logic parts"): a MOSFET plus its gate driver, both
    authored parts of this role. The declared companions are what that
    binding EXPANDS: decoupling on the 12V drive supply plus the bootstrap
    cap+diode network per gate driver (law 7 — the generator fills declared
    holes only)."""

    kind = "bridge_leg"
    gate_volts = param(12.0)
    cmd = demand("pwm")
    gate = provide("gate_drive")
    gate_pwr = demand("power", volts=late("gate_volts"),
                      companions=("decoupling_cap", "bootstrap"))


class HalfBridge(Module):
    """Two legs + the never-both-on interlock, declared ONCE and minted per
    instance by the engine."""

    kind = "half_bridge_module"
    bus_volts = param(48.0)
    vbus = demand("power", volts=late("bus_volts"))
    hs = use(BridgeLeg)
    ls = use(BridgeLeg)
    interlock = mutual_exclusion(subjects=("hs.gate", "ls.gate"),
                                 inputs=("hs.cmd", "ls.cmd"))


class ThreePhaseBridge(Module):
    """The power island: brings its own rails, their SOURCES, and the
    power-return ground; the three half-bridges resolve against them by the
    scoped cascade. The bus/drive supplies are authored roles of the island
    (their returns land on PGND, the island's nearest ground), so the
    VBUS48/+12V power nets are driven, never dangling declarations."""

    kind = "three_phase_bridge"
    vbus48 = rail("VBUS48", 48.0)
    v12 = rail("+12V", 12.0)
    pgnd = ground("PGND", role="power")
    bus_src = use(Supply, volts=48.0, rail_name="VBUS48")
    drv_src = use(Supply, volts=12.0, rail_name="+12V")
    bridge1 = use(HalfBridge)
    bridge2 = use(HalfBridge)
    bridge3 = use(HalfBridge)


class BldcDrive(Module, intent="intent_08_three_phase_bridge"):
    expected_l1 = ()

    v33 = rail("+3V3", 3.3)
    gnd = ground("GND")
    star = bond("star1", "GND", "PGND")

    supply = use(Supply)
    mcu = use(PwmMcu)                    # pool mcu.pwms, 6 channels
    drive = use(ThreePhaseBridge)

    fw = lock_group("firmware-facing", covers=("pool_allocation", "pin_map"),
                    owner="fw-team", sync_point="firmware-freeze")
