# TLA+ model of the OBSW mode machine

`OBSWStateMachine.tla` is an abstract TLA+ model of the five-state mode
machine in `JOS/App/obsw/state_machine.c` (s0 OFF, s1 INIT, s2 CRIT, s3 READY,
s4 ACTIVE), of the autonomous battery check, and of the ground-command paths
that reach `try_transition()` (`COMMS_TC_ACTIVATE_PAYLOAD`,
`COMMS_TC_EXIT_STATE`, TEC HK exit-state).

The model is checked with [everystate](https://github.com/mattzcarey/everystate)
(MIT, TLA+ model checker, TLC-compatible output and exit codes) and
cross-checked with TLC 2.19 (`tla2tools.jar` 1.7.1). The evidence record,
findings and limits are in
[`JOS/docs/qual/tla-obsw-state-machine.md`](../docs/qual/tla-obsw-state-machine.md).

## Run

```sh
cd JOS/formal
./run.sh                 # everystate 0.4.13 through npx (needs node)
./run.sh --format human  # one line per check
```

`run.sh` exits 0 when every check ended as expected. Four of the six checks
are *expected* to find a counterexample (they are the findings); the other two
are the safety and liveness properties that must hold.

With a local checkout of the tool (no npx):

```sh
EVERYSTATE_BIN="node /path/to/everystate/bin/everystate.mjs" ./run.sh
```

With TLC (any Java 17+):

```sh
java -cp tla2tools.jar tlc2.TLC -deadlock \
     -config OBSWStateMachine.safety.cfg OBSWStateMachine.tla
```

## Files

| File | Purpose |
|---|---|
| `OBSWStateMachine.tla` | the model: state, SoC band, boot latches, transition gates, ground paths, invariants and liveness properties |
| `OBSWStateMachine.safety.cfg` | 7 safety invariants — expected `ok` |
| `OBSWStateMachine.live.cfg` | 2 liveness properties — expected `ok` |
| `OBSWStateMachine.ready_to_active.cfg` | `ReadyToActiveNeedsValidSoc` — expected `safety` violation |
| `OBSWStateMachine.exit_old.cfg` | `ExitStateHonorsOld` — expected `safety` violation |
| `OBSWStateMachine.task_complete.cfg` | `ActiveEventuallyLeaves` — expected `liveness` violation |
| `OBSWStateMachine.unknown_soc.cfg` | `ActiveWithUnknownSoCIsSticky` — expected `liveness` violation |
| `suite.json` | the six checks with their expected outcome, for `everystate test` |
| `run.sh` | pinned runner (`everystate@0.4.13`) |

## What the model covers

- `try_transition()`: the latch confinement (untrusted boot-CRC image, SRAM2
  parity latch), the per-target gates, `TR_ALREADY` for CRIT→CRIT, refusal of
  STATE_OFF.
- `check_battery_autonomous()`: low band forces CRIT; CRIT with a valid band
  at or above B_OPOK returns to READY; UNKNOWN is not low.
- `comms_ttc_hk_exit_state()`: range check and `old /= new`, then
  `request_transition(new, TRIGGER_GROUND_CMD)`.
- The SoC snapshot abstracted to the band returned by `bms_soc_band()`:
  `UNKNOWN`, `SCRIT`, `CRIT`, `COMMOK`, `OK`. The band is an environment
  variable (it changes when the battery or the 1 Hz refresh changes it).
- The two boot latches are nondeterministic at boot and monotone for the rest
  of the boot.

## What it does not cover

LastStates persistence, beacon cadence, radio/TX timing, watchdog, sleep,
comms authentication, payload tasks, AOCS/EPS links, interrupt-level races.
It is a model of the mode machine's transition logic, not of the firmware.

The model is written by hand against the source; nothing checks that the two
still agree. Re-read `try_transition()` and `check_battery_autonomous()` when
either changes, and keep `docs/qual/tla-obsw-state-machine.md` in step.
