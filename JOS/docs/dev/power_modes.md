# Power modes — MCU capability, requirement and idle Sleep implementation

This note started as the verification report for board row **T20 — "Power
mode sleep/wakeup"** and now also tracks the first firmware increment for
Gantt **SFW-01.8**. The documentation question remains: *does the
STM32L496VGTx support the sleep/stop behaviour the documentation set requires
of the OBSW, and what does it take to use it?* The original T20 PR (#96) was
docs-only; this revision describes the separate shallow-Sleep code change.

**Verdict: capability yes; minimal idle Sleep implemented; Stop not
implemented or qualified.** The MCU offers Sleep, Stop, Standby and Shutdown
(`ELE_DREP`, MCU table). The specification asks the OBSW for "low-power idle
modes compatible with STM32L4 sleep states" (SPF V3 §3.6.4 "OBSW Design
Description" in `RED_SPF_V3`; the same section is numbered §3.6.3 in the
chapter-3 extract — numbering clash, see §3), repeated in `SW_DREP` §3.1 and
puts s3 READY in "low-power mode". The new idle path calls
`HAL_PWR_EnterSLEEPMode(PWR_MAINREGULATOR_ON, PWR_SLEEPENTRY_WFI)` from
`vApplicationIdleHook()` through `idle_power_enter_once()` (API:
[docs/api/idle_power.md](../api/idle_power.md)) and returns after each
interrupt. The previous empty hook therefore no longer spins in Run mode.
Tickless idle remains disabled, both 1 kHz tick sources remain unchanged, and
no Stop/Standby entry exists. Current reduction, actual sleep/wake behavior
and watchdog coexistence still require target HIL; none is claimed here. Stop
remains blocked by the STWD100 minimum timeout (1.12 s), the absence of a
periodic wake timer, and by wake-source, timebase, EPS SPI keep-alive
transaction and DMA-quiescence decisions.

## 0. Stop/Standby verdict and the V0 position (2026-12-14 review)

The 2026-12-14 document review adds three independent hardware/requirement
limits that were not quantified in the original T20 report. **A
deterministic/long Stop is not qualified or implementable on the current OBC
design, and V0 is Sleep-only.** Stop is blocked by two independent facts: the
external STWD100 has tWD minimum 1.12 s and resets the board unless WDI
receives an edge faster than that, while in Stop the core and kick task do not
run so no WDI edge is produced; and no periodic wake timer is configured in
this build, so nothing can schedule a wake before that limit or a periodic EPS
keep-alive. Radio DIO1 is an asynchronous event, not a periodic timer; waking
on DIO1 cannot guarantee either the WDI edge or the 60 s EPS SPI keep-alive.
**Standby is treated separately and is likewise not qualified/implementable**:
STM32L4 Standby turns off the core/main regulator (low-power regulator only if
SRAM2 retention is enabled), loses SRAM1 and register contents except for
registers in the Backup domain and Standby circuitry. Backup-domain registers
survive and are still usable without an RTC clock: this build keeps the SEU
counter in `RTC->BKP0R` via `HAL_PWR_EnableBkUpAccess()`
(`Core/Src/seu_mitigation.c:191-218`; `Core/Inc/seu_mitigation.h:151-156`;
`docs/dev/seu_mitigation.md:120-126`), which survives reset but provides no
periodic wake — backup-domain retention is separate from having an RTC wake
timer. SRAM2 retention is optional via `PWR_CR3.RRS` (HAL
`stm32l4xx_hal_pwr.c:540-547`, especially `:541-544`;
`stm32l4xx_hal_pwr_ex.h:284-290`), and the firmware does not configure that
retention (no `PWR_CR3.RRS` write in the tree). The RTC is not configured as a
clock or wakeup source in this build (`HAL_RTC_MODULE_ENABLED` off,
`Core/Inc/stm32l4xx_hal_conf.h:72`), and no periodic wake timer is configured
in this build. Any one of the three limits below is sufficient to block a
deterministic/long Stop or Standby.

