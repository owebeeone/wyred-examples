# MPPT 2420 HC encoding — agreement, gaps, locks, efficiency (ga019 M4)

The FLAGSHIP encoding: the Libre Solar **MPPT 2420 HC** (24 V / 20 A solar
charge controller, upstream `b1c11fe` / v0.2.3, the tree at
`third-party/libre-solar-mppt-2420-hc`) authored at intent altitude as
`corpus/mppt_2420_hc.py` (L1 + one L2 refinement) over the MPPT part
library `corpus/lib_mppt.py`. The board-agreement artifact is the frozen
rev-A emit `out/mppt_2420_hc_reva.l2.json` (series A,
external-interface@1, firmware-facing@1). All numbers below are
reproducible with:

```
python3 rl/ga019/runner.py           # emits everything, gate must be exit 0
python3 rl/ga019/mppt_agreement.py   # the measurement probe (needs the
                                     # read-only third-party tree)
```

## 1. Agreement with the real board (measured 2026-07-02)

This board has **one** machine-readable connectivity denotation: the
schematic sheets are **legacy EESchema v4 text** (readable, but kicad-cli
cannot netlist them headlessly — `kicad_adapter.sch_netlist` refuses `.sch`
by design), so the LVS golden is `pcb_extract` on
`kicad/mppt-2420-hc.kicad_pcb`. The **shipped BOM CSVs** serve as the
second, independently-authored denotation (component set + values).

### 1.1 vs the PCB golden (`kicad_adapter.compare`)

