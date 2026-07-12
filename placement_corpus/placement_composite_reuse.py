"""Composite-reuse probe — one near() declared once, minted per instance.

``ProxPair`` declares a single near() over its two children; the intent uses
two ProxPair instances. The engine namespaces the subjects by instance path
and mints the constraint id from it, so ONE declaration yields TWO independent
constraints (left.ab, right.ab) with subjects (left.a, left.b) and (right.a,
right.b) — the mutual_exclusion declare-once/mint-per-instance precedent.
Expected layer-1 verdict: clean.
"""

from wyred import Module, near, use
from placement_corpus.parts import PartA, PartB


class ProxPair(Module):
    a = use(PartA)
    b = use(PartB)

    ab = near("a", "b", max_mm=5.0)


class CompositeReuse(Module, intent="placement_composite_reuse"):
    expected_l1 = ()

    left = use(ProxPair)
    right = use(ProxPair)
