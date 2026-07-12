"""SPICE DC operating-point probe corpus (WyredPlanSpice step 2.3).

A SEPARATE probe corpus — NOT part of the ga019 census corpus (``corpus/``,
whose ``lib_parts.py`` and goldens are frozen) and NOT the step-1.3 census
intent (``intent_10_spice_divider``). It proves the whole Phase-2 loop on a
real power-tree shape: it mirrors ``corpus/intent_02_power_tree.py`` with
spice-modelled parts (a V-source supply, two subckt LDOs whose output is set
by a feedback divider inside the model, resistive loads, and the generated
input/output decoupling caps auto-mapped to C cards), so ngspice's DC
operating point can be graded against the declared rails.

Two intents:

* ``spice_power_tree`` — the POSITIVE: every rail sits on its declared
  voltage (+3V3 = 3.3 V, +5V = 5.0 V, VIN = 12.0 V); the op-oracle is clean.
* ``spice_power_tree_bad`` — the committed NEGATIVE (lobotomy-proof): the
  3.3 V regulator's model carries a WRONG feedback divider, so its +3V3 node
  sits off-rail while the L2 still declares 3.3 V -> ``SPICE_RAIL_OFF`` MUST
  fire, and MUST be that run's ONLY rail finding. If it does not fire, the
  probe fails.

Driven by ``wyred-examples/run_spice_probe.py`` (a gate-wired probe, invoked
by ``run_gate.py`` whenever ngspice is available). This corpus emits ONLY its
own ``.cir`` decks into a probe-private tree; it never lands artifacts in the
main ``out/`` and never touches the frozen ga019 goldens.
"""