| Limit | Documented fact | Consequence for Stop/Standby |
|---|---|---|
| External watchdog STWD100 | `OBC-REQ-052` (`Schede.xlsx`, 2026-12-12): timeout window **1.12 s minimum / 2.24 s maximum** (1.6 s typical). Minimum tWD 1.12 s is the earliest possible STWD100 reset, so firmware must toggle WDI faster than 1.12 s; maximum tWD 2.24 s is the guaranteed reset if no edge arrives. The kick is produced by the 500 ms monitor task (`App/obsw/watchdog.c:443-470,548-549`; `App/obsw/watchdog.h:34`). | In Stop the core and the kick task do not run, so no WDI edge is produced. A Stop window beyond the 1.12 s minimum risks an STWD100 reset; a window beyond the 2.24 s maximum guarantees one. Stop would need a hardware/keeper path for WDI, which does not exist. |
| EPS SPI keep-alive | `EPS-REQ-069` / `EPS-REQ-070` (`Schede.xlsx`): the EPS resets the OBC when no SPI transaction has been received for **60 s**, and repeats the reset every 60 s without limit. | A Stop longer than 60 s guarantees an EPS-driven OBC reset. A bounded window would still need a periodic wake/transaction schedule; radio DIO1 is not periodic and cannot guarantee the 60 s keep-alive. No EPS SPI transaction exists today (`bms_poll()` is an unimplemented seam returning `-1`), so the keep-alive is also unsatisfied in shallow Sleep. |
| No LSE / RTC / LPTIM wake timer | `OBC-REQ-017`: on-board time from the **internal oscillator, no external crystal**; the OBC BOM has no 32.768 kHz crystal, and the RTC is not configured as a clock or wakeup source in this build (`HAL_RTC_MODULE_ENABLED` off, `Core/Inc/stm32l4xx_hal_conf.h:72`; no RTC/LPTIM wakeup interrupt configured). Backup registers **are** used: the SEU counter is stored in `RTC->BKP0R` via `HAL_PWR_EnableBkUpAccess()` (`Core/Src/seu_mitigation.c:191-218`; `Core/Inc/seu_mitigation.h:151-156`; `docs/dev/seu_mitigation.md:120-126`), which survives reset but provides no periodic wake. `JOS.ioc` has no LPTIM instance (`JOS.ioc:259-261`; LPTIM module off, `Core/Inc/stm32l4xx_hal_conf.h:60`). In the current firmware/build the configured wake source is EXTI0 on radio DIO1 (`Core/Src/stm32l4xx_it.c:291-294`); the December-design `OBC_EXP_INT` is not configured in the current firmware/build. | Stop stops the core clocks; without an RTC/LPTIM wake timer there is no periodic wake for the beacon, the watchdog kick, the EPS SPI keep-alive or the timebase. A radio/expander interrupt alone cannot provide a deterministic schedule. |

**V0 position: Sleep-only.** The shallow main-regulator Sleep/WFI already
implemented in SFW-01.8 is the only power mode compatible with the current
board and requirement set. It keeps both 1 kHz ticks running, so the scheduler,
the 500 ms watchdog monitor task (including its STWD100 kick), the IWDG refresh
and the HAL/FreeRTOS timebase continue to run. It does **not** satisfy the 60 s
EPS SPI keep-alive (`EPS-REQ-069` / `EPS-REQ-070`): the 1 Hz scheduler calls
`bms_poll()`, but that function is an unimplemented pinned seam that returns
`-1` (`JOS/App/bms/bms.c:180-191`, TODO at `:188-190`;
`JOS/docs/api/bms.md:14,23-27`) — no EPS SPI transaction exists. The EPS
keep-alive therefore remains an independent blocker for Sleep and for any
deeper mode. Sleep needs no new hardware and no unapproved requirement
interpretation. This is a **V0 engineering position, not a claim that Sleep
meets the operational power target**: SPF V3 Table 3.14 gives mode power
budgets (TOTAL WITH MARGIN 403.2 mW Critical / 1288.8 mW Active / 633.6 mW
Ready; OBC 24 / 60 / 48 mW with OBC `Uc` 20 / 50 / 40 mW at 100% duty —
`RED_SPF_V3.docx.txt:2026-2159`), but it does not specify which MCU low-power
mode (Sleep/Stop) implements those budgets, gives no measured current, and
does not state whether the power target is a requirement for V0. Sleep is not
claimed to meet the budget: current draw is unmeasured.

