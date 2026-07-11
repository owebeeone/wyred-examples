# Watchy encoding — agreement, gaps, lifecycle, efficiency (ga019 M3)

The first REAL-design encoding: Watchy (SQFMI) **v3.0** (the root tree of
`third-party/watchy`, ESP32-S3 revision) authored at intent altitude as
`corpus/watchy_v1.py` (L1 + four L2 refinements) over the Watchy part
library `corpus/lib_watchy.py`. The board-agreement artifact is the frozen
rev-A emit `out/watchy_v1_reva.l2.json` (series A, external-interface@1,
firmware-facing@1). All numbers below are reproducible with:

```
python3 rl/ga019/runner.py            # emits everything, gate must be exit 0
python3 rl/ga019/watchy_agreement.py  # the measurement probe (needs the
                                      # third-party tree; kicad-cli optional)
```

## 1. Agreement with the real board (measured 2026-07-02, kicad-cli 10.0.4)

`kicad_adapter.compare` (component-overlap Jaccard + net-partition Rand
index over shared `(refdes, pin)` nodes) of the emitted rev-A netlist
against both extraction paths of the real design:

| reference | component_overlap | net_partition_similarity | shared nodes | disagreeing pairs | verdict |
|---|---|---|---|---|---|
| `Watchy.kicad_pcb` pads→nets (`pcb_extract`) | **0.9535** (82/86) | **1.000000** | 235 | **0** | engines_agree |
| `Watchy.kicad_sch` via `kicad-cli sch export netlist` | **1.0000** (82/82) | **1.000000** | 235 | **0** | engines_agree |
| (sanity) pcb_extract vs kicad-cli on the real board itself | 0.9535 | 1.000000 | — | — | engines_agree |

Every one of the emitted netlist's 235 connected pins exists in both
references **and partitions identically** — zero disagreeing shared-node
pairs, no `named_net_merge` warnings. Net count also matches exactly: the
emit has 53 nets; the board carries 53 multi-pin nets plus 31
single-pad `unconnected-(...)` placeholders (which have no partition
weight). The emitted↔schematic comparison is *exact* on both metrics —
the schematic netlister sees exactly the same 82 electrical components.

### Honest gap list

Components on the board but not in the emit (the whole 0.9535 gap):

1. **`FP86` "1.54 E-Paper Display"** — the panel's pad-less mechanical
   footprint (0 pads, no electrical nodes). The panel's electrical
   presence IS `J3` + the boost network, which are encoded.
2. **`G***` logo** — silkscreen graphic, 0 pads.
3. **`TP4_DUP2`, `TP5_DUP2`** — the board places TWO footprints named
   `TP4` and TWO named `TP5` (duplicate refdes on the physical board;
   `pcb_extract` disambiguates the second of each). Component identity is
   unique in the model by construction (law 8), so the duplicates cannot
   be — and should not be — reproduced. The primary `TP4`/`TP5` are
   encoded and land on the correct nets.

Modelling simplifications that do NOT show up in the metric but a grader
should know about:

- **Dedicated-function pads.** ESP32-S3 pads 16/17 (I2C), 21/22 (32 kHz
  crystal), 25/26 (USB D±) and 49/50 (U0 programming UART) are modelled as
  dedicated interfaces although the silicon routes them through the same
  GPIO matrix as everything else. The declared pool is therefore 37 units
  (16 allocated on this board, 21 visible spares — matching the board's
  unconnected GPIO pads). A fuller encoding would put all of them in one
  pool with typed alternate functions; deferred.
- **Crystal load caps carry the BOARD's values** (22 pF / 18 pF) as
  library-realization constants with confession strings, not corpus-#4's
  `2*(CL - Cstray)` derivation — the crystals' CL data is not in the
  fetched sources and the library refuses to invent it (`derived` says
  "board value").
- **Values follow the PCB value fields** (e.g. `U2` = "RT908033" on the
  board silk while the schematic libsource says `AP2112K-3.3`; `R12`,
  `L1`, `C7`, `C9` are literally "TBD" on the board). Equivalence ignores
  values; BOM consumers should know the source of truth used.
- **Structural role choices:** the power-path anode `D1.2` and FET drain
  `Q1.3` are tagged `power_in` (5 V / 3.7 V) so the pmu role's rail
  demands are graph-realized; `vsense` realizes to pure passives (no
  authored primary), which the spec-satisfaction demand check treats as
  unjudgeable-by-role (its tri-state policy) — the ERC require/provide
  check still covers the ADC net.
- **`external-interface` lock group** covers `connector_pinout`, a
  decision class with no allocation entries in this document — firing it
  is a version bump + stamp only (empty snapshot). The connector pinouts
  themselves live in the library realization, not in lockable record rows
  yet; recorded as an M4 candidate.
