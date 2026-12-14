# Radio GPIO verification in HIL — SFW-01.7 / issue #54

Status: **preparation only**. No target case in this package has been executed.
The checked-in evidence template contains only `NOT_RUN` results. This package
does not close issue #54 and does not authorize a Gantt `Done` transition.

## 1. Purpose and completion rule

Verify the actual OBC ↔ COMMS GPIO behavior on the **December 2026 design**:
the radio and deploy lines are driven/read through the MCP23017 expander on
Y−, and the only radio/deploy interrupt reaching the STM32L496 is
`OBC_EXP_INT`. The COMMS-side connector is J3 (20 pin). Host tests, the ESP32
simulation and a green firmware build are not substitutes for this target HIL
matrix.

Issue #54 may be considered for closure only after every case in the evidence
record is `PASS`, the exact clean firmware commit and flashed-image digest are
recorded, OBC/COMMS/Y− board revisions and the `OBC_EXP_INT` MCU EXTI edge are
recorded, and the referenced artifacts have been reviewed. Any `FAIL`, `BLOCKED`
or `NOT_RUN` case prevents completion. A discrepancy is a finding, not something
to edit out of the log.

## 2. Design authority — what the 2026-12-14 review established

### 2.1 COMMS J3 pinout (TELECOM schematic)

Source: `SUBTEAMS/TT&C/TTC Reference documents/TTC_SCH_BoardAntenna.pdf`,
2026-04-18, KiCad 9.0.5 (TELECOM + power_reg sheets). The file is named
"BoardAntenna" but its content is the TELECOM schematic. **Its `Rev` field is
empty**: it is a schematic, not a released document, and the mating connector
is not defined by it.

| J3 pin | Net | COMMS-side function | Module / note |
|---|---|---|---|
| 1 | GND | ground | — |
| 2 | +VBAT | supply | — |
| 3 | DEPLOY_CMD | deploy command | deploy circuit J1/Q4 |
| 4 | DEPLOY_SENSE / LoRa_NRST | deploy-sense + module reset | **fused net** (J3.4 junction; April schematic; `TTC_DREP` Tab. 8 line 401) |
| 5 | — | not connected | unconnected stub |
| 6 | — | not connected | — |
| 7 | SPI_CLK | SPI clock | module SCK |
| 8 | SPI_MISO | SPI MISO | module MISO |
| 9 | SPI_MOSI | SPI MOSI | module MOSI |
| 10–12 | — | not connected | — |
| 13 | LoRa_BUSY | module busy | SX1268 BUSY output |
| 14 | CS_TTC | radio chip select | SX1268 NSS input |
| 15 | GPIO_INT | DIO1 | SX1268 DIO1 output |
| 16–17 | — | not connected | — |
| 18 | TEMP_OUT | temperature | — |
| 19 | TEMP_IN | temperature | **not DEPLOY_SENSE** |
| 20 | GND | ground | — |

The December requirement name `CS_BUS_LORA` (`OBC-REQ-025`,
`YMINUS-REQ-018`/`021`/`022`, `BRIDGEMINUS-REQ-004`/`016`) and the April/J3
name `CS_TTC` denote the same radio chip-select signal/net. The validator and
evidence field key remains `CS_TTC`.

The DREP and the April schematic agree on pin 4:
`TTC_DREP_COMMSArchitecture_V01` Tab. 8 (corpus extract line 401) lists
`DEPLOY_SENSELoRa_NRST` on pin 4, and J3 pin 4 goes to a junction tying
`DEPLOY_SENSE` and `LoRa_NRST` into **one fused net**. J3 pin 5 is an
**unconnected stub**, not a second reset net.

The December requirement `BRIDGEMINUS-REQ-006` requires the LoRa module NRESET
to be driven only by `RESET_RADIO`, but no released COMMS schematic/ICD exists.
The J3 mapping is therefore **NOT confirmed** until the released ICD; the April
schematic is not a released document (`Rev` field empty) and no J3 pin may be
assumed for `LoRa_NRST` or `DEPLOY_CONFIRM` from it.

