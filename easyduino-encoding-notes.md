# Easyduino in wyred — agreement, the processor swap, and language gaps

26 December 2026. Source: `easyduino_corpus/`. Check: `easyduino_agreement.py`.
Real board: `third-party/easyduino/Raspberry Pi Pico 2040`.

No datasheet was available. Pins come from the wyred-parts database, which read
them from the Easyduino schematic. Values come from the schematic and from the
project's `readme.md`, which quotes the datasheets by page. If the schematic has
a wrong pin, this design has it too.

## 1. Agreement with the real board

| Run | Shared pins | Wiring differences | Value differences | Result |
|---|---|---|---|---|
| 1 | **0** | none could be seen | 2 | the test was empty, see below |
| 2, same source | 224 | **0** | 2 | first real number |
| 3, final | 224 | 0 | 0 | pass |

- The design has 61 of the board's 65 components. The other four, H1 to H4, are
  mounting holes with no pins.
- The two value differences were spelling: `27pF` here, `27p` on the board (C16
  and C17).
- The PCB and KiCad's own netlist of the schematic give the same result.

**What run 2 does and does not show.** The schematic's netlist was exported and
read before the design was written, so this measures copying plus rules, not
independent design. The pre-check errors were in the electrical tags, not the
wiring: the harness rejected two supply demands whose parts were not marked as
using the supply (D1 and the power LED). That was fixed before run 1.

**Run 1 was a false pass in the existing tools.** The board file uses the KiCad
10 format, where a pad gives its net by name only. The harness's
`pcb_extract.py` finds no nets in such a file, and `kicad_adapter.compare` then
reports a similarity of 1.000000 over zero shared pins. The copy of the reader
in `wyred-kicad` already handles the format, so the new check uses that one, and
fails if fewer than 224 pins are shared. The Watchy and MPPT checks have no such
guard; if their boards are ever saved by KiCad 10 they would pass while empty.

The new check is also stricter than the older two. It compares values, and it
reports a pin that is wired on one side only, which the older comparison ignores.

`Easyduino_RP2040.xml` beside the schematic is out of date (43 parts, old
names). It was not used.

## 2. Size

| | |
|---|---|
| Components | 61: 20 asked for, 41 brought by rules (67%) |
| The board file | 61 non-blank lines, about 1 per component |
| All source | 499 non-blank lines, 43 of them the table of real part names |
| ESP32-S3 version | 32 components, 14 from rules; adds 66 lines |

Counts include comments and docstrings. The 41 are 17 capacitors, 14 resistors
and 10 test pads. The power LED's resistor is counted as asked for only because
the harness needs one such part on a demanded supply.

## 3. Swapping the processor

The board is one class, `Easyduino`, without a core. The two designs differ in
one line of the board: `core = use(Rp2040Core)` or `core = use(Esp32S3Core)`.
Nothing else changed. 28 of the 32 parts on the ESP32-S3 board are the same
part under the same name.

The RP2040 design also has three pin choices (two LEDs and the USB sense), to
match the real board. All other pins are chosen by the engine. The ESP32-S3
design has none.

It compiles, passes the harness gate and the audit, and makes the round trip
through KiCad. It is still **not a working design**, and nothing reports that:

- The regulator gives 200 mA according to the readme. An ESP32-S3 with its radio
  on needs more than that (from memory, not a datasheet).
- The three-pin debug connectors carry a two-wire debug port on the RP2040 and a
  serial port on the ESP32-S3. Both cores simply call it "debug".
- Pins that the ESP32-S3 reads at start-up ended on bare header pins only
  because the core lists its pins in a careful order.

## 4. Language gaps, most important first

| # | Gap | What was done here | Smallest fix |
|---|---|---|---|
| 1 | No current budget. A supply that is too small is accepted | `max_ma=200` is recorded; nothing reads it | Let `provide` and `demand` for power carry `max_ma`; add up per supply and report |
| 2 | A block with a private supply hides its own pins. Putting the 1.1 V rail on `Rp2040Core` left 11 of the board's demands unmet | The rail sits in an empty child block, and the chip reaches it with `default="+1V1"` | Let a block mark what it offers as visible outside, or mark a rail private |
| 3 | A pin has one ability. An analogue pin cannot also serve as a general pin, and a unit cannot carry a warning such as "read at start-up" | Two separate pools; the order of the list steers the choice | Let each pool unit carry a set of abilities and warnings, and let a demand ask for or avoid them |
| 4 | Placement words fail the audit: the published schema for `l1.json` does not allow `placement` | `edge` and `near` were written, then removed | Add `placement` to the contract schema |
| 5 | Part names: names given by the design and names made by the engine cannot mix. One extra engine-named part stops the build (`RESOLVE_REFDES_CLASH`) | Every part is named in `refdes.py`; the ESP32-S3 parts had to be named too | **Fixed 2026-12-26:** counted parts skip numbers fixed in the source, and `<design>.numbers.json` is the name table |
| 6 | "Not fitted" does not exist. R8, R10 and R11 are drawn but not fitted, and the parts list counts them | An attribute, `fitted: False`, that nothing reads | A `fitted` field that the parts list respects |
| 7 | A module's parameters do not reach its part builder | Passed as attributes on demands. The header needs a made-up `connector_body` ability to carry its size | Include the parameters in the role given to the builder |
| 8 | The built-in rules for capacitors cannot be used: one fixed value, one per demand, no choice of name | Rules written in the part builders | `companions` that take a value and "one per pin named X" |
| 9 | Nothing states what a core must offer. A missing ability shows only as an unmet demand | A comment in `lib_rp2040.py` | A named list of abilities that a class promises, checked when it is declared |
| 10 | A demand's type cannot be a parameter | Two button classes, one each for reset and boot | Resolve `late(...)` for the type too |

Also found:

- A supply is matched by voltage, so two 5 V supplies on one connector cannot be
  told apart. The supply after the diode is declared as 4.7 V, which is an
  estimate.
- The 1.1 V supply cannot be in the test plan: the board has no test pad on it,
  and a test needs one. The test plan covers 3.3 V and the supply current.
- The harness gate fails a tree in which any of its own negative probes finds
  nothing to alter. Two lock groups supply three of the probes, and
  `gate_companion.py` brings in one small design for the other four.
