"""wyred placement probe corpus (WyredPlanPlacement step 1.4).

A SEPARATE corpus package from the golden ``corpus/`` — the 107 goldens are
never touched. Every intent-marked module here declares one placement
primitive kind (near / keepout / edge / thermal / separation), plus a
composite-reuse case (two instances -> two minted constraints) and a
late()-cascaded bound; ``negative_probes.py`` holds the fail-closed cases the
driver elaborates in-process (dangling subject, unknown side, unknown net
class). The runner discovers every intent here; ``run_placement_probes.py``
emits them into a temp dir and byte-compares .l1.json + .placement.json
against the committed fixtures in ``../placement_expected/``.

These fixtures are contract-golden CANDIDATES: they are promoted to
wyred-contract/goldens/ only with the placement contract bump (single-writer
flow), never as a side effect of this corpus existing.
"""