The module is a LoRa126XF30 / SX1268 in this April schematic: module pin 5
NRESET, module pin 6 BUSY, module pin 7 NSS, module pin 13 DIO1, module pin 14
DIO3 unconnected, module pin 1 VCC = 5 V, module pin 16 ANT → J2. The December
status update names a different QM module (LoRa1262F30-433TCXO); that change is
tracked separately and does not change the J3 pin functions under test here.

Two errors in the older documentation are now explained and must not be used
as harness authority:

- `TTC_DREP_COMMSArchitecture_V01` Tab. 8 (corpus extract line 401) and SPF V3
  §3.7.5.3 put `DEPLOY_SENSELoRa_NRST` on pin 4 and omit pin 5. The April 2026
  TELECOM schematic confirms J3 pin 4 goes to a junction tying `DEPLOY_SENSE`
  and `LoRa_NRST` (one fused net) and leaves J3 pin 5 as an unconnected stub;
  it does not support separate pin-4/pin-5 nets. The December requirement
  `BRIDGEMINUS-REQ-006` requires NRESET driven only by `RESET_RADIO`, but no
  released COMMS schematic/ICD exists, so the J3 mapping remains **NOT
  confirmed** until the released ICD.
- The DREP describes the deploy connector's "Comm" and "Norm Open" pins with
  swapped descriptions. The schematic contact is **Norm Open**: closed when
  stowed, open when deployed.

### 2.2 OBC-side path (December 2026 requirements)

Source: `RedPill/SYS/Deliverables/Requirements (TS-VCD)/Schede.xlsx`,
2026-12-12 (generated from the board `requirements.md`; no version or release
state). These are requirement-level facts, not a released schematic:

- `OBC-REQ-022` defines the new J6: pin 11 `OBC_EXP_SCL`, pin 12
  `OBC_EXP_SDA`, pin 13 `OBC_EXP_INT`; the three SPI groups, USART, NRST_OBC
  and I2C_CAM occupy the other pins. There is no INT1/INT2 and no POK_OBC.
- `OBC-REQ-025` / `OBC-REQ-026` put `CS_BUS_EPS`, `CS_BUS_AOCS`,
  `CS_BUS_LORA`, `CS_CAM`, `CS_FLASH_CAM`, `CS_CLOUD`, `RESET_RADIO`,
  `LORA_BUSY`, `LORA_DIO1`, `LORA_DIO3`, `EN_BURN` and `DEPLOY_CONFIRM` on
  the OBC expander on Y−, **not on MCU GPIO**.
- `CS_BUS_LORA` (`OBC-REQ-025`, `YMINUS-REQ-018`/`021`/`022`,
  `BRIDGEMINUS-REQ-004`/`016`) is the December requirement name for the same
  radio chip-select signal/net as the April/J3 `CS_TTC`; the validator and
  evidence field key remains `CS_TTC`.
- `YMINUS-REQ-018` lists the expander outputs and marks `CS_CLOUD`,
  `NRST_EPS`, `NRST_AOCS` as open-drain. `YMINUS-REQ-019` lists
  `LORA_BUSY`, `LORA_DIO1`, `LORA_DIO3`, `DEPLOY_CONFIRM` as expander inputs.
  `YMINUS-REQ-021`/`022`/`023` require the six CS lines inactive high when the
  expander is unconfigured: `YMINUS-REQ-022` pulls up five CS lines to
  always-on 3.3 V, while `CS_CLOUD` is pulled up to the switched CLOUD 3.3 V
  rail (`YMINUS-REQ-023`).
- `BRIDGEMINUS-REQ-006`: the LoRa module NRESET is driven **only** by
  `RESET_RADIO`, on a net connected to no other signal. There is **no PB1
  reset/deploy multiplexer** in this design.

Consequences for the harness:

