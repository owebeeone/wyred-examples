"""Watchy placement demonstration corpus (WyredPlanPlacement step 2.3).

A dedicated one-intent placement corpus, sibling to ``placement_corpus/``. It
holds ONLY ``watchy_v1_placed.py`` — ``WatchyV1Placed`` SUBCLASSES the golden
``corpus.watchy_v1.Watchy`` to reuse the real Watchy encoding verbatim and add
placement declarations the realized board satisfies.

Why a separate dir rather than living inside ``placement_corpus/``: the step-1.4
probe stubs in ``placement_corpus/parts.py`` deliberately reuse the golden role
names (``WatchyMcu`` / ``WatchyPmu`` / ``UsbPort`` / ``Antenna``) to echo the
worked example. Importing the golden ``corpus.watchy_v1`` — which declares
Modules of those same names — into the SAME emit process would trip the
engine's ``DUPLICATE_MODULE`` guard (Module names are globally unique per emit).
Emitting this demo from its own corpus dir keeps ``placement_corpus/`` (step
1.4, with its committed fixtures) byte-for-byte unchanged while still reusing
the golden encoding by inheritance — the goldens are never touched.

``watchy_placement_agreement.py`` (step 2.3) emits THIS dir into a temp tree
(subprocess, ``python3 -m wyred.emit --corpus-dir placement_watchy_corpus``) to
obtain ``watchy_v1_placed.placement.json``, then measures it against the real
``third-party/watchy/Watchy.kicad_pcb`` through the validated role->refdes
correspondence table.
"""