The remaining SYS/ELE questions are tracked in issue #97. For V0 the relevant
ones are:

1. Does "controllers in low-power mode" (s3 READY) bind the OBC MCU, the
   payload/subsystem controllers, or both?
2. What watchdog policy is required in low power? Is the STWD100 allowed to
   reset the OBC during a sleep window, or must a hardware kick path be added?
3. Is a periodic wake timer (RTC/LPTIM) a required OBC change, or is
   interrupt-only wake acceptable for V0?
4. How must the HAL/FreeRTOS timebase behave across any deeper mode?
5. How must the EPS 60 s SPI keep-alive be met in a low-power mode, given that
   Stop is blocked by the STWD100 1.12 s minimum timeout and the missing
   periodic wake timer (radio DIO1 alone cannot schedule periodic
   transactions)?
6. Is Sleep-only an acceptable V0 answer, or is a measured current target a
   requirement before the design freeze?
7. The §3.6 numbering clash between the two SPF copies remains open.

No Stop/Standby code, wake timer or watchdog change is made by this note. The
three limits above are requirements/hardware facts; the conclusion that they
block a deterministic/long Stop and Standby, and that the current Sleep-only
path leaves the EPS keep-alive unsatisfied, is a documented engineering
inference, to be confirmed by SYS/ELE in #97 before any deeper mode is designed.
Stop remains blocked by the 1.12 s STWD100 limit and the missing periodic wake
timer; radio DIO1 wake is not periodic and cannot guarantee either the WDI edge
or the 60 s EPS keep-alive.

Line numbers for the SharePoint corpus refer to the extracted `.txt` files in
the local working copy (`sp_findings/spf_v3/`, produced by the 2026-09-12
document recovery — see row 42 of `TASKS.md`); that corpus is **not in this
repo**, so both document and section are named alongside the line.

## 1. (a) What the MCU supports, and where that is written

| Mode | Evidence |
|------|----------|
| Sleep | `ELE_DREP_Architecture_V01.docx.txt:296-297`; HAL `Drivers/STM32L4xx_HAL_Driver/Src/stm32l4xx_hal_pwr.c:444` (`HAL_PWR_EnterSLEEPMode`), doc comment `:420-443` |
| Stop 0 / Stop 1 / Stop 2 | `ELE_DREP…:296-297`; `stm32l4xx_hal_pwr.c:523` (`HAL_PWR_EnterSTOPMode`, dispatches to `stm32l4xx_hal_pwr_ex.c:1188/1239/1292`), doc comment `stm32l4xx_hal_pwr.c:493-522`; Stop 0 notes `stm32l4xx_hal_pwr_ex.c:1166-1187` |
| Standby | `ELE_DREP…:296-297`; `stm32l4xx_hal_pwr.c:556`, doc comment `:538-555` (RRS/SRAM2 retention `:540-547`; `stm32l4xx_hal_pwr_ex.h:284-290`) |
| Shutdown | `ELE_DREP…:296-297`; `stm32l4xx_hal_pwr_ex.c:1334` |
| Low-power Run / Low-power Sleep | **not listed** in the ELE table; present in the delivered HAL (`stm32l4xx_hal_pwr_ex.c:1129` `HAL_PWREx_EnableLowPowerRunMode`; Sleep notes `stm32l4xx_hal_pwr.c:427-435`) |

The ELE row is the *documented* capability set of the flight part
(`STM32L496VGT3 key features`, `ELE_DREP_Architecture_V01.docx.txt:273`;
LPTIM is listed among the timers at `:291`); the vendored HAL driver is the
set of modes this build can actually enter. The two agree on
Sleep/Stop/Standby/Shutdown.