1. `CS_TTC`, `RESET_RADIO`, `LORA_BUSY`, `LORA_DIO1`, `LORA_DIO3` and
   `DEPLOY_CONFIRM` are probed at the **Y− expander pins** (and at J3 where the
   released COMMS schematic/ICD confirms the J3 pin), not at STM32 pins. `DIO1`
   is an expander input; it is not an MCU pin.
2. `OBC_EXP_INT` (J6.13) is the **only** radio/deploy interrupt reaching the
   MCU. The expander INT output is open-drain; the pull-up and the MCU EXTI
   edge are not specified by the Y− requirements and must be confirmed in the
   ICD.
3. The OBC V2.0 April gerber does **not** expose any of these nets on J6: it
   carries INT1/INT2, SPI1/SPI2 bus, I2C2_CAM, I2C4_EXT, USART, NRST,
   POK_OBC, TEMP_GPIO_IN, +VBAT and GND, and its BOM has no MCP23017. The
   expander is an external Y− board. The April board therefore cannot be used
   to derive the December harness pinout.
4. No OBC schematic or netlist for the December design, and no Y− schematic
   with the expander pin map, is present in SharePoint. The new design is
   recorded as "Implemented (schematic), PCB 0" in `Schede.xlsx`; design
   freeze is 28–29/12 and the ICD is a deliverable of that freeze, not an
   existing document.

### 2.3 Corrections to the previous HIL package

| Previous statement | Corrected statement |
|---|---|
| `DEPLOY_SENSE` is COMMS connector pin 19 | **J3 pin 4** in the April schematic, a fused `DEPLOY_SENSE`/`LoRa_NRST` junction (`TTC_DREP_COMMSArchitecture_V01` Tab. 8, extract line 401, lists `DEPLOY_SENSELoRa_NRST` on pin 4); J3 pin 5 is unconnected; J3 mapping pending released ICD. Pin 19 is `TEMP_IN`. |
| `LoRa_NRST` shares PB1 with `DEPLOY_SENSE` | **No PB1 mux** in the December design. `NRESET` is driven only by `RESET_RADIO`; `DEPLOY_CONFIRM` is a separate expander input. |
| DIO1 is `PB0/EXTI0` on the MCU | DIO1 is an **expander input** (`LORA_DIO1`). The MCU sees only `OBC_EXP_INT` (J6.13). |
| Four MCU GPIOs are the test points | Six expander signals plus the single MCU interrupt are the test points; J3 is the COMMS-side observation point. |

The firmware still contains the legacy PB1 multiplexer (`App/comms/deploy_sense.c`)
and the PB0/EXTI0 DIO1 path (`Core/Src/main.c`, `Core/Inc/main.h`). Those are
**not** authority for this plan and must be replaced by the expander path in a
separate change before a target run. This package does not rewrite flight code.

### 2.4 Deploy polarity — inference, not fact

The TELECOM schematic notes that when the antenna is deployed `Deploy_sense`
is left floating (so it reads HIGH if pulled up) and that the line must be
pulled up/down internally; the deploy contact is Norm Open, i.e. closed when
stowed. Taken together, the **inference** is:

- stowed → contact closed → line pulled LOW;
- deployed → contact open → line pulled HIGH by the pull-up.

This is an **inference from the schematic note and the contact type**, not a
released electrical statement. It is not a pass criterion until ELE confirms
it on the passive fixture and records the expected state for both physical
positions. The historical issue #54 comment (stowed LOW) and
`App/comms/deploy_sense.h` (deployed LOW) remain unreconciled; do not choose
between them from software.

Stop the run on unexpected line contention, an uncommanded radio or MCU reset,
a deployment-state transition, or any uncertainty about the fixture. Do not
energize a thermal-knife/deploy actuator for this GPIO procedure.

## 3. Inputs that must be resolved before target execution

1. **Released OBC schematic** for the December design (PDF + native), with
   revision and exact net/reference for J6.13 and the expander I2C bus.
