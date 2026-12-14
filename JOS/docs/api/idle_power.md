# Idle Power API — Shallow Sleep Entry (`App/obsw/idle_power.h`, `App/obsw/idle_power.c`)

`idle_power` is the host-testable policy wrapper around the target-specific
idle Sleep entry. It owns no MCU state and makes no power measurement. The
only public API in the current header/source is:

| Symbol | Purpose |
|--------|---------|
| `typedef void (*idle_power_entry_t)(void)` | Target-specific entry primitive supplied by the caller. It must be called from task context (not an ISR) and must return after the interrupt wake so the FreeRTOS idle task can perform deferred cleanup. The caller must keep a periodic tick or another bounded wake source: an interrupt serviced between the wake decision and WFI is otherwise unbounded. |
| `idle_power_enter_once(idle_power_entry_t enter_sleep)` | Invoke the supplied primitive once and return `true`; return `false` without side effects when `enter_sleep == NULL`. |

## Public contract

- Each call invokes the supplied primitive directly. There is no hidden latch,
  no cached function pointer, and no state carried between idle iterations.
- A `true` return means the primitive ran and returned after wake (for example
  WFI returned on an interrupt). It is not a power measurement and does not
  prove the MCU entered Sleep.
- A `false` return is the refusal path: no primitive was supplied (`NULL`), so
  nothing is called and no state changes.
- There is no `idle_power_set_sleep()` function or other mode-setting API in
  this module. It does not enter Stop, Standby or Shutdown, does not configure
  tickless idle, and does not change the timebase or watchdog policy.

## Target use in this build

- `Core/Src/freertos.c:71-77` defines `idle_enter_sleep_wfi()`, which calls
  `HAL_PWR_EnterSLEEPMode(PWR_MAINREGULATOR_ON, PWR_SLEEPENTRY_WFI)`.
  `vApplicationIdleHook()` (`Core/Src/freertos.c:79-91`) calls
  `idle_power_enter_once(idle_enter_sleep_wfi)` on each idle iteration.
- A compile-time guard at `Core/Src/freertos.c:30-34` rejects
  `configUSE_TICKLESS_IDLE != 0`; both 1 kHz ticks remain active and the
  watchdog monitor task continues to run. See `docs/dev/power_modes.md` for
  the STWD100 1.12 s minimum timeout, the missing periodic wake timer, the
  EPS 60 s SPI keep-alive blocker and unverified target behavior.
- No first-party Stop, Standby or Shutdown entry exists in the tree.

## Host tests

`test/test/test_idle_power.c` covers the callable/refusal contract:

- `test_idle_power_refuses_missing_entry` — `NULL` returns `false` and calls
  nothing.
- `test_idle_power_enters_once_and_returns_after_wake` — the supplied
  primitive runs once and the call returns `true`.
- `test_idle_power_has_no_hidden_latch_between_idle_iterations` — consecutive
  calls both run.
- `test_idle_power_uses_the_supplied_primitive_each_call` — a changed
  primitive is used on the next call.

Run them with `cd JOS && ceedling test:test_idle_power`. Host tests exercise
only the callable/refusal contract, never MCU power states; see
`docs/dev/power_modes.md` §7 for recorded gate evidence and unverified target
behavior.
