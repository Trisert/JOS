# TLA+ model check of the OBSW mode machine

Snapshot: 2026-12-22, branch `formal/tla-obsw-state-machine` on `main`
`77171c7`. Spec: `JOS/formal/OBSWStateMachine.tla`. Model checker:
everystate 0.4.13, cross-checked with TLC 2.19 (`tla2tools.jar` 1.7.1).

This is a **model of the transition logic** in
`JOS/App/obsw/state_machine.c` and the ground-command paths that call it. It
is not a proof of the firmware and it does not replace the host tests.

## Why this scope

The mode machine is the P0 safety logic of the OBSW: every autonomous action
(payloads, beacon cadence) hangs off the current state, and the SPF fixes the
mode table (§1.5, s0–s4), the SoC gates (B_OPOK / B_COMMOK / B_CRIT /
B_SCRIT, r.600/613/658/787/807/808/816/824) and the s4→s3 task-complete
transition (Tab. 3.21). The code already carries several deliberate
deviations; the model turns those into explicit properties and checks them
over **every** interleaving of battery changes and ground commands, not only
over the sequences the host tests enumerate.

## Tool

[everystate](https://github.com/mattzcarey/everystate) is a TLA+ model checker
written in Rust (MIT). It reads `.tla` + TLC `.cfg` files, reports TLC's text
format and exit codes (0 ok, 12 invariant, 13 temporal), supports liveness,
fairness, symmetry and `-json`, and needs no Java. The npm package ships the
native binary and a WebAssembly build, has no install scripts and no runtime
dependencies; 0.4.13 is published with an npm provenance attestation.

Checked before use: npm registry metadata (no `scripts.install`), tarball
contents (launcher + prebuilt binaries + wasm + skill, 20 files), launcher
source (`bin/everystate.mjs` only spawns the bundled binary for the current
platform, no download), and the licence (MIT).

TLC 2.19 (Temurin JRE 21.0.13.1) was run on the same specs as an independent
checker: same verdicts, same state counts on every safety check.

## What is modelled

- `try_transition()`: the two latch refusals, the per-target gates,
  `TR_ALREADY` for CRIT→CRIT, and the refusal of STATE_OFF.
- `check_battery_autonomous()`: low band forces CRIT; CRIT with a valid band
  at or above B_OPOK returns to READY; UNKNOWN is not low.
- `comms_ttc_hk_exit_state()`: range check plus `old_state /= new_state`,
  then `request_transition(new_state, TRIGGER_GROUND_CMD)`.
- The battery snapshot abstracted to the band from `bms_soc_band()`:
  `UNKNOWN`, `SCRIT`, `CRIT`, `COMMOK`, `OK`, as an environment variable that
  may change at any time.
- The two boot latches (boot-CRC image trust, SRAM2 parity latch) are
  nondeterministic at boot and monotone for the rest of the boot.

Not modelled: LastStates persistence (it never vetoes a transition),
beacon cadence, radio timing, watchdog, sleep, comms authentication, payload
tasks, AOCS/EPS links, interrupt-level races.

## Commands and results

```sh
cd JOS/formal
./run.sh --format human
# 6 checks: 6 passed, 0 failed in 3.06 s (2 at a time); exit 0
```

| Check | Property | Expected | everystate | TLC 2.19 |
|---|---|---|---|---|
| `safety.cfg` | 7 invariants (below) | ok | ok, 473,154 generated / 15,785 distinct, depth 12, exit 0 | ok, 473,154 / 15,785, exit 0 |
| `live.cfg` | `LowBatteryEventuallyCrit`, `RecoveryEventuallyReady` | ok | ok, 473,154 / 15,785, exit 0 | ok, 473,154 / 15,785, exit 0 |
| `ready_to_active.cfg` | `ReadyToActiveNeedsValidSoc` | violation | violated, 2,007 / 537, depth 4, exit 12 | violated, 2,007 / 537, exit 12 |
| `exit_old.cfg` | `ExitStateHonorsOld` | violation | violated, 57 / 33, depth 3, exit 12 | violated, 57 / 33, exit 12 |
| `task_complete.cfg` | `ActiveEventuallyLeaves` | violation | violated, exit 13 | violated, exit 13 |
| `unknown_soc.cfg` | `ActiveWithUnknownSoCIsSticky` | violation | violated, exit 13 | violated, exit 13 |

The `safety.cfg` invariants that hold: `TypeOK`, `NoReturnToOff`,
`LatchConfinement`, `LatchedTransitionConfined`, `LegalTransitions`,
`RecoveryNeedsValidSoc`, `CritToActiveNeedsGroundAndSoc`.

TLC stops its liveness search as soon as it finds a counterexample, so its
generated/distinct counts on the three liveness checks differ from
everystate's; the verdicts are identical.

## Findings (counterexamples)

### 1. READY→ACTIVE is not SoC-gated (safety violation)

`try_transition()` accepts `STATE_ACTIVE` from `STATE_READY` unconditionally
(`state_machine.c:270`). Only the CRIT→ACTIVE arc checks
`bms_soc_allows_payload()` and the ground trigger. The model reaches ACTIVE
from READY with `band = UNKNOWN`:

```
Init (OFF, band UNKNOWN) -> BOOT (INIT) -> ANTENNA_DONE (READY)
     -> GROUND (ACTIVE, last_band = UNKNOWN)
```

SPF r.658/r.824 require SoC ≥ B_OPOK for payload operation. The host test
`test_ready_to_active_accepted` enshrines the current behaviour. The
architecture note (`JOS/docs/arch/README.md`) already records this gap; the
model confirms it over all interleavings.

### 2. TEC HK exit-state does not check `old_state` (safety violation)

`comms_ttc_hk_exit_state()` validates the range and `old_state /= new_state`
(`comms.c:713-716`) and then requests `new_state` without comparing
`old_state` with the current state. The model reaches INIT (boot, image
untrusted) and accepts a request naming a different origin:

```
Init (OFF, img_ok FALSE) -> BOOT (INIT)
     -> ExitState(old=OFF, new=CRIT): accepted, exit_prev = INIT
```

The `old_state` byte is therefore advisory. The effect is bounded by
`try_transition()`'s own gates (the only transitions it can commit are the
ones the mode machine already allows), but a stale or mis-addressed command
is reported as executed (`TEC_OK`) while naming the wrong origin.

