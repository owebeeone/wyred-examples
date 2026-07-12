"""The WyredPlacementSemantics section 5 worked example (edge + near).

This is the fixture pair the emitter must reproduce byte-for-byte: an intent
declaring one edge() and one near() at the root, over three roles. The
.placement.json carries both constraints (sorted by minted id: near_pmu_mcu
before usb_edge), each with its declaring module/instance, namespaced
subjects, and resolved params (edge's tol_mm shows its declared 1.0 default
verbatim). Expected layer-1 verdict: clean.
"""

from wyred import Module, edge, ground, near, rail, use
from placement_corpus.parts import UsbPort, WatchyMcu, WatchyPmu


class UsbAtEdge(Module, intent="placement_example"):
    expected_l1 = ()

    v33 = rail("+3V3", 3.3)
    gnd = ground("GND")

    usb = use(UsbPort)
    pmu = use(WatchyPmu)
    mcu = use(WatchyMcu)

    usb_edge = edge("usb", side="south")          # tol_mm default 1.0
    near_pmu_mcu = near("pmu", "mcu", max_mm=8.0)
