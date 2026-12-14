# EM bench bring-up — prerequisites and executable checklist (SFW-01.5)

Status: **preparation only; no bring-up executed.** No OBC EM, TELECOM or Y−
board is present in this session; no bring-up step has been executed and no
PASS, measurement or board revision is claimed. Preparation and host tests can
start now, but target execution cannot start on board/harness arrival alone:
P5–P7 additionally require released December OBC/Y− schematics (expander bit
map, A0–A2 straps), a released COMMS schematic/ICD with the J3 pin map and a
firmware image implementing the expander path; P8 requires the EPS ICD, EPS CS
assignment/binding and an implemented `bms_poll()` transaction. **P5–P8 are
BLOCKED** until those prerequisites exist.

## 1. Scope and authority

The EM bench is the first powered OBC + TELECOM + Y−/expander assembly used to
validate the flight software. It is not a qualification campaign. The
authoritative inputs available today are:

| Input | Date / identity | What it fixes |
|---|---|---|
| OBC V2.0 gerber + BOM | 2026-04-08, Nicola Gaiani, `ELE_april2026_orders` | April OBC fabrication artwork and BOM |
| TELECOM schematic | 2026-04-18, `TTC_SCH_BoardAntenna.pdf`, KiCad 9.0.5 | April COMMS J3 pinout; J3.4 fused `DEPLOY_SENSE`/`LoRa_NRST`, J3.5 unconnected; **Rev field empty** |
| `TTC_DREP_COMMSArchitecture_V01` | 2026-04-06, V01 (TT&C architecture document) | Tab. 8 lists `DEPLOY_SENSELoRa_NRST` on J3 pin 4; text confirms the two signals share one OBC GPIO |
| `Schede.xlsx` requirement roll-up | 2026-12-12, Jacopo Coccimiglio | December requirement set; no version/release state |
| `StatusUpdate_202612` | 2026-12-03, Alessandro Vignato | OBC EM and FlatSat "AWAITING DELIVERY" |

No EM/FlatSat bring-up procedure, bench ICD or instrument list exists in
SharePoint. This document is a prepared checklist, not an approved procedure:
ELE/SYS must review it against the delivered hardware and the design-freeze
ICD before execution.

## 2. Prerequisites

| Item | Why it is needed | Current status | Blocking consequence |
|---|---|---|---|
| OBC EM (V2.0) | Board under test | **AWAITING DELIVERY** (03/12 status) | No power-on, no MCU boot, no software step |
| TELECOM board | COMMS/radio side | Delivery not confirmed; QM "ON HOLD" | No radio init/TX/RX |
| Y− / GPIO expander board | Drives CS/reset and reads BUSY/DIO1/DIO3/DEPLOY_CONFIRM in the December design | **Absent** | Radio control and deploy sensing cannot be exercised through the flight path |
| Harness drawing + mating connectors | OBC J6 ↔ TELECOM J3 ↔ Y−; the V2.0 J6 does not expose the radio/deploy nets | **Absent** | A safe pin-to-pin harness cannot be built from the available documents |
| December OBC and Y− schematics | Expander bit map, A0–A2 straps, `OBC_EXP_INT` pull-up | **Absent from SharePoint** | Expander address and pin map cannot be confirmed; fail-closed driver stays unconfigured |
| Released COMMS schematic/ICD (J3 pin map) | Fixes the J3 pin for `LoRa_NRST`/`RESET_RADIO` and `DEPLOY_SENSE` under `BRIDGEMINUS-REQ-006` | **Absent** — April schematic has Rev empty and J3.4 fused, J3.5 unconnected | P5 reset probe point and P7 deploy probe cannot be fixed |
| ICD (J6/J11, harness, COMMS J3) | Design-freeze deliverable, 28–29/12 | **Absent** | No released interface authority for the bench |
| Firmware implementing the expander path | Drives `RESET_RADIO`/CS and reads `LORA_BUSY`/`DIO1`/`DIO3`/`DEPLOY_CONFIRM`/`OBC_EXP_INT` through the OBC expander | **Absent at this head** — flight firmware binds native GPIOs PA4/PB1/PB0/PC4 and the PB1 mux (`App/comms/radiolib_driver.cpp:89-101`; `App/comms/radiolib_hal.h:44-55`), and `main.c:224` ignores the `lora_init()` return | P5–P7 cannot execute through the flight path even with hardware |
| EPS ICD, EPS CS assignment/binding and `bms_poll()` transaction | Battery telemetry and 60 s keep-alive | **Absent** — `bms_poll()` returns `-1` (`App/bms/bms.c:164-191`; `docs/api/bms.md:14,23-27`) | P8 BLOCKED |
| EPS board + Cell Holder + harness | EPS link and cell monitor under test | Not confirmed | P8 BLOCKED |
| Bench PSU with current limit | First power-on, protection | Not confirmed | Do not power an unverified assembly without it |
| DMM | Rail/continuity checks | Not confirmed | Basic incoming inspection blocked |
| Oscilloscope | Clock, reset, watchdog, rail ripple | Not confirmed | No waveform evidence |
| Logic analyzer (≥8 channels) | SPI, CS, BUSY, DIO1, LoRa reset (ICD pin), DEPLOY_SENSE, `OBC_EXP_INT`, I2C | Not confirmed | No digital evidence for the radio path |
| SWD probe + SWO | Flash/debug and timing observation | Not confirmed | Cannot flash or inspect the target |
| RF attenuator / shielded enclosure + known-good peer | Radio TX/RX without radiating | Not confirmed | Do not transmit unattenuated on the bench |
| Passive deploy fixture approved by ELE | Both deploy states without actuating the knife | **Absent** | Deploy sampling cannot be executed safely |
| ESD protection | Board handling | Not confirmed | Hardware risk |