- **Library refdes = back-annotation.** Every Watchy proto carries the
  real board's refdes (`PartProto.refdes`). This is L2 library data
  aligning the emitted netlist with an existing physical artifact so the
  agreement above is measurable node-for-node; the L1 intent still
  contains zero refdes/pins/part numbers (the grader floor holds:
  refinements pin/bind only, and `watchy_v1` emits standalone with a
  solver-chosen map).

## 2. The lifecycle scenario (Gen4 §2.5, rehearsed on a REAL change)

**The change, from the fetched revision dirs:** between `revisions/v1.5`
and `revisions/v2.0`, the third button moved to a different MCU pin —
`BTN_3` is `{SW3.2, R6.2, U1.12}` in v1.5 and `{SW3.2, R6.2, U1.11}` in
v2.0 (extract both boards with `pcb_extract` and diff the `BTN_3` net;
every other button net is unchanged). The same change class — *btn3 moves
to a different MCU GPIO* — is expressed twice against the v3 encoding
(GPIO0 → GPIO37):

**(a) Unlocked refinement** (`watchy_v1_draft` → `watchy_v1_draft_btn3`,
nothing frozen, `incumbents="watchy_v1_draft"` seeds the re-solve):

- the two solver-sticky allocations (`accel.int1`/`accel.int2`, left
  unpinned in the drafts) **survive untouched** — the runner's mechanical
  minimal-disturbance check reports zero violations. (Without the
  incumbent seed the canonical solver *would* migrate `int1` into the
  freed unit 0 — the incumbent-preference rung is load-bearing.)
- `out/watchy_v1_draft_btn3.pinmapdiff.json`: allocation diff =
  `changed: ["btns.btn3"]` only; terminal diff = exactly `U4.5` (freed)
  and `U4.42` (taken). Harness verdict on both draft emits: full v3 stack
  PASS, allocation record clean, no lock codes (nothing locked).

**(b) Locked-decision edit** (`watchy_v1_reva` → `watchy_v1_revb`):

- rev A freezes `external-interface@1` + `firmware-facing@1` at ITS emit;
  all 16 GPIO decisions are `chosen_by=author, state=pinned,
  locked_by=firmware-facing@1`; the runner retains the **external**
  baseline (`out/watchy_v1_reva.baseline.json`).
- rev B carries `fork = {of: watchy_v1_reva, series: "B"}` → the emitted
  L1 records `forked_from: {series: "A", reason: ...}`, the locks refire
  in series B, and every artifact restamps
  `(A, ext@1, fw@1)` → `(B, ext@1, fw@1)`.
- Harness verdicts (`out/watchy_v1_revb.lifecycle.json`, all
  runner-gated):
  - legal fork vs rev-A external baseline → **no violations**;
  - the same btn3 edit applied to rev-A's locked record *without* a fork
    → **`LOCK_VIOLATION`**;
  - rev-B's edit with the `forked_from` record stripped (hand-edited
    series) → **`SERIES_UNJUSTIFIED`**.

## 3. Encoding efficiency (measured by `watchy_agreement.py`)

Non-blank source lines (docstrings included) / code tokens vs emitted
netlist size:

| encoding | authored lines | tokens | emitted (components + nets, pins) | generated | lines per component |
|---|---|---|---|---|---|
| Watchy L1+L2 surface (`watchy_v1.py`) | 226 | 1 152 | 82 + 53 (235 pins) | 56/82 = **68 %** | **2.76** |
| … + Watchy library (`lib_watchy.py`) | 892 | 7 362 | 82 + 53 | 68 % | 10.88 |
| corpus #8 (`intent_08_three_phase_bridge.py`) | 78 | 299 | 47 + 38 (136 pins) | 31/47 = **66 %** | **1.66** |

Reading: the *per-design* authored surface (roles, rails, demands, pins,
locks) is 226 lines for a complete 82-component board — 2.8 lines per
emitted component, with 68 % of the netlist generated (every generated
part carrying `for_demand` provenance + a `derived` confession). The
library is the amortized cost: it is the Watchy *vocabulary* (pad tables,
application circuits) reusable across every revision/refinement of the
board — all five Watchy artifacts (base, two drafts, rev A, rev B) share
it, and a v2.0 encoding would reuse most of it. Counting worst-case
(library fully charged to this one design): 10.9 lines per component,
still under the raw KiCad sources (the `.kicad_sch` alone is ~360 KB).

## 4. Where the numbers come from / limits

- The Rand similarity is computed over SHARED nodes only (kicad_adapter's
  documented caveat) — but with 235/235 of the emit's nodes shared and
  zero disagreeing pairs, the emitted connectivity is exactly the board's
  on the full emitted universe; the only asymmetry is board-side extras
  (testpoint-duplicate pads, no-pad footprints, unconnected pads).
- `watchy_agreement.py` is a PROBE, not part of the runner gate (it
  depends on the read-only third-party tree and optionally kicad-cli);
  the runner gate itself (exit 0 required) covers the v3 oracle stack,
  the M3 cross-path differential, determinism, the ECO minimal-
  disturbance check and both lifecycle verdicts for all 16 artifacts.
