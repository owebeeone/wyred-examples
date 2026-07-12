"""Watchy placement demonstration intent (WyredPlanPlacement step 2.3).

``WatchyV1Placed`` SUBCLASSES the golden ``corpus.watchy_v1.Watchy`` intent and
adds nothing but placement declarations — the golden encoding (its rails,
roles, buses, demands, lock groups) is reused verbatim by inheritance, so the
107 goldens are never touched and the real-board pin-map / connectivity remain
exactly as shipped. Registering a NEW intent (``watchy_v1_placed``) keeps this
entirely outside the golden corpus census; it emits
``watchy_v1_placed.placement.json``, the *asserted* placement intent the
step-2.3 probe measures against the REAL board
(``third-party/watchy/Watchy.kicad_pcb``).

Every constraint here is one the realized Watchy board ACTUALLY satisfies
(measured with the step-2.1 extractor + step-2.2 checker; the probe reprints
the exact figures):

  * ``usb_edge``          the micro-USB connector (J2) sits on the board's
                          EAST edge — courtyard-to-outline distance within the
                          declared 1.0 mm ``edge`` tolerance (the connector
                          body slightly overhangs the outline, so the measured
                          distance is negative, well inside tol).
  * ``x40_near_mcu``      the 40 MHz crystal (Y2) abuts the ESP32-S3 (U4):
                          courtyard gap ~0 mm <= 5 mm — the oscillator-near-MCU
                          rule every layout honours for loop area.
  * ``x32_near_mcu``      the 32.768 kHz RTC crystal (Y1) is beside the MCU:
                          gap ~0.86 mm <= 3 mm.
  * ``pmu_near_battery``  the 3V3 regulator (U2) is close to the battery
                          connector (J1): gap ~5.95 mm <= 8 mm.

The role names (``usb`` / ``mcu`` / ``x40`` / ``x32`` / ``pmu`` / ``battery``)
are the golden Watchy children; the probe joins them to realized refdes through
the EXPLICIT, validated ``watchy_placement_correspondence.json`` table
(WyredPlacementSemantics §1 — exogenous board, no fuzzy matching).

The golden ``antenna`` child is a subject only in the probe's NEGATIVE battery:
the real board carries no NAMED rule area, so an antenna keepout fails closed
(PLACEMENT_GEOMETRY_MISSING) rather than passing — it is deliberately NOT
declared here (this class holds only constraints the board satisfies).

Layer-1 verdict: clean (inherited ``expected_l1 = ()``). No L1 edit, no
refinement, no freeze — a pure additive placement section over the golden
intent.
"""

from wyred import edge, near
from corpus.watchy_v1 import Watchy


class WatchyV1Placed(Watchy, intent="watchy_v1_placed"):
    # USB on the east edge (board is portrait; east = max-x outline side).
    usb_edge = edge("usb", side="east")            # tol_mm default 1.0

    # Both oscillators hug the MCU; the LDO sits by the battery connector.
    x40_near_mcu = near("x40", "mcu", max_mm=5.0)
    x32_near_mcu = near("x32", "mcu", max_mm=3.0)
    pmu_near_battery = near("pmu", "battery", max_mm=8.0)