**Do not substitute the April V2.0 J6 pinout for the December J6/J3 harness.**
The April J6 carries INT1/INT2, SPI1/SPI2 bus, I2C2_CAM, I2C4_EXT, USART, NRST,
POK_OBC, TEMP_GPIO_IN, +VBAT and GND. It carries no `CS_TTC`, `LoRa_BUSY`,
`GPIO_INT`/`DIO1`, `LoRa_NRST` or `DEPLOY_SENSE`; the BOM has no MCP23017.
The December requirements move those signals to the Y− expander and add
`OBC_EXP_INT` on J6.13. The harness is therefore an ELE/ICD deliverable.

## 3. Facts the bench must respect

### 3.1 TELECOM J3 (COMMS side)

| Pin | Net | Pin | Net |
|---|---|---|---|
| 1 | GND | 13 | LoRa_BUSY |
| 2 | +VBAT | 14 | CS_TTC |
| 3 | DEPLOY_CMD | 15 | GPIO_INT (= DIO1) |
| 4 | DEPLOY_SENSE + LoRa_NRST (fused net; April schematic) | 16 | NC |
| 5 | NC (unconnected stub; April schematic) | 17 | NC |
| 6 | NC | 18 | TEMP_OUT |
| 7 | SPI_CLK | 19 | TEMP_IN |
| 8 | SPI_MISO | 20 | GND |
| 9 | SPI_MOSI | | |
| 10–12 | NC | | |

**The J3 pin map is not confirmed.** The only available COMMS schematic
(`TTC_SCH_BoardAntenna.pdf`, TELECOM, 2026-04-18, Rev field empty, KiCad 9.0.5)
wires J3 pin 4 to a junction that ties `DEPLOY_SENSE` and `LoRa_NRST` into one
fused net, and leaves J3 pin 5 unconnected (stub). `TTC_DREP_COMMSArchitecture_V01`
Tab. 8 (extract line 401) lists `DEPLOY_SENSELoRa_NRST` on pin 4, and its text
says the two signals are multiplexed onto a single OBC GPIO. The December
requirement `BRIDGEMINUS-REQ-006` (`Schede.xlsx`, cell A139) requires the LoRa
module NRESET to be driven only by `RESET_RADIO`, on a net connected to no
other signal — but no released COMMS schematic or ICD exists showing the
resulting J3 pin assignment. Until that released document, the J3 mapping is
**not confirmed**; in particular **J3 pin 5 is not a valid `LoRa_NRST` probe**.

