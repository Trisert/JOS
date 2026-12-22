# TLA+ model check of the OBSW mode machine

Snapshot: 2026-12-22, branch `formal/tla-obsw-state-machine` on `main`
`77171c7`. Spec: `JOS/formal/OBSWStateMachine.tla`. Model checkers:
everystate 0.4.13 (lockfile integrity pinned) and TLC 2026.12.16.022133
(rev 7c00e6c) from the pinned `tla2tools.jar` v1.8.0 asset.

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
dependencies. Version 0.4.13 (Node >=20) is pinned with its registry `integrity`
(`sha512-yiQPcuIoo/0uVSvGiDmjPpFXn484dM75xV+LqkUbIXKPAzjrlALsVSIY2zlgB/C1zd5rPBBveocSyaWt20SfhQ==`)
in `JOS/formal/package-lock.json`; every `run.sh` run installs it with `npm ci
--ignore-scripts`, which verifies the tarball hash.

Checked before use: npm registry metadata (no `scripts.install`), tarball
contents (launcher + prebuilt binaries + wasm + skill, 20 files), launcher
source (`bin/everystate.mjs` only spawns the bundled binary for the current
platform, no download), and the licence (MIT).

TLC is the independent cross-check. `JOS/formal/run-tlc.sh` downloads the
TLA+ tools v1.8.0 release `tla2tools.jar` into a cache, verifies its SHA-256
(`b6cd3c359d6b9f5ee8af6699fb8e0e87606cbbff644954fbe79fd8f4b68da6f7`), and
runs all six configs with Java 17+ (`Temurin JRE 21.0.13.1` was used). TLC
reports `TLC2 Version 2026.12.16.022133 (rev: 7c00e6c)`; same verdicts and
same counts on the deterministic checks as everystate.

## What is modelled

- `try_transition()`: the two latch refusals, the per-target gates,
  `TR_ALREADY` for CRIT→CRIT, and the refusal of STATE_OFF.
- `check_battery_autonomous()`: low band forces CRIT; CRIT with a valid
  snapshot at or above B_OPOK (payload gate open) returns to READY; UNKNOWN
  is not low.
- `comms_ttc_hk_exit_state()`: range check plus `old_state /= new_state`,
  then `request_transition(new_state, TRIGGER_GROUND_CMD)`.
- `COMMS_TC_EXIT_STATE` as a ground request to READY, and boot safe-state
  entries from INIT through `enter_safe_state(TRIGGER_IMAGE_CRC_FAIL)` /
  `enter_safe_state(TRIGGER_SRAM2_PARITY)`.
- The battery snapshot abstracted to the SoC classes from `bms_soc_band()`
  **split at B_OPOK**: `UNKNOWN`, `SCRIT`, `CRIT`, `COMMOK`, `OK`
  (`b_commok < soc < b_opok`; `bms_soc_allows_payload() == false`) and `OPOK`
  (`valid` and `soc >= b_opok`; `bms_soc_allows_payload() == true`). The split
  is deliberate: `bms_soc_band() == OK` alone (soc 61–79 with default
  thresholds) does not open the payload gate, so CRIT does not recover from
  it; recovery and CRIT→ACTIVE require `OPOK`. The band is an environment
  variable that may change at any time.
- The two boot latches (boot-CRC image trust, SRAM2 parity latch) are
  nondeterministic at boot and monotone for the rest of the boot.

Not modelled: LastStates persistence (it never vetoes a transition), beacon
cadence, radio timing, watchdog, sleep, comms authentication, payload tasks,
AOCS/EPS links, interrupt-level races.

## Commands and results

```sh
cd JOS/formal
./run.sh --format human
# 6 checks: 6 passed, 0 failed; exit 0
JAVA=/path/to/java ./run-tlc.sh
# 6 checks, 6 as expected; exit 0
```

| Check | Property | Expected | everystate | TLC (pinned jar) |
|---|---|---|---|---|
| `safety.cfg` | 7 invariants (below) | ok | ok, 805,492 generated / 25,920 distinct, depth 12, exit 0 | ok, 805,492 / 25,920, depth 12, exit 0 |
| `live.cfg` | `LowBatteryEventuallyCrit`, `RecoveryEventuallyReady` | ok | ok, 805,492 / 25,920, exit 0 | ok, 805,492 / 25,920, exit 0 |
| `ready_to_active.cfg` | `ReadyToActiveNeedsValidSoc` | violation | violated, 2,430 / 789, depth 4, exit 12 | violated, 2,430 / 789, depth 4, exit 12 |
| `exit_old.cfg` | `ExitStateHonorsOld` | violation | violated, 62 / 38, depth 3, exit 12 | violated, 62 / 38, depth 3, exit 12 |
| `task_complete.cfg` | `ActiveEventuallyLeaves` | violation | violated, exit 13 | violated, exit 13 |
| `unknown_soc.cfg` | `ActiveWithUnknownSoCIsSticky` | violation | violated, exit 13 | violated, exit 13 |

The `safety.cfg` invariants that hold: `TypeOK`, `NoReturnToOff`,
`LatchConfinement`, `LatchedTransitionConfined`, `LegalTransitions`,
`RecoveryNeedsValidSoc`, `CritToActiveNeedsGroundAndSoc`.

TLC stops its liveness search as soon as it finds a counterexample, with a
randomized search seed, so its partial generated/distinct counts on the two
violated liveness checks are not stable and are omitted; everystate explores
the full state space for those checks. Verdicts are identical, and counts
agree on the deterministic full searches and safety counterexample searches.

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

