# Radio GPIO verification in HIL — SFW-01.7 / issue #54

Status: preparation only. No target case in this package has been executed.
The checked-in evidence template therefore contains only `NOT_RUN` results.
This package does not close issue #54 or authorize a Gantt `Done` transition.

## 1. Purpose and completion rule

Verify the actual STM32L496 OBC ↔ SX1268 COMMS GPIO behavior and the shared
`LoRa_NRST` / `DEPLOY_SENSE` path. Host tests, the ESP32 simulation and a green
firmware build are not substitutes for this target HIL matrix.

Issue #54 can be considered for closure only after every case in the evidence
record is `PASS`, the exact clean firmware commit and flashed-image digest are
recorded, OBC and COMMS board revisions are recorded, and the referenced
artifacts have been reviewed. Any `FAIL`, `BLOCKED` or `NOT_RUN` case prevents
completion. A discrepancy is a finding, not something to edit out of the log.

## 2. Inputs that must be resolved before target execution

1. The released OBC schematic and its revision, including the four radio GPIO
   nets and the PB1 reset/deployment multiplexer.
2. Representative OBC and COMMS hardware, their board revisions, and an
   ELE-approved safe deployment-switch fixture/procedure.
3. A debug/flash probe, target console or debugger observability, and a logic
   analyzer with enough simultaneous channels for CS, BUSY, DIO1 and PB1.
4. A known-good RF peer or exerciser for the TX and RX cases. RF performance
   qualification is outside this GPIO procedure.
5. The exact clean firmware image to test, its source commit and SHA-256.

The source-level test inputs to confirm are currently `CS_TTC=PA4`,
`LoRa_Busy=PC4`, `GPIO_INT/DIO1=PB0/EXTI0`, and `LoRa_NRST=PB1` shared with
`DEPLOY_SENSE` (issue #54 comment, `App/comms/radiolib_hal.h`,
`Core/Inc/main.h`, `JOS.ioc`). They are not a substitute for schematic sign-off.

**Polarity contradiction to resolve before the deployment cases:** the
historical issue #54 comment says stowed LOW with an OBC pull-up, while
`App/comms/deploy_sense.h:24-30` defines deployed LOW and stowed HIGH. Do not
choose between these statements from software. The released electrical source
must define the polarity and the expected result for each physical fixture
state; record any required correction as a separate finding/change.

Stop the run on unexpected line contention, an uncommanded radio or MCU reset,
a deployment-state transition, or any uncertainty about the fixture. Do not
energize a thermal-knife/deploy actuator for this GPIO procedure.

## 3. Run identification and evidence handling

Before powering the target, record in a copy of
`radio-gpio-hil-evidence.template.json`:

- operator and timezone-qualified start time;
- clean 40-character source commit, `dirty=false`, and SHA-256 of the exact
  flashed BIN/HEX image;
- OBC/COMMS revisions, schematic document and revision, and full setup;
- observed schematic net and reference for each of the four GPIOs.

Each `PASS` or `FAIL` needs the observed result and at least one original
artifact: raw logic-analyzer capture, console/debugger log, frame/payload log,
or photograph of the setup/revision markings. Each artifact entry needs a
relative path, SHA-256, timezone-qualified capture time and description. Keep
original captures; a screenshot without the underlying capture is secondary
evidence, not a replacement. Do not record expected values as observations.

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

`check` without `--require-complete` validates syntax only and prints
`qualification NOT COMPLETE` where applicable. `--require-complete` returns 2
for an otherwise valid but unfinished run and 1 for invalid data/artifacts.
The tool has no hardware interface and cannot set a case to `PASS`.

## 4. Test matrix

Run the cases in order. Preserve failed intermediate evidence rather than
restarting with a rewritten record. After any firmware or board change, start
a new run with new identities; do not combine artifacts across revisions.

### RG-01 — `pin_map`: released-schematic and GPIO confirmation

1. Compare the released OBC schematic with the probe points and connector,
   radio driver, `main.h` and `.ioc` for CS, BUSY, DIO1 and NRST/DEPLOY_SENSE.
2. Record the observed net and exact schematic reference for each signal.
3. Resolve the deployment polarity contradiction above with ELE.

Pass only when all four mappings and the PB1 electrical configuration are
confirmed, with any source discrepancy logged. If the released source differs,
mark the case failed and track the required `.ioc`/driver change separately.

Evidence: schematic extracts/references, setup photograph, completed `pin_map`
section. No target waveform is required for this documentation case.

### RG-02 — `cold_boot`

1. With the deployment fixture in its first safe state, power off fully and
   restart using the recorded image.