The module in this April schematic is a LoRa126XF30/SX1268: NRESET ←
`LoRa_NRST`, BUSY → `LoRa_BUSY`, NSS ← `CS_TTC`, DIO1 → `GPIO_INT`, DIO3
unconnected, VCC = 5 V, ANT → J2. The December status update names a
LoRa1262F30-433TCXO QM module; that identity change is a TT&C confirmation
item, not a bench assumption.

### 3.2 OBC V2.0 J6 (April)

20-pin connector: INT1/INT2, SPI1_*_BUS, SPI2_*_PAY, I2C2_*_CAM, I2C4_*_EXT,
USART, NRST, POK_OBC, TEMP_GPIO_IN, +VBAT, GND. No radio/deploy net and no
on-board expander.

### 3.3 December requirement set (not a released schematic)

- `OBC-REQ-022`: new J6 pinout; pin 11 `OBC_EXP_SCL`, 12 `OBC_EXP_SDA`,
  13 `OBC_EXP_INT`; three SPI groups (CAM, CLOUD, BUS); no INT1/INT2/POK_OBC.
- `OBC-REQ-025/026`: the six CS and `RESET_RADIO`, `LORA_BUSY`, `LORA_DIO1`,
  `LORA_DIO3`, `EN_BURN`, `DEPLOY_CONFIRM` are on the OBC expander on Y−.
- `YMINUS-REQ-018/019/020/021/022`: expander outputs/inputs, open-drain
  `CS_CLOUD`/`NRST_EPS`/`NRST_AOCS`, CS inactive high when unconfigured, CS
  pulled up to always-on 3.3 V except `CS_CLOUD` to the switched CLOUD rail
  (`YMINUS-REQ-023`).
- `BRIDGEMINUS-REQ-006`: LoRa NRESET driven only by `RESET_RADIO`, no other
  signal on that net.
- `OBC-REQ-017/018/019`: internal oscillator, no external crystal, 5 % time
  accuracy, ground sync.
- `OBC-REQ-052`: STWD100 reset within 2.24 s worst case (1.6 s typ, 1.12 s
  min); JP1 2-3 enables the watchdog in integration.
- `EPS-REQ-069/070`: EPS resets the OBC after 60 s without SPI, repeating
  every 60 s.

**Battery-monitor identity is not settled.** Two readings exist in the
delivered set and neither is waived by a released board/ICD:

- `CELLHOLDER-REQ-004/012` (`Schede.xlsx`, cells A270/A278) and `EPS-REQ-009`
  (cell A318) specify a **BQ76905** monitor on the Cell Holder, with its I²C
  interface on `MONITOR_SCL`/`MONITOR_SDA` at J9.13/J9.14 through 1 kΩ series
  resistors. `EPS-REQ-009` measures the pack through that Cell Holder monitor.
- `SPF V3` telemetry `T_BATTERY_SOC` (extract line 1225) and `SPF V00`
  `T_BATTERY_SOC` (extract line 1016) describe a **BQ27441** gas gauge via
  EPS; `SW_DREP_Architecture_V01` §3.6 and §11.5 also say BQ27441.
- `TASKS.md` open decision 6 records the BQ76905/BQ27441 contradiction as
  unresolved; ELE confirmation is pending.

The design is recorded as "Implemented (schematic), PCB 0"; the OBC/Y−
schematics and the ICD are not in the corpus. The bench checklist below stops
at the boundary of what those documents define.

## 4. Executable checklist (only with prerequisites met)

**PASS rule (fail-closed).** A step may be recorded `PASS` only when every
prerequisite for that step has passed and every listed criterion and piece of
evidence is present. If any prerequisite, criterion or required evidence is
missing, the step is recorded `BLOCKED` with the named blocker — never `PASS`,
never an inferred or partial `PASS`. A `BLOCKED` prerequisite blocks every
downstream step. No step in this document is claimed executed.

