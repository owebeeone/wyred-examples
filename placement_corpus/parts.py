"""Minimal stub parts for the placement probe corpus.

Placement is an L1-only assertion whose measurement is entirely checker-side
(Phase 2). A placement SUBJECT only needs to name a declared role (a module
instance) at layer 1 — the footprint/courtyard/pad geometry the checker reads
lives on the realized board, not in the intent. So these parts are deliberately
minimal: they exist to be named as roles, nothing more. Keeping them empty
keeps each probe intent clean at layer 1 (no unresolved demands) and its
.l1.json fixture small.
"""

from wyred import Module


class UsbPort(Module):
    """A USB connector role (the edge() subject in the worked example)."""


class WatchyPmu(Module):
    """A power-management role (a near() subject in the worked example)."""


class WatchyMcu(Module):
    """An MCU role (a near() subject in the worked example)."""


class Antenna(Module):
    """An RF role — the keepout() subject (kept clear of a rule area)."""


class PowerRegulator(Module):
    """A regulator role — the thermal() subject (needs copper spreading).

    Named to a role kind (``power_regulator``) with no part-library builder:
    these stubs bind no part (placement is L1-only), so the kind must not
    collide with a real builder like ``regulator``.
    """


class MainsPsu(Module):
    """A mains PSU role — present so the separation() intent has a role."""


class PartA(Module):
    """A generic role, reused by the composite-reuse and late() probes."""


class PartB(Module):
    """A second generic role, paired with PartA under near()."""
