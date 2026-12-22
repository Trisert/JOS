# TLA+ model of the OBSW mode machine

`OBSWStateMachine.tla` is an abstract TLA+ model of the five-state mode
machine in `JOS/App/obsw/state_machine.c` (s0 OFF, s1 INIT, s2 CRIT, s3 READY,
s4 ACTIVE), of the autonomous battery check, of the boot safe-state latch
entries, and of the ground-command paths that reach `try_transition()`
(`COMMS_TC_ACTIVATE_PAYLOAD`, `COMMS_TC_EXIT_STATE`, TEC HK exit-state).

The model is checked with [everystate](https://github.com/mattzcarey/everystate)
(MIT, TLA+ model checker, TLC-compatible output and exit codes) and
cross-checked with TLC from a pinned `tla2tools.jar` (v1.8.0 release asset,
SHA-256 checked by the script). The evidence record, findings and limits are
in [`JOS/docs/qual/tla-obsw-state-machine.md`](../docs/qual/tla-obsw-state-machine.md).

## Run

```sh
cd JOS/formal
./run.sh                 # npm ci with package-lock integrity, everystate 0.4.13
./run.sh --format human  # one line per check
JAVA=/path/to/java ./run-tlc.sh   # pinned TLC cross-check (Java 17+, needs curl)
```

`run.sh` exits 0 when every check ended as expected. Four of the six checks
are *expected* to find a counterexample (they are the findings); the other two
are the safety and liveness properties that must hold.

`package.json`/`package-lock.json` pin everystate 0.4.13 (Node >=20) and its
SHA-512 integrity; every `run.sh` run reinstalls it with `npm ci
--ignore-scripts`. With a local checkout of the tool (no npm lock):

```sh
EVERYSTATE_BIN="node /path/to/everystate/bin/everystate.mjs" ./run.sh
```

`run-tlc.sh` downloads `tla2tools.jar` from the TLA+ v1.8.0 release into
`~/.cache/jos-formal/` (override with `XDG_CACHE_HOME`), verifies SHA-256
`b6cd3c359d6b9f5ee8af6699fb8e0e87606cbbff644954fbe79fd8f4b68da6f7`, and
checks the six configs against the expected TLC exit codes (0 ok, 12
invariant, 13 liveness). Set `TLC_LOGS_DIR=/some/dir` to keep the logs.

## Files

| File | Purpose |
|---|---|
| `OBSWStateMachine.tla` | the model: state, SoC bands (split OK/OPOK), boot latches, transition gates, ground paths, boot safe-state entries, invariants and liveness properties |
| `OBSWStateMachine.safety.cfg` | 7 safety invariants — expected `ok` |
| `OBSWStateMachine.live.cfg` | 2 liveness properties — expected `ok` |
| `OBSWStateMachine.ready_to_active.cfg` | `ReadyToActiveNeedsValidSoc` — expected `safety` violation |
| `OBSWStateMachine.exit_old.cfg` | `ExitStateHonorsOld` — expected `safety` violation |
| `OBSWStateMachine.task_complete.cfg` | `ActiveEventuallyLeaves` — expected `liveness` violation |
| `OBSWStateMachine.unknown_soc.cfg` | `ActiveWithUnknownSoCIsSticky` — expected `liveness` violation |
| `suite.json` | the six checks with their expected outcome, for `everystate test` |
| `run.sh` | pinned everystate runner (`npm ci`, lockfile integrity) |
| `run-tlc.sh` | pinned TLC cross-check (downloads and verifies `tla2tools.jar`) |
| `package.json`, `package-lock.json` | everystate 0.4.13 pin and SHA-512 integrity |

## What the model covers

- `try_transition()`: the latch confinement (untrusted boot-CRC image, SRAM2
  parity latch), the per-target gates, `TR_ALREADY` for CRIT→CRIT, refusal of
  STATE_OFF.
- `check_battery_autonomous()`: low band forces CRIT; CRIT with a valid
  snapshot at or above B_OPOK (band `OPOK`) returns to READY; UNKNOWN is not
  low.
- `comms_ttc_hk_exit_state()`: range check and `old /= new`, then
  `request_transition(new, TRIGGER_GROUND_CMD)`.
- `COMMS_TC_EXIT_STATE` as a ground request to READY and the boot CRC/parity
  safe-state entries from INIT.
- The SoC snapshot abstracted to the band from `bms_soc_band()` split at
  B_OPOK: `UNKNOWN`, `SCRIT`, `CRIT`, `COMMOK`, `OK` (61–79 with default
  thresholds, payload gate closed), `OPOK` (>= B_OPOK, payload gate open).
  The band is an environment variable (it changes when the battery or the 1 Hz
  refresh changes it).
- The two boot latches are nondeterministic at boot and monotone for the rest
  of the boot.

## What it does not cover

LastStates persistence, beacon cadence, radio/TX timing, watchdog, sleep,
comms authentication (the TEC HK counterexample assumes a MAC verifier is
installed; the default seam rejects every frame fail-closed), payload tasks,
AOCS/EPS links, interrupt-level races. Ground commands are excluded while
`state = OFF` (a scope assumption: task creation order in `main.c` does not
fix execution order and the state-machine task sleeps 100 ms first).
`TRIGGER_TASK_COMPLETE` is defined but not dispatched, so there is no
task-complete action or s4→s3 arc; reset/reboot, SEU-triggered CRIT and the
forced `enter_safe_state()` fallback are not modelled.

It is a model of the mode machine's transition logic, not of the firmware.
The model is written by hand against the source; nothing checks that the two
still agree. Re-read `try_transition()` and `check_battery_autonomous()` when
either changes, and keep `docs/qual/tla-obsw-state-machine.md` in step.