2. Capture PB1, CS, BUSY and DIO1 from before power-on through radio setup.
3. Record reset/init status and the deployment/FDIR status before and after.

Pass only when the boot reaches the expected radio initialization path, PB1
ends in the intended non-reset state, no unintended deployment indication is
produced, and no anomalous GPIO behavior remains unexplained.

Evidence: boot/debug log, raw multi-channel capture and deployment status.

### RG-03 — `radio_init`

1. Run the existing radio initialization path without a test-only GPIO hook.
2. Capture SPI CS plus BUSY/DIO1/NRST and the actual init return/status.
3. Confirm that CS framing and BUSY sampling agree with the driver sequence.

Pass only when initialization completes with the observed pins identified in
RG-01 and no timeout/error is hidden or replaced by a nominal default.

Evidence: raw capture with cursors/annotations and init status log.

### RG-04 — `tx`

1. Start one bounded, known-payload TX through the normal flight call path.
2. Capture CS/BUSY/DIO1 and the TX completion status.
3. Have the RF peer record whether the expected frame was received.

Pass only when the observed GPIO sequence and completion status agree with the
driver path and the known payload is confirmed by the peer. This is not an RF
range, power or modulation-qualification test.

Evidence: target and peer logs plus raw GPIO capture.

### RG-05 — `rx_dio1`

1. Arm the normal RX path, then transmit one known frame from the peer.
2. Capture DIO1/EXTI0 and record the received frame handler result/payload.
3. Confirm that the interrupt is serviced and the payload matches exactly.

Pass only when the peer frame produces the observed DIO1 event and the target
reports the same payload with no stale or substituted data.

Evidence: peer/target payload logs and raw DIO1 capture with timing reference.

### RG-06 — `radio_reset`

1. While deployment status is being recorded, invoke the existing radio
   reset/init path and capture PB1 at suitable resolution.
2. Measure the active-low interval. The current code states a 200 us pulse and
   cites the SX1268 requirement as greater than 100 us
   (`App/comms/deploy_sense.h:42-46`, `radiolib_hal.cpp:350-357`). Confirm the
   applicable released datasheet limit before judging the measurement.
3. Verify release HIGH and successful subsequent radio initialization and a
   bounded TX/RX exchange.

Pass only when the measured pulse meets the released device requirement, the
line returns to the intended non-reset state, and radio operation recovers.

Evidence: raw PB1 capture with cursor measurement, reset/init status and the
post-reset peer/target exchange.

### RG-07 — `deploy_sampling`

1. Keep the radio idle as required by `deploy_sense.h:20-22`.
2. With ELE's passive fixture in physical state A, call `deploy_read_raw()` and
   `deploy_is_deployed()` through the existing path; capture PB1 and returned
   values, including pin-role restoration.
3. Repeat for physical state B. Do not infer A/B polarity from the C macro;
   apply the schematic/ELE resolution recorded in RG-01.
4. Check that PB1 is restored as output HIGH after every sample.

Pass only when both physical states produce the approved values, PB1 never
remains floating or in reset after sampling, and the radio remains usable.

Evidence: raw PB1 traces for both states, returned values, fixture photographs
and the approved polarity reference.

### RG-08 — `reset_deploy_interlock`

1. For each safe fixture state, record deployment/FDIR and system state.
2. Execute the RG-06 reset pulse while sampling the deployment path.
3. Repeat RG-07 and verify that no deployment transition, false deployment
   indication, thermal-knife command or state-machine reaction was caused by
   the radio reset.

Pass only when deployment state and handling are unchanged by reset in both
fixture states and the subsequent raw/deployed readings remain correct.

Evidence: synchronized PB1/deployment-status captures before/during/after each
pulse, FDIR/state logs and post-reset radio result.

## 5. Review checklist

- [ ] Exact clean firmware commit and flashed-image SHA-256 recorded.
- [ ] OBC and COMMS board revisions and released schematic revision recorded.
- [ ] Four pin-map observations and schematic references recorded.
- [ ] Deployment polarity contradiction resolved from electrical authority.
- [ ] RG-01 through RG-08 each have an explicit operator result.
- [ ] Every PASS/FAIL has observed output and original hashed evidence.
- [ ] Every evidence file matches its SHA-256 and stays inside the run root.
- [ ] Reset/deployment results cover both safe fixture states.
- [ ] Any failure has a linked finding and is not rewritten as a pass.
- [ ] Independent reviewer checks the raw artifacts, not only the report.

Current repository status: the validator's synthetic unit fixtures exercise
only JSON/digest/fail-closed behavior. They are not HIL evidence. Target
execution remains blocked on the hardware, released schematic and safe
fixture/operator session described above.
