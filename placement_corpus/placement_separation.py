"""separation() probe — a minimum clearance between two declared net classes.

The two classes are DECLARED rail/ground names (design vocabulary, validated
against the L1 vocabulary — not namespaced role ids). v0 metric is clearance
over pads+zones; creepage is deferred (semantics section 3). This mirrors the
motivating Tinkerforge EVSE mains/SELV split. Expected layer-1 verdict: clean.
"""

from wyred import Module, ground, rail, separation, use
from placement_corpus.parts import MainsPsu


class MainsSelvSeparation(Module, intent="placement_separation"):
    expected_l1 = ()

    vac_l = rail("VAC_L", 230.0)
    gnd = ground("GND")

    psu = use(MainsPsu)

    mains_selv = separation("VAC_L", "GND", min_mm=6.0)