2. **Y− schematic/netlist** with the MCP23017 reference, its I2C address
   straps A0–A2, the GPA/GPB pin map for every CS/reset/input signal, and the
   `OBC_EXP_INT` pull-up.
3. **ICD** (design-freeze deliverable) covering J6/J11, the OBC↔COMMS harness
   and the mating connector for J3. The April TELECOM schematic alone has an
   empty revision field and no mating connector.
4. **Released COMMS schematic** (or a revision-controlled harness drawing)
   that confirms the J3 table in §2.1, including the J3 pin for `RESET_RADIO`,
   `DEPLOY_CONFIRM` and `LORA_DIO3`, and the direction of every signal.
5. Representative OBC, COMMS and Y− hardware, their board revisions, and an
   ELE-approved passive deployment fixture/procedure defining the expected
   electrical state in both physical positions.
6. A debug/flash probe, target console/debugger, and a logic analyzer with
   enough simultaneous channels for J3 SPI (CLK/MOSI/MISO), CS_TTC, LORA_BUSY,
   DIO1, the J3 deploy-sense/NRESET pin(s) fixed by the released ICD (the April
   schematic fuses DEPLOY_SENSE and LoRa_NRST on J3 pin 4), OBC_EXP_INT and I2C
   SCL/SDA.
7. A known-good RF peer or exerciser for the TX/RX cases. RF performance
   qualification is outside this GPIO procedure.
8. The exact clean firmware image, source commit and SHA-256.

Current availability:

| Input | Status |
|---|---|
| TELECOM J3 schematic | Available, **Rev blank**, no mating connector |
| OBC V2.0 April gerber/BOM | Available, but exposes no radio/deploy nets |
| December OBC schematic/netlist | **Absent from SharePoint** |
| Y− expander schematic / bit map / A0–A2 straps | **Absent** |
| ICD / harness drawing | **Absent** (design-freeze deliverable) |
| OBC/COMMS/Y− hardware and fixture | **Absent in this session** |

## 4. Run identification and evidence handling

Before powering the target, record in a copy of
`radio-gpio-hil-evidence.template.json` (schema version 3):

- operator and timezone-qualified start time;
- clean 40-character source commit, `dirty=false`, and SHA-256 of the exact
  flashed BIN/HEX image;
- OBC/COMMS/Y− board revisions (`obc_board_revision`,
  `comms_board_revision`, `y_minus_board_revision`), the `OBC_EXP_INT` MCU
  EXTI edge (`obc_exp_int_exti_edge`), OBC/COMMS/expander schematic documents
  and revisions, expander bit-map document, expander I2C address,
  `OBC_EXP_INT` pull-up document, harness document and revision, passive
  deploy fixture procedure (`deploy_fixture_procedure`) and setup description
  (`setup_description`);
- observed net, `carrier`, port/pin, `j3_pin` and `j3_pin_note` for every
  signal in `pin_map`. Allowed `carrier` values are `expander` for every signal
  except `OBC_EXP_INT`, which must be `MCU` (null only in the unfilled
  template). The confirmed pins `CS_TTC=14`, `LORA_BUSY=13`, `LORA_DIO1=15`
  must match exactly and no non-null `j3_pin` may repeat. `OBC_EXP_INT`
  `j3_pin` must stay null (not routed on J3). A null `j3_pin` requires a
  non-empty `j3_pin_note` explaining why it is pending (e.g. ICD);
  `RESET_RADIO`, `DEPLOY_CONFIRM` and `LORA_DIO3` must carry concrete unique
  `j3_pin` values for completion (the checked-in template keeps them null with
  the pending-ICD note).