| metric | value |
|---|---|
| component_overlap (Jaccard) | **0.9826** (169 / 172) |
| net_partition_similarity (Rand over shared nodes) | **1.000000** |
| shared (refdes, pin) nodes | **414** (= ALL of the emit's connected pins) |
| disagreeing shared-node pairs | **0** |
| `named_net_merge` warnings | 0 |
| verdict | engines_agree |

Net count matches exactly: the emit has **94 nets**; the board carries 94
multi-pin nets plus 5 single-pad `Net-(J4-Pad6)`-style NC placeholders
(no partition weight). Every one of the emit's 414 nodes exists on the
board and partitions identically.

### 1.2 Honest gap list (the whole 0.9826 gap + node asymmetry)

Components on the board but not in the emit:

1. **`F1` (25 A plug-in fuse)** — a BOM line item whose footprint has **0
   pads** (`LibreSolar:NULL`); its electrical presence IS the fuse holder
   `XF1`, which is encoded on the correct nets.
2. **`LOGO1`, `LOGO2`** — silkscreen graphics, 0 pads.

Board nodes not in the emit (the 5-node asymmetry): `J4.6`, `J4.8`,
`J5.6`, `J5.8` (RJ45 positions the schematic marks NoConn) and `U7.5`
(TCAN334 SHDN, NoConn). These pads sit alone on single-pad nets on the
board; the emit carries the same pins as **unwired terminals** (visible,
never dropped), which is the same electrical statement — a single-pad net
has no connectivity content.

### 1.3 vs the shipped BOM CSVs (the second denotation)

| metric | value |
|---|---|
| BOM electrical line items / units | 62 / 141 (+ 5 mechanical lines / 13 units) |
| BOM coverage (BOM refdes reproduced in the emit) | **140 / 141 = 0.9929** |
| refdes-set Jaccard (emit vs BOM universe) | 140 / 170 = 0.8235 |
| per-refdes value agreement | **138 / 140** |

Enumerated, confessed:

- **BOM-only refdes:** `F1` only (the pad-less plug-in fuse above).
- **Emit-only refdes:** the 22 testpoints `TP1..TP22` (bare pads — the
  shipped BOM deliberately omits them) and the 7 board-hardware items
  `MK1-MK4`, `FID1-FID3` (encoded as the `mech` role, pads on no net,
  exactly like the board; the mechanical BOM CSV lists screws/spacers/
  heatsink with no refdes — not netlist objects).
- **The 2 value disagreements are the BOARD's, not the encoding's** —
  `C1`/`C2` = 390µF in the PCB value fields vs 560µF in BOM+schematic
  (the fields lag the shipped BOM after the upstream v0.2.x value
  updates). The encoding follows the **PCB value fields** (the LVS
  golden is the agreement artifact) on ALL 169 components — a full
  sweep finds zero emit values deviating from the board's fields — and
  the C1/C2 discrepancy is surfaced verbatim by the probe AND confessed
  in the two parts' own `derived` strings, never reconciled silently.
  **Correction (M4 review):** an earlier draft of this section claimed
  4 disagreements (adding `R16`, `R25`) and attributed all of them to
  stale PCB fields — that was FALSE for R16/R25: the PCB field, the
  schematic and the BOM CSV all agree on `R16` = 10k and `R25` = 1k,
  and the library had shipped invented 1k/2.2k values with no
  confession. The emit now carries the board's 10k/1k; C1/C2 is the
  whole remaining (genuine, confessed) discrepancy. Equivalence/
  agreement metrics ignore values.

### 1.4 Modelling simplifications that do NOT show in the metrics

- **Pools sized to the board's used channel sets.** The MCU declares
  adc(5) / gpio(4) / pwm_ch(3) pools — the units this board's telemetry,
  indicators and charge pump actually contend for. The silicon has more
  ADC-capable pins, but on this board **every one of the 48 pads is
  wired** to a dedicated function, so there are no unconnected spare pads
  to keep visible (unlike Watchy's 21 spares; `pool_spares` is honestly
  empty). A fuller encoding would declare the full alternate-function
  matrix with typed alternates; deferred — the same class of
  simplification as Watchy's dedicated-pad GPIO pool (ratification queue).
- **No mutual-exclusion invariant on the PWM pair.** The #8 half-bridge
  lineage carries a hardware-interlock invariant whose lowering
  SYNTHESIZES real gates; this board has none (the LM5107 has independent
  HI/LI inputs — shoot-through protection is firmware dead-time), and
  inventing interlock gates would falsify the netlist. The never-both-high
  guarantee is therefore firmware's on this board; recorded as a
  deliberate non-use of the invariant machinery, not an omission.
- **The #8 lineage, generalized.** The power stage is the leg→half-bridge
  shape with ONE dual-channel driver part, so it binds as a single
  multi-part `mppt_sync_buck` role (driver + both FETs + the
  reverse-polarity return leg + gate/bootstrap/snubber networks) instead
  of two per-leg driver bindings — the board's actual structure.
- **The solar return is not a ground.** `DCDC_HV-` is modelled as the
  `hv_return` interface (solar port ↔ reverse-polarity FET drain), joined
  to GND only through Q3's channel — the board's topology; no silent
  rail/ground merge (and `named_net_merge` stays quiet).
- **Structural role choices:** power-path pins are tagged `power_in` at
  the four nominals (HV=60 V, VBUS=24 V battery bus, +12 V, +3V3) so every
  rail demand is graph-realized; `VDDA`/`VREF+` are MCU-realization nets
  (fed through R40 / the internal VREFBUF), not design rails — rail names
  stay design vocabulary (the pin-vocabulary guard forbids `VDDA` as a
  rail name, correctly).
- **Value/derivation confessions** carried per generated part
  (`attrs.derived`), incl. the two bulk caps whose PCB-vs-BOM value
  discrepancy is confessed in the string itself.

## 2. Locks — the external-interface freeze now covers REAL rows (M3 carry-item closed)

Rev A fires BOTH groups at its emit; every artifact is stamped
`(A, external-interface@1, firmware-facing@1)`:

- **firmware-facing@1** pins all **12 allocation rows** (5 adc + 4 gpio +
  3 pwm_ch), `chosen_by=author, state=pinned` — the board's firmware map,
  pinned in datasheet vocabulary (`ADC_UNIT["ADC1_IN15"]`, …). The base
  intent `mppt_2420_hc` emits standalone with the SAME 12 demands 100%
  `chosen_by=solver, state=sticky` (and the solver's canonical map differs
  from the board's on 9 of 12 rows — the author-pin rung is load-bearing,
  the L1 is a genuine intent, not a transcription).
- **external-interface@1** freezes **42 connector-pinout rows** — every
  pin of J1 (solar), J2 (battery), J3 (load), J4/J5 (CAN RJ45), J6
  (peripheral power), J7 (UEXT), P1 (console), SWD1 — as real
  `(connector, pin, net, locked_by)` record rows persisted in the alloc
  artifact, the records path, AND the runner-retained external baseline
  (`out/mppt_2420_hc_reva.baseline.json`). The runner gates on
  `paths.check_connector_locks`: clean vs its own baseline, a doctored
  row → `CONNECTOR_LOCK_VIOLATION`, a hand-edited series →
  `CONNECTOR_SERIES_UNJUSTIFIED` (out/mppt_2420_hc_reva.connlock.json,
  runner-gated; the Watchy rev-A/rev-B artifacts now carry 34 real rows
  each through the same gate, incl. the legal-fork path). Firing a
  connector_pinout-covering group over zero rows is now a structured
  load error (`FREEZE_NO_ROWS`) — the M3 empty-snapshot handshake is
  rejected, not just improved.
- **Design note (for ratification):** the read-only harness materializes
  only `pool_allocation` in allocation snapshots (its documented stance:
  other decision classes diff at their own emit points), so the connector
  rows live in the alloc/records artifacts and the extended external
  baseline, with the gate implemented wyred-side
  (`paths.check_connector_locks`) mirroring `check_lock_violations`
  semantics, plus cross-path oracle rules with committed counter-probes
  in the runner battery: `XPATH_CONNECTOR_NET` (every row's net AND
  function label must match the netlist terminal, every connector node
  must have a row, a phantom row fires) and `XPATH_CONNECTOR_LOCK`
  (M4-review P3 closure — every row's `locked_by` must agree with the
  record's OWN fired connector_pinout lock groups, so stripping or
  forging a row's lock status crosschecks dirty from disk; the same
  closure extends `XPATH_ALLOC_MISMATCH` to the FULL allocation-row
  payload — state/chosen_by/locked_by, pin-map vs records — and adds
  `XPATH_RECORDS_L1`, anchoring the records path's l1-sourced
  provenance fields, `forked_from` included, to the emitted layer-1
  document).
- **Row-universe note (for ratification):** connector-pinout rows cover
  `kind == "connector"` components only. `XF1` (the battery fuse
  holder) and `JP1` (the CAN-termination jumper) are
  external-interface-adjacent hardware OUTSIDE that row universe —
  their pads are cross-checked like any other netlist node but their
  pinout is not frozen by `external-interface@1`. Defensible (neither
  is an ICD connector a mating harness is designed against), but it is
  a stance the queue records (README ratification item 13).

## 3. Encoding efficiency (measured by `mppt_agreement.py`)

| encoding | authored lines | tokens | emitted (components + nets, pins) | generated | lines per component |
|---|---|---|---|---|---|
| MPPT per-design surface (`mppt_2420_hc.py`: L1 + 1 refinement) | **237** | 1 193 | 169 + 94 (414 pins) | 126/169 = **75 %** | **1.40** |
| … + MPPT library (`lib_mppt.py`) | 1 196 | 10 755 | same | 75 % | 7.08 |
| (Watchy, M3, for comparison) | 226 | 1 152 | 82 + 53 (235 pins) | 68 % | 2.76 |

Reading: a complete, real, lock-governed **169-component power board is
237 authored lines** — roles, rails, one bus, three pools, one 12-row
board pin-map, two lock groups — **1.40 lines per emitted component**
(half Watchy's, on a 2× board: the thesis scales the right way), with
**75 % of the netlist generated**, every generated part carrying
`for_demand` provenance and a `derived` confession. The one-time library
cost (959 lines of pad tables + application circuits, back-annotation
confessed) is the amortized vocabulary; even fully charged to this one
design (7.08 lines/component) the encoding is a fraction of the raw
sources (~5 600 lines of legacy `.sch` + a 1.16 MB `.kicad_pcb` vs the
237-line maintained surface).

## 4. Carry-items from M3 — closure status

1. **Pin-map disk honesty** — CLOSED. The resolver persists the
   allocation-wiring view in the alloc artifact (`alloc.json["wiring"]`);
   `build_pinmap` consumes it from disk, and the runner now rebuilds
   **bom, pinmap AND records** from the on-disk `l2/alloc/l1` artifacts
   and byte-compares, per emit (a non-identical rebuild is a gated
   failure).
2. **connector_pinout as real lockable rows** — CLOSED (section 2).
3. **audit_manifest current** — DONE: `audit.manifest.json` now covers
   `rl/harness` (19 files), `third-party/watchy` (132) and
   `third-party/libre-solar-mppt-2420-hc` (25); `--check` passes.

## 5. Regression + determinism (the gate)

- `python3 rl/ga019/runner.py` → **exit 0**, `RESULT: PASS (18
  artifact(s), 0 failure(s))`; law-2 sweep 63/63 modules zero-arg
  instantiable; counter-probe battery 26/26 fired (13 XPATH codes,
  incl. the connector-row probes and the M4-review P3 battery:
  lock-status forge/strip on both the pin-map and records paths,
  connector `locked_by` strip/forge, function rewrite, records-side
  `forked_from` forgery, stamp-vs-lock-group desync).
- Cross-run determinism: aggregate sha256 over all 107 `out/*.json`
  (one hash over relative-path + bytes, sorted filename order)
  identical across two fresh invocations
  (`7dae6d60a209bb0adfc39651737f541c8cbd13023ac918763d495ba6222e4946`).
- The agreement probe is NOT part of the gate (it needs the read-only
  third-party tree); the gate covers the full v3 oracle stack, the
  cross-path differential (now incl. connector rows), disk-rebuild
  honesty, the allocation/lock/lifecycle checks and the connector-lock
  counter-probes for all 18 artifacts.

## 6. Where the numbers come from / limits

- The Rand similarity is computed over SHARED nodes only
  (kicad_adapter's documented caveat) — but with 414/414 of the emit's
  nodes shared and zero disagreeing pairs, the emitted connectivity is
  exactly the board's on the full emitted universe; the only asymmetry
  is 3 pad-less board footprints and 5 single-pad NC placeholders.
- There is no second CONNECTIVITY engine for this board (legacy `.sch`);
  the BOM CSVs are a component-set/value denotation only. The
  cross-engine sanity Watchy had (pcb vs kicad-cli) is therefore not
  available here — recorded as a structural limit of the source, not of
  the method.
- n=2 real boards now (Watchy 82 comps / MPPT 169 comps); the efficiency
  thesis has a two-point scale trend, not yet a distribution.