In the current firmware/build the configured wake source is **EXTI0** on radio
DIO1 (`Core/Src/stm32l4xx_it.c:291-294`); the December-design `OBC_EXP_INT` is
not configured in the current firmware/build, and no RTC/LPTIM wake timer is
configured in this build. There is no RTC or LPTIM wakeup interrupt or
peripheral instance in the CubeMX configuration: the init call list
`Core/Src/main.c:142-151` contains no `MX_RTC_Init`/`MX_LPTIM_Init`
(prototypes `:80-90`), and `JOS.ioc:259-261` lists LPTIM only as RCC
frequency parameters. The RTC is **not configured as a clock or wakeup source
in this build** (`HAL_RTC_MODULE_ENABLED` off,
`Core/Inc/stm32l4xx_hal_conf.h:72`; LPTIM module off,
`Core/Inc/stm32l4xx_hal_conf.h:60`). Backup registers **are** used: the SEU
counter is stored in `RTC->BKP0R` via `HAL_PWR_EnableBkUpAccess()`
(`Core/Src/seu_mitigation.c:191-218`; `Core/Inc/seu_mitigation.h:151-156`;
`docs/dev/seu_mitigation.md:120-126`), which survives reset but provides no
periodic wake. No periodic wake timer is configured in this build.

## 2. (b) What the documentation set requires of the OBSW

| Requirement | Source |
|-------------|--------|
| FreeRTOS "…low-power idle modes compatible with STM32L4 sleep states" | SPF V3 "OBSW Design Description" — `RED_SPF_V3.docx.txt:96` (ToC: §3.6.4) and `:2257` (body, Table 3.18); the same section is numbered §3.6.3 in the chapter-3 extract (`SYS_SPF_V3Chapter3Paragraph3.6.docx.txt:45-46`, where §3.6.4 is Memory Budget) — see §3. Identical sentence in `SW_DREP_Architecture_V01.docx.txt:136` (§3.1) |
| s3 READY — "Post-task idle; available for uplink; controllers in low-power mode" | `SYS_SPF…3.6.docx.txt:137`; `SW_DREP…:202`; `RED_SPF…:2348` |
| s3 READY — "Post-task idle state; low-power mode"; operational constraint "Low-power mode; payload execution not active" | `RED_SPF_V3.docx.txt:700` (Tab. 1.8) and `:708` |
| s4 ACTIVE — "controllers in medium-power mode" | `SYS_SPF…3.6.docx.txt:141`; `SW_DREP…:206`; `RED_SPF…:2352` |
| Power and energy budgets per operational mode | SPF V3 Table 3.14 "Power and energy budget" — `RED_SPF_V3.docx.txt:2026-2159` (title `:2027`; columns `:2030-2036`): TOTAL WITH MARGIN `:2156-2159` = **403.2 mW Critical / 1288.8 mW Active / 633.6 mW Ready** (extract uses decimal commas); OBC row `:2094-2097` = **24 / 60 / 48 mW** and OBC `Uc` `:2098-2104` = **20 / 50 / 40 mW at 100% duty**, in Critical / Active / Ready order. The following paragraph (`:2165`) describes these as expected peak estimates from datasheets and the STM32CubeIDE Power Consumption Tool, with 20% subsystem and 20% total margins — not measurements. |

**What remains unspecified** (checked, not assumed: a grep of the recovered
corpus for `wake`/`wakeup` returns only the s1 INIT rows, "Boot or wake-up
phase" — `RED_SPF_V3.docx.txt:630` and `:2340`, `SW_DREP…:194`,
`SYS_SPF…:129`):

- which MCU low-power mode (Sleep vs Stop 0/1/2) implements the Table 3.14
  mode budgets, in which state;
- measured current (Table 3.14 is a budget, not a measurement) and whether
  that power target is a requirement for V0;
- wake sources, wake latency, sleep-window lengths or any duty-cycle target;
- the behaviour of the HAL 1 ms timebase (TIM6) or of the FreeRTOS tick
  across a sleep/stop;
- what the two watchdogs must do while the MCU sleeps;
- whether "controllers in low-power mode" means the OBC's own MCU, the
  payload/subsystem controllers, or both (both readings fit the text — **not
  resolved here**).