Each `PASS` or `FAIL` needs the observed result and at least one original
artifact: raw logic-analyzer capture, console/debugger log, frame/payload log,
or photograph of the setup/revision markings. Each artifact entry needs a
**relative** path (absolute paths are rejected even when they point inside the
run root; `..` escapes are rejected), SHA-256, timezone-qualified capture time
and description. Keep original captures; a screenshot without the underlying
capture is secondary evidence, not a replacement. Do not record expected values
as observations. `schema_version` must be the integer `3` and `issue` the
integer `54` (booleans and floats are rejected). Case ids must be strings and
each of the eight case ids must appear exactly once; unknown pins, top-level
keys, `case` fields, `evidence` fields, `pin_map` fields or `firmware`/
`hardware` fields and non-string values in string/null fields are rejected.
Artifact paths must be relative and must not contain NUL or surrogate code
points. Non-UTF-8 input or an unreadable/invalid path and structurally invalid
records are rejected as `INVALID:` with exit 1 instead of a traceback; error
output is ASCII-safe.

Example commands, run from `JOS/`:

```sh
# Record source identity; a qualification image must come from a clean tree.
git rev-parse HEAD
git status --porcelain
sha256sum build/JOS.bin

# Structural check: valid but explicitly incomplete while cases are NOT_RUN.
python3 tools/radio_gpio_hil.py check \
  docs/qual/radio-gpio-hil-evidence.template.json

# Check a real run and every referenced artifact digest.
python3 tools/radio_gpio_hil.py check /path/to/run/evidence.json \
  --evidence-root /path/to/run --require-complete

# Render the same record; rendering does not upgrade its evidentiary status.
python3 tools/radio_gpio_hil.py render /path/to/run/evidence.json \
  --evidence-root /path/to/run --output /path/to/run/report.md
```

`check` and `render` are fail-closed on qualification status. Without
`--evidence-root`, they validate record structure only: artifact existence and
SHA-256 digests are not verified, so they always report
`qualification NOT COMPLETE` (and render `Qualification: NOT COMPLETE`), no
matter how many cases are `PASS`. `COMPLETE` is emitted only when
`--evidence-root` is supplied and validation against that root passes, i.e.
every referenced artifact exists inside the root and matches its recorded
SHA-256. `--require-complete` requires `--evidence-root`; using it without an
evidence root exits 1 so completion can never pass without artifact
verification. With `--evidence-root`, `--require-complete` returns 2 for an
otherwise valid but unfinished run and 1 for invalid data/artifacts. The tool
has no hardware interface and cannot set a case to `PASS`.

## 5. Test matrix

Run the cases in order. Preserve failed intermediate evidence rather than
restarting with a rewritten record. After any firmware or board change, start
a new run with new identities; do not combine artifacts across revisions.

### RG-01 — `pin_map`: released-schematic, J3 and expander confirmation

1. Compare the released OBC schematic, the Y− expander schematic and the
   released COMMS/J3 drawing with the driver, `main.h`, `JOS.ioc` and the ICD.
2. Record the observed net, carrier (`expander`, or `MCU` only for
   `OBC_EXP_INT`), port/pin, J3 pin and `j3_pin_note` (mandatory when the J3 pin
   is null) for every signal in §2.1/§2.2. Confirm `CS_TTC=14`, `LORA_BUSY=13`
   and `LORA_DIO1=15`; set `RESET_RADIO`, `DEPLOY_CONFIRM` and `LORA_DIO3` to
   the J3 pins fixed by the released COMMS schematic/ICD. The April schematic
   has J3 pin 4 fused `DEPLOY_SENSE`/`LoRa_NRST` and J3 pin 5 unconnected; no
   pin-5 assumption remains.
3. Confirm the Y− board revision, the `OBC_EXP_INT` pull-up and MCU EXTI edge,
   and the expander I2C address straps A0–A2.
4. Resolve the deployment polarity with ELE and record the expected state for
   both fixture positions.

Pass only when every mapping and the expander/INT electrical configuration
are confirmed from released sources, with any discrepancy logged. If a
released source differs, mark the case failed and track the required
`.ioc`/driver change separately. **Current result: NOT_RUN** — the December
OBC and Y− schematics and the released COMMS schematic/ICD are absent.