### P0 — Incoming inspection and identity (no power)

- **Prerequisite:** boards delivered, ESD protection, DMM.
- **Action:** record board silkscreen revision, serial numbers, BOM
  differences from OBC V2.0/TELECOM, connector keying and damage; verify no
  short between +VBAT and GND; photograph the assembly.
- **Pass:** identity and revision recorded; no short; connectors mate without
  force.
- **Evidence:** photographs, DMM readings, delivery documents.

### P1 — First power and MCU boot (current-limited)

- **Prerequisite:** P0 pass; bench PSU; SWD probe; approved harness; documented
  board current limit.
- **Action:** record the numeric current limit and its board-documentation
  source (if no documented limit exists, stop: P1 is BLOCKED); build the clean
  image from the recorded commit and stamp it with `make crc-stamp`
  (`AGENTS.md:64-65`; `docs/dev/building.md:306-317`) before flashing; apply
  +VBAT, measure rails, flash the stamped image, attach SWD/SWO, capture boot
  output and MCU identity.
- **Pass:** clean image built from the recorded commit and stamped with
  `make crc-stamp` before flashing; recorded numeric current limit justified
  against board documentation; rails within the board specification; MCU
  boots; image commit and SHA-256 match the record; no unexpected reset.
- **Evidence:** PSU log including current limit, rail measurements, SWD ID,
  boot log, build/stamp log, image digest (commit + SHA-256).
- **Blocked if:** no documented current limit; harness/ICD missing; board
  revision differs from the documented one; image not stamped.

### P2 — Clock, timebase and watchdog

- **Prerequisite:** P1 pass; oscilloscope on SWO/debug or a test point;
  ELE-approved safe method to induce a deliberate watchdog reset.
- **Action:** verify the internal-oscillator timebase and the 1 kHz
  HAL/FreeRTOS ticks; measure the STWD100 WDI edge interval; confirm JP1
  position; induce and observe a deliberate STWD100 watchdog reset using the
  ELE-approved safe method (if ELE approval or the safe method is missing, P2
  is BLOCKED).
- **Pass:** tick period measured within the 5 % time-accuracy requirement
  (`OBC-REQ-018`; internal oscillator per `OBC-REQ-017`); measured WDI edge
  interval < 1.12 s; deliberate STWD100 watchdog reset observed and matching
  `OBC-REQ-052`.
- **Evidence:** scope captures (WDI edge, reset), tick logs, JP1 photograph,
  reset observation log.
- **Blocked if:** ELE approval or safe method for the deliberate reset is
  missing; tick period or WDI edge cannot be measured.
- **Note:** the 5 % limit is a requirement threshold; record the measured
  value and compare it with the threshold. Do not claim compliance beyond the
  measurement.

### P3 — I2C expander discovery (read-only)

- **Prerequisite:** P1 and P2 pass; Y−/expander board and its released
  schematic; logic analyzer on SCL/SDA.
- **Action:** scan `0x20..0x27` read-only, record which address responds,
  measure the A0–A2 straps, read `IODIR`/`IPOL`/`OLAT` without writing, and
  compare each read with the ELE bit map.
- **Pass:** exactly the documented address responds; A0–A2 strap measurement
  matches the released schematic; read-only `IODIR`/`IPOL`/`OLAT` values match
  the ELE bit map; no bus error.
- **Evidence:** scan log, I2C capture, register dump, strap measurement.
- **Blocked if:** documented address, A0–A2 strap or ELE bit map is absent.
  The driver is fail-closed and must not be initialised with a guessed address.

### P4 — SPI buses and CS idle states

- **Prerequisite:** P3 pass; harness; logic analyzer; released ICD/ELE bit map;
  expander configured per the ELE bit map.
- **Action:** verify SPI clock polarity and idle levels for all SPI groups
  against the released ICD/ELE bit map; check every CS is inactive high before
  and after expander configuration; run a bounded loopback only if the harness
  provides one.