As written, the requirement is satisfiable by the *shallowest* Sleep
implementation; Stop/Standby are not a spec mandate (and are blocked on this
design, §0). The Table 3.14 budgets are not claimed to be met by the current
Sleep-only path: mode mapping, measured current and the V0 requirement status
are open.

## 3. Section numbering: the SPF does not number §3.6 the same way twice

T20 reads "verificare supporto sleep mode compatibile con STM32L4 (SPF
§3.6.4)". **That citation is correct as written.** The correction this section
originally carried is withdrawn: the two copies of the SPF in the recovered
corpus disagree on the sub-numbering of §3.6, and the first draft of this
report read only one of them.

| Copy | Section holding the power-mode requirement | Evidence |
|------|-------------------------------------------|----------|
| `RED_SPF_V3.docx.txt` — the full SPF V3 | **§3.6.4 "OBSW Design Description"**; §3.6.5 is Memory Budget | ToC `:96-97`; body heading `:2256` immediately before the requirement sentence at `:2257` |
| `SYS_SPF_V3Chapter3Paragraph3.6.docx.txt` — the chapter-3 deliverable | **§3.6.3 "OBSW Design Description"**; §3.6.4 is Memory Budget | `:45` (heading), `:46` (requirement), `:230` (Memory Budget) |

The full document's own cross-reference sides with the *extract*: a
memory-budget sentence points at "3.6.4" (`RED_SPF_V3.docx.txt:514`) although
its ToC makes that section §3.6.5. The inconsistency is therefore **inside the
delivered documents**, not in T20's citation.

Consequences, stated exactly:

- T20's original "SPF §3.6.4" **stands**; no renumbering is owed by the board.
- The clash is a second documentation-integrity item for SYS/ELE (alongside
  the EPS MCU identity tracked in issue #94): someone implementing against the
  chapter-3 extract alone would cite the wrong section for both the OBSW
  design description and the memory budget. It is recorded here and in the
  `TASKS.md` row; filing it with SYS/ELE is a decision for the team, not a
  change this PR makes on its own.

(Closest precedent: the day-1 "header PDT 32 B" withdrawal — same class of
finding, a citation read from a single copy of the corpus.)

## 4. (c) What JOS does today — code evidence

| Fact | Evidence |
|------|----------|
| FreeRTOS idle hook **enabled and now enters shallow Sleep** through the HAL on every iteration; WFI returns after an enabled interrupt so idle cleanup can continue | `JOS/Core/Inc/FreeRTOSConfig.h:85` (`configUSE_IDLE_HOOK 1`); `JOS/Core/Src/freertos.c:71-91`; target wrapper in `App/obsw/idle_power.c` (API: `docs/api/idle_power.md`) |
| Tickless idle **not configured**: `configUSE_TICKLESS_IDLE` absent from `FreeRTOSConfig.h` → kernel default `0`; this change does not suppress either tick, and `freertos.c` now rejects a non-zero value at compile time | `Middlewares/Third_Party/FreeRTOS/Source/include/FreeRTOS.h:761-762`; the tickless hook only compiles when enabled (`…/ARM_CM4F/port.c:508-510`, `__attribute__((weak))`); guard in `Core/Src/freertos.c:30-34` |
| One mission idle power-mode entry now exists; **zero** `HAL_PWR_EnterSTOPMode`, `HAL_PWREx_EnterSTOP*`, Standby or Shutdown calls were added | `Core/Src/freertos.c:71-91` (`HAL_PWR_EnterSLEEPMode` at `:76`); other PWR uses remain voltage scaling, clock enable and backup-domain unlock |
| CPU remains at VOS1 + MSI→PLL 80 MHz, Flash latency 4; no Low-power Run transition is attempted | `Core/Src/main.c:316` (`SystemClock_Config`), `:321-323` (voltage scaling), `:331-341` (MSI range 6 / PLL ×40 ÷2 at `:334,338-339`), `:356` (`FLASH_LATENCY_4`) |
| The SPI1 DMA chunk wait also uses `__WFI()`, independently of the new idle Sleep path; it remains bounded by the baud-derived timeout and wakes on DMA IRQ or TIM6 tick | `App/comms/radiolib_hal.cpp:239`; rationale `:7-14` and `:194-196`; timeout `:206`, guard `:230-240`; DMA IRQs `Core/Src/stm32l4xx_it.c:247-255` |
| HAL timebase = TIM6 (1 ms); SysTick = FreeRTOS only | `Core/Src/stm32l4xx_hal_timebase_tim.c:5,79,102`; `Core/Src/stm32l4xx_it.c:198-225` and `:257-273`; `AGENTS.md` §4 |
| Two watchdogs run from sources that do not stop when the core sleeps: IWDG from LSI (~30.8 s guaranteed margin) and the external **STWD100** (`WD_IN` = PC15, requires an *edge* faster than tWD min 1.12 s; max 2.24 s guarantees reset if no edge) | `Core/Src/hw_watchdog.c:36-54` (timeout budget), `:125-143` (kick + STWD100); `Core/Inc/main.h:97-105` (JP1 strap `:100-101`, `EXT_WD_Pin` `:104-105`); refresh cadence 500 ms and single owner: `App/obsw/watchdog.c:443-470,548-549` (`App/obsw/watchdog.h:34`); already noted in `docs/api/obsw.md:48-57` |
| The shipped SPI path *assumes* the DMA keeps progressing while the core is in the WFI sleep | comment `App/comms/radiolib_hal.cpp:222-229`, loop `:230-240`; this assumption is what a deeper mode must re-validate per mode |

The MCU capability is now used in two distinct paths: the pre-existing bounded
DMA wait and the new mission idle Sleep entry. The latter deliberately keeps
the timing contract unchanged and has no persistent "asleep" software state.

## 5. (d) Gap and what sleep/stop would require — with the unknowns

### Sleep path (the shallowest, spec-conformant option)

**Implemented in SFW-01.8:** `idle_enter_sleep_wfi()` in the CubeMX USER CODE
block calls `HAL_PWR_EnterSLEEPMode(PWR_MAINREGULATOR_ON,
PWR_SLEEPENTRY_WFI)` and the hook invokes it through
`idle_power_enter_once()` (API: `docs/api/idle_power.md`). The HAL clears
`SLEEPDEEP` before executing WFI (`stm32l4xx_hal_pwr.c:473-474`; WFI at
`:477-480`). The host helper tests the callable/refusal contract, not MCU
power behavior; ARM disassembly confirms that the idle hook reaches
`idle_power_enter_once` and that `idle_enter_sleep_wfi` and
`HAL_PWR_EnterSLEEPMode` are retained in the image.

The tick stays active, so an interrupt serviced between the idle hook entry and
WFI can delay the next wake by at most one 1 kHz tick. `Core/Src/freertos.c:30-34`
now has a compile-time guard that rejects `configUSE_TICKLESS_IDLE != 0`; a
future tickless change must first replace that bound with an explicit wake
timer and re-validate the timebase, watchdog and DMA assumptions. This is a
code-level guard only: wake latency and current draw remain unmeasured until
target HIL.

The design consequences remain:

- Enter Sleep from the idle task: either `__WFI()` /
  `HAL_PWR_EnterSLEEPMode(PWR_MAINREGULATOR_ON, PWR_SLEEPENTRY_WFI)` in
  `vApplicationIdleHook`, or `configUSE_TICKLESS_IDLE 1` to let the kernel
  suppress the tick for the idle window.
- **Wake latency = the tick.** With both the 1 kHz SysTick (FreeRTOS) and the
  1 kHz TIM6 tick (HAL) enabled, a WFI sleep ends after ≤1 ms — the HAL says
  it explicitly: with WFI entry "tick interrupt have to be disabled if not
  desired as the interrupt wake up source" (`stm32l4xx_hal_pwr.c:440-441`).
  Plain WFI in the hook therefore buys tiny windows; any saving must be
  measured, and suppressing the TIM6 tick would interact with every
  `HAL_GetTick()` timeout in the tree (SPI chunk timeouts, I2C/FRAM, Flash).
- **Tickless as shipped = still Sleep.** The vendored port's tickless path
  stops the SysTick (`…/ARM_CM4F/port.c:521-525`) and executes a plain `wfi`
  (`:583`); a plain WFI is Sleep because Stop requires setting `SLEEPDEEP`
  first — which the HAL does explicitly only for Stop
  (`stm32l4xx_hal_pwr_ex.c:1196-1197`) and clears for Sleep
  (`stm32l4xx_hal_pwr.c:473-474`). Deeper modes need a custom
  `vPortSuppressTicksAndSleep` and/or the `configPRE_SLEEP_PROCESSING` /
  `configPOST_SLEEP_PROCESSING` hooks (`port.c:573-586`).
- Idle-hook contract: the hook must return so the idle task can clean up
  deleted tasks (`Core/Src/freertos.c:81-91`); WFI returns on the next
  interrupt, so it is compatible, but the hook must not block.

### Stop path (only if the team wants real savings)

- **Wake source** — in the current firmware/build the only configured wake
  source is EXTI0 on radio DIO1 (`Core/Src/stm32l4xx_it.c:291-294`); the
  December-design `OBC_EXP_INT` is not configured and no RTC/LPTIM wake timer
  is configured in this build. A periodic
  wake timer (RTC wakeup or LPTIM) must be added to the CubeMX config first,
  and any peripheral change must be reconciled with the OBC V2.0 netlist
  (`AGENTS.md` §4). Until a periodic timer exists, Stop is blocked by the
  1.12 s STWD100 limit and the missing periodic wake schedule; radio DIO1 wake
  is not periodic and cannot guarantee either the WDI edge or the 60 s EPS
  SPI keep-alive.
- **Timebase** — Stop stops all VCORE clocks (HAL doc
  `stm32l4xx_hal_pwr.c:498-505`; Stop 0 notes `stm32l4xx_hal_pwr_ex.c:1170-1174`)
  and on exit the system clock comes back from HSI or MSI, selected by
  `STOPWUCK` (`stm32l4xx_hal_pwr.c:506-508`) — not the 80 MHz PLL
  configuration. `SystemClock_Config()` and Flash latency must be re-applied
  and the HAL tick restarted; every `HAL_GetTick()`-based timeout and the
  FreeRTOS tick accounting must be re-examined. **Not fully verifiable from
  this repo**: per-peripheral clock gating in Stop is RM0351 material (the
  repo vendors the HAL driver, not the reference manual).
- **Watchdogs set the ceiling** — IWDG keeps counting from LSI (no refresh →
  reset in ≤~30.8 s) and the external STWD100 needs a WDI *edge* faster than
  tWD min 1.12 s (earliest possible reset; max 2.24 s guarantees reset if no
  edge) (`Core/Src/hw_watchdog.c:36-54,125-143`), while today the kick
  comes from a 500 ms monitor task that does not run during a sleep
  (`App/obsw/watchdog.c:443-470,548-549`; `App/obsw/watchdog.h:34`). Any Stop
  design needs a periodic wake/keeper that produces the WDI edge faster than
  1.12 s (and a periodic wake schedule for the EPS keep-alive/timebase), or
  the JP1 strap disabling the external WD (`Core/Inc/main.h:97-105`, JP1 at
  `:100-101`); a radio DIO1 wake cannot provide that schedule.
  What the watchdogs *should* do in low-power is **not specified** — SYS/ELE + HIL.
- **DMA / bus quiescence** — the radio path relies on DMA + IRQ while the
  core waits (`App/comms/radiolib_hal.cpp:7-14,222-240`), FRAM is on I2C1.
  In Stop the DMA clocks stop, so Stop may only be entered with no transfer in
  flight; no such gate exists today, and building one touches task/ISR
  interaction (out of scope for this shallow-Sleep increment).
- **Validation** — power draw and wake behaviour need hardware (HIL, issue
  #54). The Ceedling host suite covers arithmetic (e.g. timeout math), never
  MCU power states.

## 6. (e) Current state and next qualification steps

1. **T20 remains a closed documentation verification** (PR #96): capability
   present, and the §3.6 numbering clash recorded.
2. **SFW-01.8 is in progress, not Done.** The minimal HAL/WFI Sleep path is
   implemented with the existing ticks; this addresses the previously open
   implementation choice between an empty idle loop and shallow Sleep. It does
   not answer whether SYS requires deeper savings, and no current reduction is
   claimed from compilation or host tests. SPF V3 Table 3.14 budgets are not
   claimed to be met: which low-power mode implements them, measured current,
   and whether the target is a requirement for V0 remain unspecified.
3. **Do not start Stop/Standby/tickless** before SYS/ELE answer: (a) whether
   "low-power mode" in the s3 row binds the OBC MCU at all; (b) the watchdog
   policy in low power; (c) the periodic wake source; and (d) the EPS SPI
   keep-alive transaction/ICD. Stop is additionally blocked now by the
   STWD100 1.12 s limit and the absence of a periodic wake timer; radio DIO1
   wake is not periodic and cannot guarantee either the WDI edge or the 60 s
   EPS keep-alive. DMA quiescence and clock restoration then need a target
   design and tests.
4. Target acceptance still requires measured current, observed wake on the
   SysTick/TIM6 and radio/DMA interrupt paths, continued watchdog refresh and
   task cleanup, and a bounded TX/RX soak. Record exact firmware and board
   revisions. Host tests cannot establish any of these.

## 7. Verification and unverified target behavior

Verified on the SFW-01.8 code with Arm GNU 14.3.Rel1, Ceedling 1.0.1 and
cppcheck 2.13.0:

- `make release` — exit 0; release image text 77,700 bytes before CRC stamping.
- `make crc-stamp` — exit 0; stored CRC verified by `fw_crc_stamp`.
- `ceedling test:test_idle_power` — 4/4 passed. Removing `enter_sleep()` as a
  mutation produced exactly three expected callback-count failures (1/4
  passed, 3 failed) and exit 1; the source was restored byte-identically
  (SHA-256 `0315fa71879d00700a6870e641d9accad619a04a2a9fa43cf552c4bfea9e0fe6`)
  and the test returned to 4/4.
- `make test` — 489/489 passed, exit 0.
- `make coverage` — enforced gate exit 0; 96% total lines in the scoped report
  (2164/2235), and `idle_power.c` 100% lines/branches (5/5 lines, 2/2
  branches).
- `make cppcheck`, `make cppcheck-canary`, `make cppcheck-includes`, and
  `make cppcheck-includes-proof` — exit 0; 36 translation units checked, no new
  suppression.
- `arm-none-eabi-objdump` — `vApplicationIdleHook` branches to
  `idle_power_enter_once`; `idle_enter_sleep_wfi` loads the HAL constants and
  branches to `HAL_PWR_EnterSLEEPMode`. This proves link reachability, not
  target execution.
- `freertos.c` retains CRLF line endings (167 CRLF, zero bare LF) and
  `git -c core.whitespace=cr-at-eol diff --check` is clean.

**Not run:** no STM32 target was present. Current draw, actual WFI entry/wake,
wake latency, watchdog refresh, radio/DMA operation across idle Sleep and idle
cleanup on target are unverified. Stop, Standby, tickless idle and any periodic
wake source remain unimplemented. CI must be read on the exact PR head.

## 8. Sources

- SPF V3 §3.6 extract: `SYS_SPF_V3Chapter3Paragraph3.6.docx.txt` (lines cited
  above), recovered copy under `sp_findings/spf_v3/` — **outside this repo**.
- `RED_SPF_V3.docx.txt` (including Table 3.14 power/energy budget, `:2026-2159`),
  `SW_DREP_Architecture_V01.docx.txt`,
  `ELE_DREP_Architecture_V01.docx.txt` — same location.
- Repo evidence: paths cited inline; vendored HAL `HAL_PWR_EnterSLEEPMode` and
  the ARM disassembly for the new call path. The historical "no power-mode
  call" grep applied to the T20 snapshot, not to this SFW-01.8 revision.