Reachability in the current firmware: the handler sits behind the MAC seam;
`ttc_mac_verifier` is `NULL` (`comms.c:175`) and `comms_ttc_mac_verify()`
returns `false` when it is `NULL` (`comms.c:190-196`), so the RX path rejects
the frame with `COMMS_TTC_ERR_MAC` before dispatch (`comms.c:801-805`).
`comms_ttc_set_mac_verifier()` is called only by the host tests
(`JOS/test/test/test_comms.c`). The model assumes the handler is reachable
once a verifier is installed; the defect is latent in today's fail-closed
build.

### 3. ACTIVE cannot return to READY (liveness violation, known)

`TRIGGER_TASK_COMPLETE` is defined in `obsw_types.h:47` and never used in
`state_machine.c`; `try_transition()` has no s4→s3 arc, and ground
`EXIT_STATE` from ACTIVE is refused. The model shows ACTIVE is never left
except into CRIT (a low battery from `check_battery_autonomous()`, or a
ground `ExitState` request targeting CRIT); a reset/reboot is not modelled.
With a healthy battery and no such ground request, ACTIVE is absorbing:

```
Init -> BOOT -> ANTENNA_DONE (READY, band OK) -> GROUND (ACTIVE) -> stutter
```

SPF Tab. 3.21 lists s4→s3 on task completion. The architecture note records
the discrepancy with the `TASKS.md` entry for PR #74; the model makes the
consequence explicit.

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
- The SoC band is an abstraction. The default thresholds (B_OPOK 80,
  B_COMMOK 60, B_CRIT 40, B_SCRIT 25; `state_machine.c:96-101`) are reduced
  to ordered classes; the model splits the code's `BMS_SOC_OK` band into
  `OK` (B_COMMOK < SoC < B_OPOK, payload gate closed) and `OPOK` (SoC ≥
  B_OPOK, payload gate open). Numeric values, hysteresis and the 1 Hz
  refresh period are not modelled, and a band change is not time-bounded.
- Liveness uses fairness on the boot action and strong fairness on the 10 Hz
  battery check; the environment is otherwise free to stutter. The recovery
  property is `[]((CRIT /\ OPOK /\ latch clear) => ([](OPOK /\ latch clear) =>
  <>(state /= CRIT)))`: the outer `[]` starts the check at every state, and
  the inner `[]` requires the band to persist, so a valid band present for a
  single refresh and lost in the next does not have to be acted on. The
  consequent is `state /= CRIT`: the battery check normally reaches READY,
  while a committed ground transition can also leave CRIT. Sanity mutation
  (scratch copy, not in the suite): replacing the CRIT→READY
  `BatteryCheck` branch with `UNCHANGED vars` makes `live.cfg` fail with
  `Temporal property RecoveryEventuallyReady was violated` (exit 13), so the
  property is not vacuous.
- The two latches are monotone for a boot. `parity_safe_latched` is set once
  at boot and is never cleared during that boot
  (`state_machine.c:565,591-592`); `try_transition()` enforces the
  confinement (`state_machine.c:227-230`). `sram2_parity_boot_fault_ack()`
  (`state_machine.c:612`), called only after a recorded parity safe-state
  entry, clears the reset-stable SRAM2 finding, not `parity_safe_latched`.
  The monotone model therefore matches the confinement the code applies.
- Ground-command paths are modelled only after boot (`state /= OFF` in
  `ExitState`). This is a scope assumption, not a proved property: `main.c`
  creates `state_machine_task` before the watchdog/beacon/RX tasks
  (`main.c:272-275`), but task creation order does not fix execution order,
  and `state_machine_task` sleeps 100 ms before its first transition
  (`state_machine.c:545`). A ground command processed while still OFF is not
  covered.
- The TEC HK counterexample assumes a MAC verifier is installed. In the
  current firmware the verifier is `NULL` and the RX path fails closed
  (`comms.c:175,190-196,801-805`); `comms_ttc_set_mac_verifier()` appears
  only in `JOS/test/test/test_comms.c`.
- Additional boundaries not represented by a property: `TRIGGER_TASK_COMPLETE`
  is defined (`obsw_types.h:47`) but never dispatched, so there is no
  task-complete action or s4→s3 arc; reset/reboot, SEU-triggered CRIT, and
  the `enter_safe_state()` forced fallback when `laststates_log()` fails
  (`state_machine.c:369-389`) are not modelled. Boot CRC/parity safe-state
  entries are modelled from INIT via `Apply(CRIT, ...)` guarded by the
  latches; `COMMS_TC_EXIT_STATE` is modelled as the ground request to READY.
- LastStates persistence, beacon cadence, radio timing, watchdog and sleep
  are out of scope.
- The check is not wired into CI: it needs Node >=20 (everystate) and Java
  17+ (TLC) and is run by hand. CI jobs for firmware, cppcheck, Ceedling,
  CodeQL and the docs gate are unaffected by this directory.

## Reproduce

```sh
cd JOS/formal
./run.sh --format human        # npm ci from package-lock.json, everystate 0.4.13
JAVA=/path/to/java ./run-tlc.sh  # verifies pinned tla2tools.jar SHA-256, runs TLC
```

`run.sh` exits 0 when every check ends as expected. TLC needs Java 17+; the
cross-check above was run with Temurin JRE 21.0.13.1. Set
`TLC_LOGS_DIR=/some/dir` to keep the six TLC logs.