- **Pass:** SPI clock polarity/idle levels verified for all SPI groups against
  the released ICD/ELE bit map; all CS lines inactive high before and after
  expander configuration per `YMINUS-REQ-021/022`; no bus contention; loopback
  transfers the expected pattern if the harness provides a loopback path
  (otherwise the absence of a harness loopback path is recorded explicitly).
- **Evidence:** captures, register dump, loopback log or recorded absence of a
  loopback path.
- **Blocked if:** released ICD/ELE bit map is missing; CS default states cannot
  be verified.

### P5 — Radio reset, BUSY and initialization

- **Status: BLOCKED** — at this head the flight firmware binds native GPIOs
  PA4 (`CS_TTC`), PB1 (`LoRa_NRST`/`DEPLOY_SENSE` mux), PB0 (`DIO1`) and PC4
  (`BUSY`) (`App/comms/radiolib_driver.cpp:89-101`;
  `App/comms/radiolib_hal.h:44-55`), implements none of `RESET_RADIO`,
  `LORA_DIO3`, `DEPLOY_CONFIRM`, `OBC_EXP_INT`, and `main.c:224` ignores the
  `lora_init()` return. The released December OBC/Y− schematics, expander bit
  map/A0–A2, released COMMS schematic/ICD with J3 pin map, and an
  expander-path firmware image are absent.
- **Prerequisite (all required):** P4 pass; TELECOM board; RF
  attenuator/shielded enclosure; released December OBC + Y− schematic with
  expander bit map and A0–A2 straps; released COMMS schematic/ICD with J3 pin
  map; logic analyzer on the J3 pin fixed by the released ICD; firmware image
  implementing the expander path (commit/image recorded).
- **Action:** drive `RESET_RADIO` through the expander, measure the active-low
  pulse on the J3 pin fixed by the released COMMS ICD (April schematic: J3.4
  is fused `DEPLOY_SENSE`/`LoRa_NRST`; J3.5 is unconnected and not a valid
  `LoRa_NRST` probe), release, run the radio init path, read BUSY through the
  expander input.
- **Pass:** pulse meets the released SX1268/driver limit; BUSY is observed and
  read correctly; init return is checked and recorded as success with no
  hidden timeout.
- **Evidence:** J3 capture at the ICD-defined pin, expander register log, init
  status.
- **Blocked until:** the prerequisites above exist and their documents and
  firmware commit/image are recorded.

### P6 — TX/RX with an RF peer (attenuated)

- **Status: BLOCKED** — same prerequisite gap as P5: the release
  ICDs/schematics and expander-path firmware image are absent.
- **Prerequisite:** P5 pass; known-good peer; attenuator/enclosure; legal
  frequency authorization for the bench; released December OBC + Y− schematic
  with expander bit map/A0–A2; released COMMS schematic/ICD with J3 pin map;
  expander-path firmware image (commit/image recorded).
- **Action:** send one bounded known payload, confirm the peer receives it;
  send one peer frame, confirm DIO1 at the J3 pin fixed by the released ICD,
  `OBC_EXP_INT` at J6.13 and the target payload.
- **Pass:** payload matches; DIO1 and `OBC_EXP_INT` observed; RSSI/PER are
  recorded as observations, not qualification.
- **Evidence:** peer/target logs, captures, attenuator setting.
- **Blocked until:** P5 passes and the expander-path firmware image is
  recorded.

### P7 — Deploy sensing in both passive fixture states

- **Status: BLOCKED** — same prerequisite gap as P5: the release
  ICDs/schematics and expander-path firmware image are absent; deploy polarity
  is also unconfirmed.
- **Prerequisite:** P6 pass; ELE-approved passive fixture; released December
  OBC + Y− schematic with expander bit map/A0–A2; released COMMS
  schematic/ICD with J3 pin map and ELE polarity reference; logic analyzer on
  the J3 pin fixed by the released ICD (April J3.4 is fused) and the expander
  input; firmware implementing `DEPLOY_CONFIRM` through the expander
  (commit/image recorded).