### RG-02 — `cold_boot`

1. With the passive fixture in its first safe state, power off fully and
   restart using the recorded image.
2. Capture `OBC_EXP_INT`, I2C SCL/SDA, J3 CS_TTC, LoRa_NRST, LoRa_BUSY and
   DIO1 from before power-on through expander and radio setup.
3. Record reset/init status and the deployment/FDIR status before and after.

Pass only when the expander powers up with its CS lines inactive high, the
boot reaches the expected radio initialization path, `RESET_RADIO` is not
asserted unintentionally, no deployment indication is produced, and no
anomalous GPIO behavior remains unexplained.

### RG-03 — `radio_init`

1. Run the existing radio initialization path through the expander, without a
   test-only GPIO hook.
2. Capture the expander I2C writes, J3 CS_TTC/LoRa_NRST, BUSY and DIO1, and
   the actual init return/status.
3. Confirm that CS framing, reset release and BUSY sampling agree with the
   driver sequence and the expander bit map.

Pass only when initialization completes with the pins identified in RG-01,
BUSY is read through the expander input, and no timeout/error is hidden or
replaced by a nominal default.

### RG-04 — `tx`

1. Start one bounded, known-payload TX through the normal flight call path.
2. Capture J3 CS_TTC/BUSY/DIO1 and the expander-side copies, plus the TX
   completion status.
3. Have the RF peer record whether the expected frame was received.

Pass only when the observed sequence and completion status agree with the
driver/expander path and the known payload is confirmed by the peer. This is
not an RF range, power or modulation-qualification test.

### RG-05 — `rx_dio1`

1. Arm the normal RX path, then transmit one known frame from the peer.
2. Capture the DIO1 pulse at J3, the expander input/INT reaction, the
   `OBC_EXP_INT` line at J6.13 and the MCU handler result.
3. Confirm that the interrupt is serviced and the payload matches exactly.

Pass only when the peer frame produces the observed DIO1 event at the
expander, `OBC_EXP_INT` reaches the MCU, and the target reports the same
payload with no stale or substituted data. **There is no MCU DIO1 pin**; an
MCU-side DIO1 probe is not a valid substitute.

### RG-06 — `radio_reset`

1. While deployment status is being recorded, invoke the existing radio
   reset/init path and capture the J3 pin fixed by the released COMMS
   schematic/ICD for `NRESET` at suitable resolution. The April 2026 schematic
   ties `LoRa_NRST` to J3 pin 4 (fused with `DEPLOY_SENSE`) and leaves J3 pin 5
   unconnected; do not assume either as the reset observation point until the
   released ICD confirms the pin.
2. Measure the active-low interval at the J3 reset pin. The current legacy code
   states a 200 us pulse and cites the SX1268 requirement as greater than 100 us
   (`App/comms/deploy_sense.h`, `radiolib_hal.cpp`). Confirm the applicable
   released datasheet limit before judging the measurement.
3. Verify release HIGH, successful subsequent radio initialization, and a
   bounded TX/RX exchange.

Pass only when the measured pulse meets the released device requirement, the
line returns to the intended non-reset state, and radio operation recovers.
**Current result: NOT_RUN/BLOCKED** — no released COMMS schematic/ICD confirms
the J3 `NRESET` pin.

### RG-07 — `deploy_sampling`

1. Keep the radio idle as required by the legacy ownership rule.
2. With ELE's passive fixture in physical state A, sample `DEPLOY_CONFIRM`
   through the expander input path and record the level at the J3 deploy-sense
   pin fixed by the released ICD (April schematic J3 pin 4 is the fused
   `DEPLOY_SENSE`/`LoRa_NRST` net; J3 pin 5 is unconnected; mapping pending the
   released ICD).
3. Repeat for physical state B.
4. Apply the ELE-confirmed polarity from RG-01. Until then, treat
   stowed=LOW/deployed=HIGH as an **inference** and do not fail a sample on it.
