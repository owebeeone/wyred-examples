"""Fail-closed placement probes — the load-error cases (the R16/R25 lesson:
every structured code must actually fire, or a defect hides in the gap).

These are deliberately NOT intent-marked: the subprocess emit imports this
module (declaration = registration) but never elaborates them, so it stays
green while carrying the negatives. ``run_placement_probes.py`` elaborates each
one IN-PROCESS and asserts its structured ModellerError code fires — a
placement subject / side / net class that names nothing must be a compose-time
load error, never a silently unverifiable constraint reaching the checker.
"""

from wyred import (Module, edge, ground, near, rail, separation, use)
from placement_corpus.parts import MainsPsu, PartA, PartB, UsbPort


# Each entry: (module class, the ModellerError code the driver must observe).
# The driver imports NEGATIVE_PROBES and elaborates each class, asserting the
# code. Kept next to the classes so a new negative can only be added WITH its
# expected code.
class DanglingNearSubject(Module):
    """near() names a role that is not a declared child -> dangling subject."""

    a = use(PartA)
    b = use(PartB)
    bad = near("a", "ghost", max_mm=5.0)


class UnknownEdgeSide(Module):
    """edge() names a side outside the closed {north,south,east,west} enum."""

    usb = use(UsbPort)
    bad = edge("usb", side="up")


class UnknownSeparationNetclass(Module):
    """separation() names a net class that is no declared rail/ground."""

    vac_l = rail("VAC_L", 230.0)
    gnd = ground("GND")
    psu = use(MainsPsu)
    bad = separation("VAC_L", "SELV", min_mm=6.0)


NEGATIVE_PROBES = (
    (DanglingNearSubject, "PLACEMENT_DANGLING_SUBJECT"),
    (UnknownEdgeSide, "PLACEMENT_BAD_SIDE"),
    (UnknownSeparationNetclass, "PLACEMENT_UNKNOWN_NETCLASS"),
)