- **Action:** sample `DEPLOY_CONFIRM` in both physical states; record the raw
  levels and the expander reads; do not actuate the thermal knife.
- **Pass:** both states produce the ELE-approved values; no radio reset or
  deployment command is generated.
- **Evidence:** captures, fixture photographs, ELE polarity reference.
- **Blocked if:** polarity has not been confirmed (stowed=LOW/deployed=HIGH
  is an inference from the Norm Open contact and the pull-up note, not a
  fact); P6 is blocked; firmware or released ICD docs are missing.

### P8 — EPS SPI link (only if an EPS board exists)

- **Status: BLOCKED** — there is no EPS ICD, no EPS CS assignment/binding and
  no implemented SPI transaction: `bms_poll()` returns `-1`
  (`App/bms/bms.c:164-191`, function at `:180-191`; `docs/api/bms.md:14,23-27`).
  EPS/Cell Holder hardware and harness are absent, and battery-monitor
  identity is unresolved (`TASKS.md` open decision 6, BQ76905 vs BQ27441).
- **Prerequisite:** P1–P4 pass; EPS board, Cell Holder and harness; EPS ICD;
  EPS CS assignment/binding; firmware with the `bms_poll()` transaction
  implemented (commit/image recorded); ELE confirmation of the battery-monitor
  identity (closes `TASKS.md` open decision 6).
- **Action:** verify the 60 s keep-alive transaction; read battery telemetry
  through the EPS ICD using only the monitor identity confirmed by ELE (do not
  assume BQ76905 or BQ27441; `TASKS.md` open decision 6 is open); confirm the
  OBC does not get reset.
- **Pass:** transaction cadence shorter than 60 s; telemetry frame matches the
  EPS ICD; battery telemetry read through the EPS ICD with ELE-confirmed
  monitor identity; no reset.
- **Evidence:** SPI capture, telemetry log, reset log, ELE confirmation/ICD
  reference.
- **Blocked until:** EPS ICD, EPS CS assignment/binding, implemented
  `bms_poll()`, EPS/Cell Holder hardware and monitor-identity decision exist;
  this step is out of scope for an OBC+TELECOM-only bench.

## 5. What is not claimed and what blocks it

- No bring-up is claimed: no board, harness, instrument or operator session is
  present.
- Hardware blockers: OBC EM/TELECOM delivery, Y−/expander board, harness/mating
  connectors, EPS board/Cell Holder, passive deploy fixture/polarity.
- Document blockers: released December OBC/Y− schematics (expander bit map,
  A0–A2 straps), released COMMS schematic/ICD (April schematic Rev empty, J3.4
  fused `DEPLOY_SENSE`/`LoRa_NRST`, J3.5 unconnected — J3 mapping not confirmed),
  design-freeze ICD, EPS ICD and EPS CS assignment/binding, ELE confirmation of
  the battery-monitor identity (`TASKS.md` open decision 6).
- Software blockers at this head: the flight firmware binds native GPIOs
  PA4/PB1/PB0/PC4 and the PB1 mux (`App/comms/radiolib_driver.cpp:89-101`;
  `App/comms/radiolib_hal.h:44-55`), has no `RESET_RADIO`, `LORA_DIO3`,
  `DEPLOY_CONFIRM` or `OBC_EXP_INT` implementation, and `main.c:224` ignores
  the `lora_init()` return; `bms_poll()` returns `-1` (`App/bms/bms.c:164-191`).
  **P5–P8 are BLOCKED** until the expander-path firmware image and the
  ICDs/schematics exist.
- The April OBC V2.0 + TELECOM combination cannot exercise the December radio
  control path without the Y− expander or a bench harness that ELE has not
  defined. Do not improvise one.
- Software may be prepared and host-tested now; target execution of P0–P4
  starts only after hardware, harness and the missing ELE/SYS documents exist.
  P5–P8 additionally require the released ICDs/schematics and firmware
  implementing the expander/EPS paths. No step is PASS until its prerequisites
  and every criterion/evidence item are present.