5. Confirm that no radio reset or deployment command is generated by the
   sampling path.

Pass only when both physical states produce the ELE-approved values, the
expander input is read without disturbing the radio, and the deploy path is
unchanged.

### RG-08 — `reset_deploy_interlock`

1. For each safe fixture state, record deployment/FDIR and system state.
2. Execute the RG-06 `RESET_RADIO` pulse while sampling the deployment path.
3. Repeat RG-07 and verify that no deployment transition, false deployment
   indication, thermal-knife command or state-machine reaction was caused by
   the radio reset.

Pass only when deployment state and handling are unchanged by reset in both
fixture states and the subsequent readings remain correct. This case exists
because `RESET_RADIO` drives `NRESET`, and `BRIDGEMINUS-REQ-006` requires no
other signal on that net in the December design; it must also demonstrate that
no residual PB1-style sharing exists.

## 6. Review checklist

- [ ] Exact clean firmware commit and flashed-image SHA-256 recorded.
- [ ] OBC, COMMS and Y− board revisions recorded.
- [ ] Released OBC schematic (December design) and released Y−/expander schematic with bit map and A0–A2 recorded.
- [ ] Released COMMS/J3 schematic or revision-controlled harness drawing recorded; the April schematic has an empty Rev and is not sufficient alone.
- [ ] ICD covering J6/J11 and the OBC↔COMMS harness recorded.
- [ ] Expander I2C address, `OBC_EXP_INT` pull-up and MCU EXTI edge recorded.
- [ ] released COMMS schematic/ICD confirms J3 mapping and concrete unique J3 pins for `RESET_RADIO`, `DEPLOY_CONFIRM` and `LORA_DIO3`; confirmed `CS_TTC=14`, `LORA_BUSY=13`, `LORA_DIO1=15`; April schematic has pin 4 fused DEPLOY_SENSE/LoRa_NRST and pin 5 unconnected; no pin-5 assumption remains.
- [ ] No PB1 reset/deploy mux and no MCU DIO1 pin assumed.
- [ ] Deployment polarity resolved by ELE, with both fixture states named.
- [ ] RG-01 through RG-08 each have an explicit operator result.
- [ ] Every PASS/FAIL has observed output and original hashed evidence.
- [ ] Every evidence file matches its SHA-256 and stays inside the run root.
- [ ] Any failure has a linked finding and is not rewritten as a pass.

## 7. Current blockers

- No released December OBC schematic and no Y− schematic/bit map/A0–A2 straps
  in the corpus; the design is requirement-level only until the 28–29/12
  design freeze and ICD.
- The only COMMS-side drawing is the April TELECOM schematic with an empty
  `Rev` field; the mating connector/harness are not defined, and the J3 pin
  mapping for `RESET_RADIO`, `DEPLOY_CONFIRM` and `LORA_DIO3` is unconfirmed
  until the released COMMS schematic/ICD. The April schematic ties J3 pin 4 to
  a fused `DEPLOY_SENSE`/`LoRa_NRST` junction and leaves J3 pin 5 unconnected.
- `OBC_EXP_INT` is an open-drain expander output; its pull-up and the MCU EXTI
  configuration are not specified in the Y− requirements.
- The OBC V2.0 April gerber cannot define the radio/deploy path: it exposes
  none of these nets and has no on-board expander.
- The deploy polarity is an inference (stowed LOW, deployed HIGH) pending the
  ELE passive fixture; the historical comment and `deploy_sense.h` still
  contradict each other.
- Firmware still contains the legacy PB1 mux and PB0/EXTI0 DIO1 path; the
  expander path is not implemented in flight code yet.
- No OBC/COMMS/Y− hardware, logic analyzer, RF peer or safe fixture is
  available in this session.

All eight cases remain `NOT_RUN`; no PASS, measurement or board revision is
claimed in this package.