### 3. ACTIVE cannot return to READY (liveness violation, known)

`TRIGGER_TASK_COMPLETE` is defined in `obsw_types.h:47` and never used in
`state_machine.c`; `try_transition()` has no s4→s3 arc, and ground
`EXIT_STATE` from ACTIVE is refused. The model shows ACTIVE is never left
except by CRIT (battery low) or a reset:

```
Init -> BOOT -> ANTENNA_DONE (READY, band OK) -> GROUND (ACTIVE) -> stutter
```

SPF Tab. 3.21 lists s4→s3 on task completion. The architecture note records
the discrepancy with the `TASKS.md` entry for PR #74; the model makes the
consequence explicit: with a healthy battery, ACTIVE is absorbing.

### 4. ACTIVE with an UNKNOWN battery is absorbing (liveness violation)

`bms_soc_is_low()` is false for `BMS_SOC_UNKNOWN`, so
`check_battery_autonomous()` never fires while the snapshot is invalid, and
`try_transition()` refuses READY from ACTIVE. The model reaches ACTIVE with
`band = UNKNOWN` and stutters there.

This is the **as-built** condition, not only an abstract case: `bms_poll()`
returns `-1` while the EPS frame format is open (`bms.c:180-191`), so
`bms_refresh_snapshot()` returns early (`state_machine.c:429-431`) and the
boot snapshot stays `valid = false` (`state_machine.c:81-86`). Until the EPS
link exists, no low-battery transition can occur at all, and ACTIVE entered
from READY has no autonomous exit. This is the same open decision recorded in
`TASKS.md` (row 50, decisions 3 and 12), seen from the mode machine.

## Limits

- The model is hand-written against the source; nothing enforces that the
  two stay in sync. Re-read `try_transition()` and
  `check_battery_autonomous()` when they change.
- The SoC band is an abstraction: threshold values, hysteresis and the 1 Hz
  refresh period are not modelled, and a band change is not time-bounded.
- Liveness uses fairness on the boot action and strong fairness on the 10 Hz
  battery check; the environment is otherwise free to stutter. The recovery
  property therefore uses an "always" antecedent: a valid band that is
  present for a single refresh and lost in the next does not have to be
  acted on.
- The two latches are monotone for a boot. The code clears the parity latch
  after the boot sequence reaches CRIT; clearing can only add CRIT→READY and
  CRIT→ACTIVE transitions that the model already explores from an unlatched
  boot, so the safety invariants are not weakened.
- Pre-boot ground commands are excluded (`state /= OFF`), matching the task
  order in `main.c`.
- LastStates persistence, beacon cadence, radio timing, watchdog and sleep
  are out of scope.
- The check is not wired into CI: it needs node (or Java for TLC) and is run
  by hand. CI jobs for firmware, cppcheck, Ceedling, CodeQL and the docs
  gate are unaffected by this directory.

## Reproduce

```sh
cd JOS/formal
./run.sh --format human        # everystate 0.4.13 via npx, exit 0 = all as expected
```

TLC cross-check (Temurin JRE 21, tla2tools 1.7.1):

```sh
java -cp tla2tools.jar tlc2.TLC -deadlock \
     -config OBSWStateMachine.safety.cfg OBSWStateMachine.tla
```
