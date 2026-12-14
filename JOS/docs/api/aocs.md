# AOCS API — Attitude Control (`App/aocs/`)

> **Status on the OBC: STUB.** `App/aocs/aocs.c` is 46 lines. `aocs_init()` is a
> no-op, `aocs_task()` polls nothing (its body is a `TODO` plus the watchdog
> kick), and `aocs_task_create()` is **not called from `main()`**. The AOCS
> control law does not live here — see below.

## Who owns what (corrected)

An earlier revision of this file said *"The OBC also acts as the AOCS
microcontroller"* and documented `iis2mdc_init()`, `asm330lhh_init()`,
`aocs_bdot_step()`, `aocs_ekf_predict()` and `aocs_ekf_update()` as existing
functions with *"Status: integrated"*. **None of those five functions exists
anywhere in `App/`**, and the claim contradicts both the SPF and the header of
`aocs.c` itself.

The SPF's subsystem interface table is explicit about the split:

| Subsystem | Key components | Interface to OBC |
|---|---|---|
| OBC | STM32L496VGT3, 4 Mbit FRAM, 4x TMP1827 | — |
| **AOCS** | **STM32L496VGT3, 2x IMU+MAG, magnetorquers** | **Subsystem SPI (slave)** |
| EPS / PDU | STM32L496VGT3 (SPF V3 Table 3.9 – EPS Overview / ELE_DREP "EPS board specifications"; contested — SPF V3 Table 1.10 – Subsystems State Table / Table 2.2 – Operability Table / §3.6.4 OBSW Design Description and SPF V00 Table 2.8 – Subsystem states per operational mode / Table 3.2 – Operability of the service types and SW_DREP §2.1 Multi-processor architecture / §3.2 Interrupt-driven communication / §3.6 Battery management integration / §11.5 bms.h – battery management interface say STM32L1; see issue #94), MP2650, BQ76905 (contested — SPF V3 Table 3.9 – EPS Overview / Table 3.13 – Batteries characteristics and ELE_DREP "EPS board specifications" / "I2C for on-board peripherals" say BQ76905 on the EPS/PDU board; SPF V3 Table 2.3 – Operational Database `T_BATTERY_SOC`, SPF V00 Table 3.3 – Operational Database and SW_DREP §3.6 Battery management integration / §11.5 bms.h – battery management interface say BQ27441, while Schede.xlsx `CELLHOLDER-REQ-004/012` place the BQ76905 monitor on the Cell Holder; see issue #94), LTC4368 | Subsystem SPI (slave) |

So: the satellite carries a **separate AOCS board with its own STM32L496VGT3**.
B-dot and the nadir-pointing EKF execute *there*. On the subsystem SPI the
**OBC is master and the AOCS is slave**, i.e. the OBC polls and reads; it does
not run the control law. The physical link is the Y-sliding plate, power and
SPI together through a MillMax `854-22-020-20-001101` pogo-pin cableless
connector (SPF §3.3.2). This bus is separate from the payload SPI.

`App/aocs/aocs.c` therefore holds the **OBC side only**: the polling task and
the telemetry it consumes.

## EPS telemetry read path (corrected)

An earlier reading of this interface treated the EPS/PDU row above as if the
OBC read the battery and charger quantities over the **subsystem SPI** to an
EPS microcontroller. `SW_DATA_TYPES.xlsx` (sheet `Data Types`) does not
support that: all five EPS quantities in the housekeeping beacon are read by
**EPS** on bus `CHG_I2C`, the charger-IC bus. The `Address` column carries
`0x26` for `V_BAT` **only**; for the other four rows that cell is **empty**
(no documented address), so `0x26` must not be copied across the row:

| Quantity | Type | Read by | Bus | Address | In HB |
|---|---|---|---|---|---|
| `V_BAT` | Digital, 8 bit | EPS | `CHG_I2C` | `0x26` | Yes |
| `BAT_SOC` | Digital, 8 bit | EPS | `CHG_I2C` | *(empty)* | Yes |
| `BAT_TEMP` | Digital, 8 bit | EPS | `CHG_I2C` | *(empty)* | Yes |
| `I_BAT_CHG` | Digital, 8 bit | EPS | `CHG_I2C` | *(empty)* | Yes |
| `I_BAT_DSG` | Digital, 8 bit | EPS | `CHG_I2C` | *(empty)* | Yes |

`AOCS_PWR_CONS` and `SC_CHG` are also EPS-owned; their bus is left as `/`
(unassigned) in the same sheet. `BAT_STATUS`, `LINES_FAULT`, `AOCS_STATUS`
and `OBC_STATUS` are read by EPS/AOCS/OBC on the `EPS`/`INTERNAL` bus — *not*
from the charger.

Consequences, recorded here because they contradict the current model:

- The charger IC (`MP2650`) sits on the EPS **`CHG_I2C`** bus and the EPS
  reads it there; the OBC does not touch it. `RED_FDIR_V2.xlsx`
  (FDIR-EPS-EL-03) independently describes the charger as monitored *via I²C
  to the charger IC*, and the battery monitor (FDIR-EPS-EL-05) as a **separate
  IC** from the EPS µC. That corroborates the bus assignment above.
- The **subsystem SPI** remains the link to the **AOCS** board (see the
  architecture section). The EPS SPI row is about the EPS heartbeat/control
  link, not about carrying `V_BAT`/`BAT_SOC`/currents.
- The `CHG_I2C` bus lives **inside the EPS**: the EPS MCU reads the charger,
  and the OBC never reads it directly. So the OBC-side seam for these
  quantities is **not** an I²C access — it stays the **EPS subsystem
  interface**, `bms_poll()` over the subsystem SPI (see
  `JOS/App/bms/bms.c:6-8`), which is what `App/bms` already models. An earlier
  revision of this document stated the OBC seam was *"an I²C read at 0x26"*;
  that was false and is corrected here.

`SW_DATA_TYPES.xlsx` carries **no release status** (its fields include
"da valutare"/TBD), so this is the best available evidence, not an approved
baseline — to be confirmed with the EPS subteam.

## OBC-side contract — what the SPF actually fixes

Two telemetry entries (SPF operational database, "TELEMETRY PARAMETERS",
naming prefix `T_`):

| Telemetry | Pos | Len | Type | Values / scale |
|---|---|---|---|---|
| `T_AOCS_MODE` | 20 | 1 B | Integer | `0` = Detumbling, `1` = Nadir-Pointing |
| `T_ANGULAR_RATE` | 21 | 6 B | Integer (signed) | 3 axes, 2 B per axis, deg/s; raw → deg/s via the IMU datasheet scale factor |

### `AOCS_STATUS` (4 states) is not `T_AOCS_MODE` (2 values)

These are **two different things** and must not be conflated, which is what an
earlier revision of `aocs.h` did:

| | `AOCS_STATUS` | `T_AOCS_MODE` |
|---|---|---|
| **What it is** | the AOCS **subsystem state** | a **telemetry** parameter |
| **Source** | `SW_DATA_TYPES.xlsx`, row `AOCS_STATUS` | SPF operational database, pos 20 |
| **Width / size** | 2 bit, in the beacon `STATUS` byte (bits 3–4) | 1 B (**1 byte**; 2 states used) |
| **Read by / bus** | AOCS, `INTERNAL` | OBC telemetry uplink |
| **Values** | **four**: OFF, DET, POINTING, FAULT | **two**: `0` = Detumbling, `1` = Nadir-Pointing |
| **In housekeeping** | Yes (beacon STATUS byte) | Yes (logged every beacon) |

So the 4-state model lives in `AOCS_STATUS`; `T_AOCS_MODE` is a 2-valued
projection of it. `aocs.h` now carries both: `aocs_state_t` (OFF/DET/POINTING/
FAULT) and the unchanged `AOCS_MODE_DETUMBLING`/`AOCS_MODE_NADIR_POINTING`
values, plus the explicit conversion `aocs_state_to_tlm_mode()`.

`SW_DATA_TYPES.xlsx` lists the four states in the order OFF, DET, POINTING,
FAULT but **gives no numeric codes**. `aocs.h` numbers them 0–3 in that
listing order: the numeric codes are a **declared assumption**, pending
confirmation by the AOCS subteam (the sheet has no release status — see
above). If different codes are assigned, only the enum changes.

**The FAULT/OFF → telemetry gap.** `T_AOCS_MODE` is a 1-byte field carrying
only two codes, so it has **no defined encoding for OFF or FAULT** — a real
gap in the source documents, not something to invent.
`aocs_state_to_tlm_mode()` therefore uses a conservative, declared encoding:
**OFF and FAULT both project to `0` (Detumbling)**. Value `1` asserts
*"Nadir-Pointing", i.e. the satellite is under control*; emitting it while the
AOCS is off or faulted would tell ground to stand down when it must not. The
OFF/FAULT condition itself is carried by `AOCS_STATUS` (the
2-bit field, the correct channel for all four states) — not squeezed into
`T_AOCS_MODE`. The choice is declared in the header and in the PR body, and
lives in one function so it can be revisited once the AOCS subteam defines a
telemetry code for FAULT.

The OBC is required to log `T_AOCS_MODE` in every beacon, and to monitor
`T_ANGULAR_RATE` against a critical-event threshold of **10 deg/s on any
axis**. Ground additionally alerts if detumbling persists longer than expected
(ground-side check).

Rate thresholds, **each with a different role — they are not
interchangeable**:

| Threshold | Value | Where it applies |
|---|---|---|
| Tumbling, X/Y | 10 deg/s | LEOP definition of "tumbling" (SPF §1.5) |
| Tumbling, Z | 20 deg/s | Same definition (see the inconsistency note below) |
| Critical event | 10 deg/s | Any axis, on `T_ANGULAR_RATE` |
| B-dot → EKF handover | 5 deg/s | All axes, in s3/s4 (SPF §3.6.1 notes) |

The constants live in `aocs.h` with their citations. Nothing else about this
interface is defined in code yet, on purpose.

## Reference: what the AOCS board does (not OBC code)

Recorded here because it defines the data the OBC will consume, **not** as
something to implement on the OBC:

- **Detumbling (B-dot)** — uses *only the magnetometers*, differentiated to
  derive the corrective dipole: `m(k) = −k·Ḃ(k)`, with
  `Ḃ(k) = −B(k) × ω₀(k)`. The IMU is used only to decide whether the target
  rates have been reached. Magnetorquer duty cycle 50 %, so the magnetometer
  stays undisturbed during acquisition.
- **Transition to nadir-pointing is commanded from GROUND**, not autonomous.
- **Nadir-pointing (EKF)** — target accuracy ±20°. The EKF uses IMU,
  photodiodes and magnetometers; the magnetometers are put on standby while
  the magnetorquers are working. Once per orbit the software resets the IMU to
  remove drift and reacquires a sun vector, immediately after eclipse, to
  minimise albedo disturbance. The pointing law is a manually tuned PD
  controller; a Sliding Mode Control variant is under study.

## Blockers — what is NOT specified, and why no driver exists yet

Writing an OBC-side driver today would mean **inventing a wire protocol**. The
delivered documentation specifies none of:

- the SPI frame format (request opcode, reply layout, field order);
- the register map / command set, or how the OBC asks for `T_AOCS_MODE` and
  `T_ANGULAR_RATE`;
- the baud rate, clock polarity/phase, chip-select line and pinout;
- the OBC-side polling rate;
- endianness and the numeric scaling beyond *"scale factor from IMU
  datasheet"*;
- timeouts, retry policy, CRC or any reply validation;
- the OBC→AOCS command that changes mode *even though* the SPF says the
  transition is ground-commanded — no telecommand is mapped to it;
- a telemetry code for `AOCS_STATUS = FAULT` (and `OFF`) in the 1-byte
  `T_AOCS_MODE` field — the field carries only two codes, so OFF/FAULT are a
  documented gap, resolved conservatively in `aocs.h` (see above);
- how an AOCS power-on-kill is reported.

These belong in an **OBC↔AOCS ICD**. Until it exists, `aocs.h` carries only
the SPF-fixed values, and the driver stays unimplemented.

## Open findings for the team (recorded, deliberately not resolved here)

1. **Tumbling predicate — the SPF contradicts itself.** §1.5 (LEOP): below
   "tumbling" while the rate about X *or* Y exceeds 10 deg/s, **or** about Z
   exceeds 20 deg/s. §3.3.3: "if the angular rate about x or y axis is bigger
   than 10 deg/s **and** the one about z axis is bigger than 20 deg/s". `or`
   vs `and` changes the predicate materially. One of the two must win.
2. **Task priority order.** The SPF's RTOS table gives
   `watchdog > AOCS > comms > state machine > payloads > idle`. The OBC
   currently runs `watchdog` (High) above `state_machine` (AboveNormal) above
   the comms tasks (Normal / BelowNormal) — i.e. **comms and state machine are
   inverted** relative to the SPF, and `aocs` at `osPriorityNormal` is not
   strictly above comms. This is a scheduling change with real consequences
   for the safety path, so it is not being flipped silently.
3. **The bus list omits this link.** The OBSW bus enumeration names
   `OBC ↔ EPS` but not `OBC ↔ AOCS`, even though the interface table lists
   both as subsystem-SPI slaves.
4. **§3.2/§3.3 attribution.** The subsystem/software table attributes
   "B-dot, EKF" to `App/aocs` (OBC firmware), which contradicts the interface
   table placing the AOCS MCU on its own board.

## Next implementable steps (no invention required)

1. Call `aocs_task_create()` from `main()` so the task exists and is
   watchdog-monitored. It is blocked today only by the driver above; creating
   it makes "AOCS monitored" true rather than absent.
2. Consume `T_AOCS_MODE` in the beacon payload once the ICD lands — the
   requirement to log it every beacon is already specified. When the beacon's
   `STATUS` byte is assembled (payload work, not this module), populate the
   2-bit `AOCS_STATUS` field from `aocs_state_t` so OFF/FAULT are not lost;
   `T_AOCS_MODE` alone cannot carry them.
3. Everything else waits on the OBC↔AOCS ICD.
