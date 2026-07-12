"""SPICE .cir emitter unit fixture (WyredPlanSpice step 1.2).

A tiny, self-contained corpus — NOT part of the ga019 probe corpus and NOT the
step-1.3 census intent (intent_10_spice_divider). It exists only to exercise the
``build_cir`` data path end-to-end through ``wyred.emit`` / ``wyred.rebuild``:
one fully-modelled intent (emits its deck unconditionally) and one
partially-modelled intent that REQUESTS emission (emits with a confession).
"""
