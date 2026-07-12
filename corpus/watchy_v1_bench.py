"""Watchy bench probe — test declarations over the real Watchy intent.

WyredPlanTestplan step 1.4. A NEW intent root (``watchy_v1_bench``) that
REUSES the Watchy v3.0 design by subclassing its intent class and adds the
``expect_*`` test vocabulary. The reused design is byte-identical to
``watchy_v1`` (same roles / rails / buses / allocation); the ONLY new artifact
this intent produces is ``watchy_v1_bench.testplan.json`` — a probe, NOT a
golden (goldens change only by contract event; the artifacts land in ``out/``
and are not added to ``wyred-contract/goldens/``).

The four declarations exercise every honestly-groundable check on the real
board's testpoints (``corpus/lib_watchy.py`` realizes DebugTaps as TP1–TP7):

  * ``rail_3v3`` — ``expect_rail`` on ``+3V3`` with an omitted nominal
    (derived one-way from the L1 rail declaration, 3.3 V — RATIFY-2) and a
    ±5 % band (RATIFY-1). Binds the +3V3 tap (TP4) and the required
    ground-reference tap (TP5). This is the ProposalTestplanContract section 5
    worked example (nominal 3.3, low 3.135, high 3.465).
  * ``i2c_accel`` — ``expect_i2c_scan`` on ``I2C0`` with omitted addresses:
    the expected set derives from the bus's L1 demand attachments (the
    BMA423's ``i2c_addr`` 0x18 → ``[24]``, exact-set — RATIFY-6). Binds the
    SCL/SDA taps (TP6/TP7).
  * ``batt_current`` — ``expect_current`` on ``+BATT``: a one-sided upper
    bound in the ``active`` operating state (RATIFY-4). No testpoint needed —
    the probe method (shunt / supply readout) is a bench-card matter.
  * ``prog_signal`` — ``expect_signal`` on the programming-UART tap demand
    ``debug.prog`` (realized as TP1/TP2): the ESP32-S3 ROM bootloader
    signalling rate with an RC-class percent tolerance (RATIFY-5,
    ``freq_tol_pct``). Duty is data-dependent on a UART and so is NOT declared
    here (no fabricated hardware expectation); the ``freq_tol_ppm`` (crystal)
    and ``duty_tol_pts`` paths are exercised in the probe-driver fixtures
    instead — no fabricated testpoints.
"""

from wyred import (expect_current, expect_i2c_scan, expect_rail,
                   expect_signal)
from corpus.watchy_v1 import Watchy


class WatchyBench(Watchy, intent="watchy_v1_bench"):
    """Watchy v3.0 plus its bench testplan. Subclassing inherits the whole
    intent (rails, buses, roles, lock groups); the added ``expect_*`` markers
    ride on the EmitResult and never touch the layer-1 document — so
    ``watchy_v1_bench.l1.json`` (and every other non-testplan artifact) is
    byte-identical to ``watchy_v1``'s, and only the testplan is new."""

    rail_3v3 = expect_rail("+3V3", tol_pct=5)
    i2c_accel = expect_i2c_scan("I2C0")
    batt_current = expect_current("+BATT", max_ma=150.0, state="active")
    prog_signal = expect_signal("debug.prog", freq=115200.0,
                                freq_tol_pct=2.0)
