"""late() probe — a numeric constraint bound cascaded from a parent param.

``max_mm=late("gap_mm")`` resolves against the declaring instance's params at
elaboration (semantics section 4: late() is legal in every numeric/string
constraint parameter, resolve_value already recurses). The emitted constraint
carries the RESOLVED value (6.5), not the late marker. Expected layer-1
verdict: clean.
"""

from wyred import Module, late, near, param, use
from placement_corpus.parts import PartA, PartB


class LateBound(Module, intent="placement_late"):
    expected_l1 = ()

    gap_mm = param(6.5)

    a = use(PartA)
    b = use(PartB)

    ab = near("a", "b", max_mm=late("gap_mm"))
