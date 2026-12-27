# wyred-examples — reference designs, real-board encodings (Watchy, MPPT), exogenous ground truths. Doubles as the integration test bed.

## The end-to-end gate (BUILT)

`run_gate.py` recomposes ga019's "emit, then verify everything" at the
PROCESS level per `dev-docs/RunnerSplit.md` — four subprocess stages over
the shared artifact directory `./out`, failing on the first nonzero exit,
no imports across the engine/harness fence:

    python3 run_gate.py            # [--corpus-dir DIR] [--out DIR]

1. **emit** — `python3 -m wyred.emit --corpus-dir corpus --out out`
2. **gate** — `../wyred-harness/harness/gate.py --tree out --corpus-dir
   corpus` (determinism, L1 oracle, v3 stack, cross-path differential,
   26-probe XPATH counter-battery + lobotomy verdict)
3. **audit** — `python3 -m wyred_audit --tree out --corpus-dir corpus
   --engine-src ../wyred` (rebuild honesty — whole-corpus re-emit AND
   from-primaries via `python3 -m wyred.rebuild` — external-baseline
   re-derivation + tamper gates, lifecycle/connlock/ECO-pinmapdiff
   re-derivation, engine crosscheck)
4. **board-agreement probes, GATE-WIRED** (the R16/R25 lesson:
   out-of-gate probes are where defects live) — `watchy_agreement.py`
   and `mppt_agreement.py` run against the fresh `out/` whenever the
   third-party ground-truth tree is present, and each FAILS the run
   unless the agreement it measures meets its recorded floors
   (Watchy: component overlap >= 0.9535, net-partition 1.000000, 0
   disagreeing shared-node pairs; MPPT: component overlap >= 0.9826,
   net-partition 1.000000, 0 disagreeing pairs — the floors live in the
   probe scripts, next to what they measure). If the tree is absent the
   probes are SKIPPED with a loud warning naming exactly what was not
   verified — never silently.

The probes resolve their inputs relative to this repo: the third-party
tree via `$WYRED_THIRD_PARTY` else `../third-party` (the same pattern as
`wyred-harness/harness/pcb_extract.py`), the harness adapters via
`$WYRED_HARNESS_SRC` else `../wyred-harness/harness`, and the emitted
artifacts via `$WYRED_OUT_DIR` else `./out`. Both are also runnable
standalone (`python3 watchy_agreement.py`, `python3 mppt_agreement.py`)
after a `run_gate.py` (or any `wyred.emit`) has populated `out/`.

## The Easyduino boards (`easyduino_corpus/`)

The Easyduino RP2040 board in wyred, and the same board with an ESP32-S3
module in place of the RP2040. The board file (`easyduino_rp2040.py`) never
names a chip's pin; each core brings its own parts. It is a separate corpus, so
the main corpus's counts and goldens do not change.

`easyduino_agreement.py` emits it into a temporary tree, runs the harness gate
and the audit on that tree, holds the RP2040 design to the real board (224
shared pins, 0 differences, the 4 mounting holes absent), and checks that four
broken copies are rejected. `run_gate.py` runs it with the other
board-agreement probes. It also runs by itself, with nothing emitted first.

Results and language gaps: `easyduino-encoding-notes.md`.

The same corpus holds two boards of our own for Espressif radio modules. `RadioBoard` in
`esp32_c5_board.py` never names a module's pin; `lib_esp32c5.py` and `lib_esp32s31.py` bring
the ESP32-C5 and ESP32-S31 cores. Both have the same pads for a factory jig (`JigPads`) and the same two
holes for its dowel pins.

## Deferred

Not yet migrated from the ga019 tree:

- **Third-party ground-truth trees** — `wyred-wz/third-party` is still a
  symlink to `/Users/owebeeone/limbo/elecscad/third-party` (read-only
  reference); migrating the board trees (watchy,
  libre-solar-mppt-2420-hc, and the pcb_extract smoke-test boards) into
  the workspace proper is pending. `run_gate.py` and the probes already
  resolve through the symlink / `$WYRED_THIRD_PARTY`, so the move needs
  no code change here.

## Whole boards

`boards/` describes physical boards: outline, placement rules, copper and lettering.
`boards/saved/` holds the positions and tracks chosen for them. Build and check them with
`../wyred-3d/.venv/bin/python run_board_tests.py` (RP2040) and
`../wyred-3d/.venv/bin/python run_radio_board_tests.py` (ESP32-C5 and ESP32-S31). Both need
KiCad; see `../wyred-3d/README.md`.
