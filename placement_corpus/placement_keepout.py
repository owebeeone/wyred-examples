"""keepout() probe — a role kept outside a named board rule area.

The zone is a symbolic name matched exactly against a named keepout/rule area
on the realized board (a board lacking it fails closed, semantics section 3);
the listed roles' courtyards must not intersect it. Expected layer-1 verdict:
clean.
"""

from wyred import Module, keepout, use
from placement_corpus.parts import Antenna


class AntennaKeepout(Module, intent="placement_keepout"):
    expected_l1 = ()

    rf = use(Antenna)

    ant_clearance = keepout(zone="antenna_area", roles=("rf",))
