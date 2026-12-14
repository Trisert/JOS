# EM bench bring-up — prerequisites and executable checklist (SFW-01.5)

Status: **preparation only; no bring-up executed.** No OBC EM, TELECOM or Y−
board is present in this session; no bring-up step has been executed and no
PASS, measurement or board revision is claimed. Preparation and host tests can
start now, but target execution cannot start on board/harness arrival alone:
the April OBC V2.0 J6 does **not** expose `OBC_EXP_SCL`/`OBC_EXP_SDA`/
`OBC_EXP_INT` and has **no expander**, so the April OBC V2.0 + April TELECOM
combination cannot exercise **P3–P7** through the December expander/flight
path: P3 (expander discovery) and P4 (first expander configuration) require
the December `OBC_EXP_SCL`/`OBC_EXP_SDA` bus and expander, and P5–P7 require
December OBC/Y− hardware and the expander path. P3–P7 all require December
OBC/Y− hardware and released December OBC/Y− schematics (expander bit map,
A0–A2 straps) — or a separate ELE-approved bench harness/procedure explicitly
defined by ELE — and P5–P7 additionally require a firmware image implementing
the expander path. The P5–P7 probe points are on the Bridge− pogo connector J6
(`BRIDGEMINUS-REQ-016`, repeated in `YMINUS-REQ-056`): `RESET_RADIO` on J6.18,
`LORA_DIO1` on J6.12, `DEPLOY_CONFIRM` on J6.9 and/or the
`BRIDGEMINUS-REQ-033` probe pad; `OBC_EXP_INT` is at OBC J6.13
(`OBC-REQ-022`). P8 requires the EPS ICD, EPS CS assignment/binding and an
implemented `bms_poll()` transaction. **P3–P8 are BLOCKED** until those
prerequisites exist; if only April boards exist, P3–P7 are BLOCKED on this
incompatibility.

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
| OBC EM (V2.0) | Board under test (April V2.0 artwork; incompatible with the December expander path — see compatibility row) | **AWAITING DELIVERY** (03/12 status) | No power-on, no MCU boot, no software step |
| TELECOM board | COMMS/radio side | Delivery not confirmed; QM "ON HOLD" | No radio init/TX/RX |
| Y− / GPIO expander board | Drives CS/reset and reads BUSY/DIO1/DIO3/DEPLOY_CONFIRM in the December design | **Absent** | Radio control and deploy sensing cannot be exercised through the flight path |
| December OBC/Y− hardware compatibility (`OBC-REQ-022`, `BRIDGEMINUS-REQ-016` / `YMINUS-REQ-056`) | April OBC V2.0 J6 does **not** expose `OBC_EXP_SCL`/`OBC_EXP_SDA`/`OBC_EXP_INT` and has **no expander**. December OBC J6 pinout is `OBC-REQ-022` (854-22-020): `OBC_EXP_SCL`/`SDA`/`INT` on 11–13, `SPI_BUS_MOSI`/`MISO`/`SCK` on 14–16, no chip select on the SPI master, deviation 17/19/20. Bridge− pogo connector J6 pinout is `BRIDGEMINUS-REQ-016` (repeated in `YMINUS-REQ-056`): `SPI_BUS_*`, `CS_BUS_LORA`, `RESET_RADIO`, `LORA_BUSY`, `LORA_DIO1`, `LORA_DIO3`, `EN_LORA`, `POK_LORA`, `EN_BURN`, `DEPLOY_CONFIRM`, etc. — incompatible with the April OBC V2.0 J6 / April TELECOM J3 fused pinout | Only April OBC V2.0 and April TELECOM documents are present; December OBC/Y− hardware and released schematics/ICD **Absent** | The April OBC V2.0 + April TELECOM combination **cannot exercise P3–P7** through the December expander/flight path: P3/P4 require the December OBC/Y− `OBC_EXP_*` bus and expander, and P5–P7 require December OBC/Y− hardware and the expander path. P3–P7 require December OBC/Y− hardware and released schematics/ICD, or a separate ELE-approved bench harness/procedure explicitly defined by ELE (not improvised, not assumed). If only April boards exist, record P3–P7 **BLOCKED** on this incompatibility |
| Harness drawing + mating connectors | OBC J6 ↔ TELECOM J3 ↔ Y−; the April V2.0 J6 does not expose `OBC_EXP_*` or the radio/deploy nets | **Absent** | A safe pin-to-pin harness cannot be built from the available documents |
| December OBC and Y− schematics | Expander bit map, A0–A2 straps, `OBC_EXP_INT` pull-up | **Absent from SharePoint** | Expander address and pin map cannot be confirmed; fail-closed driver stays unconfigured |
| Released COMMS schematic/ICD (radio module and J3 confirmation) | Confirms the TELECOM radio module identity and the April TELECOM J3 map; **not** a probe-point authority — `RESET_RADIO`, `LORA_DIO1` and `DEPLOY_CONFIRM` are probed at Bridge− J6 per `BRIDGEMINUS-REQ-016`/`YMINUS-REQ-056` and the `BRIDGEMINUS-REQ-033` probe pad | **Absent** — April schematic has Rev empty and J3.4 fused, J3.5 unconnected | TELECOM radio module identity and TELECOM harness wiring unconfirmed; does not change the Bridge− J6 probe points |
| ICD (J6/J11, harness, COMMS J3) | Design-freeze deliverable, 28–29/12 | **Absent** | No released interface authority for the bench |
| Firmware implementing the expander path | Drives `RESET_RADIO`/CS and reads `LORA_BUSY`/`DIO1`/`DIO3`/`DEPLOY_CONFIRM`/`OBC_EXP_INT` through the OBC expander | **Absent at this head** — flight firmware binds native GPIOs PA4/PB1/PB0/PC4 and the PB1 mux (`App/comms/radiolib_driver.cpp:89-101`; `App/comms/radiolib_hal.h:44-55`), and `main.c:224` ignores the `lora_init()` return | P5–P7 cannot execute through the flight path even with hardware |
| EPS ICD, EPS CS assignment/binding and `bms_poll()` transaction | Battery telemetry and 60 s keep-alive | **Absent** — `bms_poll()` returns `-1` (`App/bms/bms.c:164-191`; `docs/api/bms.md:14,23-27`) | P8 BLOCKED |
| EPS board + Cell Holder + harness | EPS link and cell monitor under test | Not confirmed | P8 BLOCKED |
| Bench PSU with current limit | First power-on, protection | Not confirmed | Do not power an unverified assembly without it |
| DMM | Rail/continuity checks | Not confirmed | Basic incoming inspection blocked |
| Oscilloscope | Clock, reset, watchdog, rail ripple | Not confirmed | No waveform evidence |
| Logic analyzer (≥8 channels) | `OBC_EXP_SCL`/`OBC_EXP_SDA` (OBC J6.11/12), `OBC_EXP_INT` (OBC J6.13), `SPI_BUS_*`, the six CS lines, `LORA_BUSY`/`LORA_DIO1`/`LORA_DIO3` (Bridge− J6.11–13), `RESET_RADIO` (Bridge− J6.18), `DEPLOY_CONFIRM` (Bridge− J6.9/probe pad) | Not confirmed | No digital evidence for the radio path |
| SWD probe + SWO | Flash/debug and timing observation | Not confirmed | Cannot flash or inspect the target |
| RF attenuator / shielded enclosure + known-good peer | Radio TX/RX without radiating | Not confirmed | Do not transmit unattenuated on the bench |
| Passive deploy fixture approved by ELE | Both deploy states without actuating the knife | **Absent** | Deploy sampling cannot be executed safely |
| ESD protection | Board handling | Not confirmed | Hardware risk |

**Do not substitute the April V2.0 J6 pinout for the December J6/J3 harness.**
The April OBC V2.0 J6 carries INT1/INT2, SPI1/SPI2 bus, I2C2_CAM, I2C4_EXT,
USART, NRST, POK_OBC, TEMP_GPIO_IN, +VBAT and GND. It does **not** expose
`OBC_EXP_SCL`, `OBC_EXP_SDA` or `OBC_EXP_INT` and the April BOM has **no
MCP23017 / no expander**. It carries no `CS_TTC`, `LoRa_BUSY`,
`GPIO_INT`/`DIO1`, `LoRa_NRST` or `DEPLOY_SENSE`.

The December OBC J6 pinout is `OBC-REQ-022` (854-22-020): `OBC_EXP_SCL` on
pin 11, `OBC_EXP_SDA` on 12, `OBC_EXP_INT` on 13; `SPI_BUS_MOSI`/`MISO`/`SCK`
on 14–16; **no chip select on the SPI master**; OBC deviation on 17/19/20
(17 `TEMP_GPIO_IN`, 19 `I2C_CAM_SCL`, 20 `I2C_CAM_SDA`). The Bridge− pogo
connector J6 pinout is defined by `BRIDGEMINUS-REQ-016` and repeated in
`YMINUS-REQ-056`: 1 GND, 2–3 +VBAT, 4 GND, 5 `EN_LORA`, 6 `POK_LORA`,
7 `EN_LED2`, 8 `EN_BURN`, 9 `DEPLOY_CONFIRM`, 10 `PH_Z−`, 11 `LORA_BUSY`,
12 `LORA_DIO1`, 13 `LORA_DIO3`, 14–16 `SPI_BUS_MOSI`/`MISO`/`SCK`,
17 `CS_BUS_LORA`, 18 `RESET_RADIO`, 19 `TEMP_GPIO_IN`, 20 `TEMP_GPIO_OUT`.
That pinout is incompatible with the April OBC V2.0 J6 and the April TELECOM
J3 fused pinout (`DEPLOY_SENSE`/`LoRa_NRST` on J3.4, J3.5 unconnected).
Therefore the **April OBC V2.0 + April TELECOM combination cannot exercise
P3–P7** through the December expander/flight path: P3 and P4 require the
December OBC/Y− `OBC_EXP_SCL`/`OBC_EXP_SDA` bus and expander, and P5–P7 require
December OBC/Y− hardware and the expander path. P3–P7 require December OBC/Y−
hardware and released schematics/ICD, or a separate ELE-approved bench
harness/procedure explicitly defined by ELE (not improvised, not assumed). If
only April boards exist, record P3–P7 **BLOCKED** on this incompatibility. The
harness is therefore an ELE/ICD deliverable.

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
requirement `BRIDGEMINUS-REQ-006` (`Schede.xlsx`, row 139) requires the LoRa
module NRESET to be driven only by `RESET_RADIO`, on a net connected to no
other signal — but no released COMMS schematic or ICD exists showing the
resulting J3 pin assignment. Until that released document, the J3 mapping is
**not confirmed**; in particular **J3 pin 5 is not a valid `LoRa_NRST` probe**.

The module in this April schematic is a LoRa126XF30/SX1268: NRESET ←
`LoRa_NRST`, BUSY → `LoRa_BUSY`, NSS ← `CS_TTC`, DIO1 → `GPIO_INT`, DIO3
unconnected, VCC = 5 V, ANT → J2. The December status update names a
LoRa1262F30-433TCXO QM module; that identity change is a TT&C confirmation
item, not a bench assumption. In the December design the radio-reset probe is
Bridge− J6 pin 18 (`RESET_RADIO`; `BRIDGEMINUS-REQ-016` / `YMINUS-REQ-056`),
not a TELECOM J3 pin; April TELECOM J3.4 is fused (`DEPLOY_SENSE`/
`LoRa_NRST`) and J3.5 unconnected, so J3 is not a valid December probe.

### 3.2 OBC V2.0 J6 (April)

20-pin connector: INT1/INT2, SPI1_*_BUS, SPI2_*_PAY, I2C2_*_CAM, I2C4_*_EXT,
USART, NRST, POK_OBC, TEMP_GPIO_IN, +VBAT, GND. No radio/deploy net and no
on-board expander.

### 3.3 December requirement set (not a released schematic)

- `OBC-REQ-022`: December J6 pinout (854-22-020); pin 11 `OBC_EXP_SCL`,
  12 `OBC_EXP_SDA`, 13 `OBC_EXP_INT`; `SPI_BUS_MOSI`/`MISO`/`SCK` on 14–16;
  no chip select on the SPI master; OBC deviation on 17/19/20; three SPI
  groups (CAM on 3–5, CLOUD on 6–8, BUS on 14–16).
- `OBC-REQ-024`: the OBC commands the OBC expander on Y− over
  `OBC_EXP_SCL`/`OBC_EXP_SDA` (OBC J6 pins 11/12), with its interrupt on
  `OBC_EXP_INT` (OBC J6 pin 13).
- `OBC-REQ-025/026`: the six CS and `RESET_RADIO`, `LORA_BUSY`, `LORA_DIO1`,
  `LORA_DIO3`, `EN_BURN`, `DEPLOY_CONFIRM` are on the OBC expander on Y−.
- `YMINUS-REQ-016`/`YMINUS-REQ-067`: Y− hosts a 16-bit I2C GPIO expander for
  the OBC on `OBC_EXP_SCL`/`OBC_EXP_SDA`, with its interrupt on `OBC_EXP_INT`,
  connected
  between OBC J6 pads 11–13 and the OBC expander. This is **not** the EPS
  expander bus: `EPS_EXP_SCL`/`EPS_EXP_SDA` are on Bridge+ J5 pins 11–12
  (`YMINUS-REQ-055`; EPS expander on `YMINUS-REQ-068/069`).
- `YMINUS-REQ-018/019/020/021/022/023`: expander outputs/inputs, open-drain
  `CS_CLOUD`/`NRST_EPS`/`NRST_AOCS`, all six CS inactive high when
  unconfigured, five CS pulled up to always-on 3.3 V except `CS_CLOUD` to the
  switched CLOUD rail.
- `YMINUS-REQ-024/025/026/027/110`: with the expander unconfigured,
  `RESET_RADIO` (pull-up on Y−), `NRST_AOCS` (10 kΩ pull-up on Y−) and
  `NRST_EPS` (pull-up on EPS) inactive, and `EN_BURN` low. `YMINUS-REQ-026`
  relies on a pull-down on Z− (R20); there is **no pull-down on Y−** —
  `YMINUS-REQ-027` (pull-down on EN_BURN on Y−) was deleted 4 dic 2026. The
  OBC+TELECOM+Y− bench has no Z−, so `EN_BURN` floats in that stack (see P4).
- `OBC-REQ-027/028`: `NRST_EPS` and `NRST_AOCS` are open-drain lines driven by
  the OBC.
- `OBC-REQ-031`: `SPI_BUS_*` clock frequency, mode and frame format are defined
  in the OBC interface document (TBD; requirement status Open/TBD).
- `BRIDGEMINUS-REQ-016` (repeated in `YMINUS-REQ-056`): Bridge− pogo J6 pinout
  — 1 GND, 2–3 +VBAT, 4 GND, 5 `EN_LORA`, 6 `POK_LORA`, 7 `EN_LED2`,
  8 `EN_BURN`, 9 `DEPLOY_CONFIRM`, 10 `PH_Z−`, 11 `LORA_BUSY`,
  12 `LORA_DIO1`, 13 `LORA_DIO3`, 14–16 `SPI_BUS_MOSI`/`MISO`/`SCK`,
  17 `CS_BUS_LORA`, 18 `RESET_RADIO`, 19 `TEMP_GPIO_IN`, 20 `TEMP_GPIO_OUT`.
- `BRIDGEMINUS-REQ-033`: Bridge− has SMD probe-pad test points on `V_LORA`,
  `+VBAT`, `GND`, `POK_LORA`, `EN_BURN` and `DEPLOY_CONFIRM`.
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

- `CELLHOLDER-REQ-004` (`Schede.xlsx`, row 270), `CELLHOLDER-REQ-012`
  (`Schede.xlsx`, row 278) and `EPS-REQ-009` (`Schede.xlsx`, row 318) specify
  a **BQ76905** monitor on the Cell Holder, with its I²C interface on
  `MONITOR_SCL`/`MONITOR_SDA` at J9.13/J9.14 through 1 kΩ series resistors.
  `EPS-REQ-009` measures the pack through that Cell Holder monitor.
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
- **Pass:** identity and revision recorded; BOM differences from
  OBC V2.0/TELECOM recorded; connector keying and any damage recorded (or
  none found); no short between +VBAT and GND; connectors mate without force.
- **Evidence:** photographs (including connector keying and any damage), DMM
  readings, delivery documents, BOM comparison record.

### P1 — First power and MCU boot (current-limited)

- **Prerequisite:** P0 pass; bench PSU; SWD probe; approved harness; documented
  board current limit.
- **Action:** record the numeric current limit and its board-documentation
  source (if no documented limit exists, stop: P1 is BLOCKED); build the clean
  image from the recorded commit and stamp it with `make crc-stamp`
  (`AGENTS.md:64-65`; `docs/dev/building.md:261-268,306-317`) before flashing;
  on the bench host independently recompute the SHA-256 of the exact file
  passed to the programmer (`sha256sum JOS/build/JOS.bin`, the file `make
  flash` passes to `st-flash`) and match it to the build artifact from the
  recorded clean commit, logging the command and the full 64-hex digest — do
  not copy a self-reported digest value; apply +VBAT, measure rails, flash the
  stamped image, attach SWD/SWO, capture boot output and MCU identity.
- **Pass:** clean image built from the recorded commit and stamped with
  `make crc-stamp` before flashing; image commit recorded; SHA-256
  independently recomputed on the bench host from the exact file passed to
  the programmer matches the SHA-256 of the build artifact from the recorded
  clean commit, with the command and full digest logged; recorded numeric
  current limit justified against board documentation; rails within the board
  specification; MCU boots; no unexpected reset.
- **Evidence:** PSU log including current limit, rail measurements, SWD ID,
  boot log, build/stamp log, independent digest log (the `sha256sum` command
  and full SHA-256 for both the build-host artifact and the bench-host file
  passed to the programmer), image commit.
- **Blocked if:** no documented current limit; harness/ICD missing; board
  revision differs from the documented one; image not stamped; digest cannot
  be independently recomputed or does not match the recorded clean-commit
  build artifact.

### P2 — Clock, timebase and watchdog

- **Prerequisite:** P1 pass; oscilloscope on SWO/debug or a test point;
  JP1 positioned on 2-3 to enable the STWD100 in integration (`OBC-REQ-052`);
  ELE-approved safe method to induce a deliberate watchdog reset.
- **Action:** verify the internal-oscillator timebase and the 1 kHz
  HAL/FreeRTOS ticks; confirm JP1 on 2-3 enables the STWD100 in integration
  (`OBC-REQ-052`) and record/photograph the JP1 position; measure the STWD100
  WDI edge interval; induce and observe a deliberate STWD100 watchdog reset
  using the ELE-approved safe method, and **measure the reset delay from loss
  of WDI edges to reset**, recording the numeric delay against the
  `OBC-REQ-052` window (1.12 s min, 1.6 s typ, 2.24 s max). If ELE approval,
  the safe method or the JP1 2-3 position is missing, P2 is BLOCKED.
- **Pass:** tick period measured within the 5 % time-accuracy requirement
  (`OBC-REQ-018`; internal oscillator per `OBC-REQ-017`); JP1 on 2-3 confirmed
  to enable the STWD100 in integration (`OBC-REQ-052`); measured WDI edge
  interval < 1.12 s; deliberate STWD100 watchdog reset observed; measured reset
  delay from loss of WDI edges to reset recorded and within the 1.12–2.24 s
  window (`OBC-REQ-052`: 1.12 s minimum, 1.6 s typical, 2.24 s maximum).
- **Evidence:** scope captures covering the last WDI edge and the reset edge
  with the measured delta (reset delay from loss of WDI edges to reset), tick
  logs, JP1 photograph, reset observation log with the numeric delay.
- **Blocked if:** JP1 is not on 2-3 / STWD100 enable cannot be verified; ELE
  approval or safe method for the deliberate reset is missing; tick period, WDI
  edge interval or reset delay cannot be measured.
- **Note:** the 5 % limit is a requirement threshold; record the measured
  value and compare it with the threshold. Do not claim compliance beyond the
  measurement.

### P3 — I2C expander discovery (read-only)

- **Prerequisite:** P1 and P2 pass; December OBC/Y− hardware with the
  `OBC_EXP_SCL`/`OBC_EXP_SDA` bus (OBC J6 pins 11/12; `OBC-REQ-022`,
  `YMINUS-REQ-016`/`YMINUS-REQ-067`) and its expander; released December
  OBC/Y− schematic with A0–A2 straps and ELE bit map; logic analyzer on
  `OBC_EXP_SCL`/
  `OBC_EXP_SDA` — **not** the EPS expander bus `EPS_EXP_SCL`/`EPS_EXP_SDA`
  (`YMINUS-REQ-055`, Bridge+ J5 pins 11–12).
- **Action:** scan `0x20..0x27` read-only on `OBC_EXP_SCL`/`OBC_EXP_SDA`
  (`OBC-REQ-024`; `YMINUS-REQ-016`/`YMINUS-REQ-067`), record which address
  responds,
  measure the A0–A2 straps, read `IODIR`/`IPOL`/`OLAT` without writing, and
  compare each read with the ELE bit map.
- **Pass:** exactly the documented address responds; A0–A2 strap measurement
  matches the released schematic; read-only `IODIR`/`IPOL`/`OLAT` values match
  the ELE bit map; no bus error.
- **Evidence:** scan log, logic-analyzer capture on `OBC_EXP_SCL`/`OBC_EXP_SDA`
  (not `EPS_EXP_*`), register dump, strap measurement.
- **Blocked if:** documented address, A0–A2 strap or ELE bit map is absent;
  only April OBC V2.0 hardware exists (its J6 does not expose
  `OBC_EXP_SCL`/`OBC_EXP_SDA`/`OBC_EXP_INT` and it has no expander — §2), or
  the December OBC/Y− hardware with the `OBC_EXP` bus and expander is absent
  and no ELE-approved harness/procedure exists. The driver is fail-closed and
  must not be initialised with a guessed address.

### P4 — SPI buses, safe first expander configuration and CS idle states

- **Prerequisite:** P3 pass; December OBC/Y− hardware with the
  `OBC_EXP_SCL`/`OBC_EXP_SDA` bus (OBC J6 pins 11/12; `OBC-REQ-022`,
  `YMINUS-REQ-016`/`YMINUS-REQ-067`) and its expander, or an ELE-approved harness/
  procedure; harness; logic analyzer on `OBC_EXP_SCL`/`OBC_EXP_SDA` (OBC J6
  pins 11/12) — **not** the EPS expander bus `EPS_EXP_SCL`/`EPS_EXP_SDA`
  (`YMINUS-REQ-055`, Bridge+ J5 pins 11–12); DMM; released ICD/ELE bit map
  including which expander pins drive `CS_CLOUD`, `NRST_EPS` and `NRST_AOCS`;
  all expander outputs in their unconfigured state; ELE-approved power-off or
  current-limited pre-check method; documented SPI interface per
  `OBC-REQ-031`; bench includes Z− (R20 pull-down on `EN_BURN`) or an
  ELE-approved external pull-down on `EN_BURN` — without one, `EN_BURN` floats
  on the OBC+TELECOM+Y− stack (there is **no pull-down on Y−**) and P4 is
  BLOCKED.
- **Action — pre-configuration checks (expander unconfigured; power off or
  current-limited as ICD allows):** before any write to the MCP23017, measure
  and record:
  - `EN_BURN` low — `YMINUS-REQ-026` relies on a pull-down on Z− (R20;
    `YMINUS-REQ-027` deleted 4 dic 2026); there is **no pull-down on Y−**.
    The OBC+TELECOM+Y− bench has no Z−, so `EN_BURN` floats in that stack:
    either the bench includes Z− (or an ELE-approved external pull-down) or
    `EN_BURN` low cannot be verified; per the fail-closed PASS rule, without
    that pull-down record P4 **BLOCKED** — a floating-node reading is not a
    pass;
  - `RESET_RADIO` inactive/high — `YMINUS-REQ-024` and pull-up
    `YMINUS-REQ-025`;
  - `NRST_EPS` inactive/high — `YMINUS-REQ-024` (pull-up on EPS); open-drain
    driven by the OBC per `OBC-REQ-027`;
  - `NRST_AOCS` inactive/high — `YMINUS-REQ-024`, 10 kΩ pull-up on Y− per
    `YMINUS-REQ-110`; open-drain driven by the OBC per `OBC-REQ-028`;
  - all six chip selects inactive/high — `YMINUS-REQ-021` (`CS_BUS_EPS`,
    `CS_BUS_AOCS`, `CS_BUS_LORA`, `CS_CAM`, `CS_FLASH_CAM`, `CS_CLOUD`); five
    are pulled to the always-on 3.3 V rail (`YMINUS-REQ-022`), but `CS_CLOUD`
    is pulled to the switched CLOUD 3.3 V rail, not always-on
    (`YMINUS-REQ-023`) — verify its state with the CLOUD rail state recorded
    and do not treat it as an always-on 3.3 V pull-up; with the CLOUD rail off,
    verify absence of a low drive through the rail/switch state;
  - `SPI_BUS_*` clock frequency, mode (CPOL/CPHA) and frame format — verify
    against the OBC interface document/ICD per `OBC-REQ-031` (requirement
    status Open/TBD); if the ICD does not define frequency, mode or frame
    format, record P4 **BLOCKED** on this criterion — do not assume firmware
    defaults.
- **Action — safe first configuration sequence:** with power current-limited
  (or as ICD allows) and the logic analyzer watching all CS lines,
  `RESET_RADIO`, `NRST_EPS`, `NRST_AOCS`, `EN_BURN` and the I2C bus
  `OBC_EXP_SCL`/`OBC_EXP_SDA` (not `EPS_EXP_*`), configure the MCP23017
  through the repo driver (`JOS/docs/api/mcp23017.md`):
  1. `mcp23017_init()` with the address confirmed in P3 (probes `0x05`, reads
     `IODIR`/`IPOL`/`OLAT`; refuses a bank mismatch and non-zero `IPOL`, and
     leaves the driver deconfigured on failure).
  2. Latch before direction: write the full output latch (`OLATA`/`OLATB`,
     `mcp23017_write_output()` or equivalent) to inactive levels first: push-pull
     chip selects (`CS_BUS_EPS`, `CS_BUS_AOCS`, `CS_BUS_LORA`, `CS_CAM`,
     `CS_FLASH_CAM`) high, `RESET_RADIO` high, `EN_BURN` low; for the
     open-drain-emulated `CS_CLOUD`, `NRST_EPS` and `NRST_AOCS` clear the latch
     bit to 0 while the pin is still an input (released/Hi-Z — the MCP23017
     pin is a push-pull output used to emulate open-drain; high comes only
     from the external pull-up and the driver never drives them high).
     `write_output()` is two I2C
     byte writes, not an atomic 16-pin update (a transient mixed old/new state
     is possible), so watch for any transient low on CS/reset or high on
     `EN_BURN` between the two bytes.
  3. Only with the latch known, set `IODIR` outputs
     (`mcp23017_set_direction()`) for the push-pull lines only; the driver
     refuses a direction write while the latch cache is unknown precisely
     because `IODIR=0` would drive a stale level and could assert an active-low
     CS. `CS_CLOUD`, `NRST_EPS` and `NRST_AOCS` stay released (input, latch 0)
     during this first configuration: never configure them as an output
     holding latch=1. Any assertion or release must go through
     `mcp23017_open_drain_set()` (`JOS/docs/api/mcp23017.md:50,57`;
     `JOS/App/payloads/mcp23017.c:308`), which emulates open-drain with a
     push-pull expander pin: assert by clearing the latch bit then setting
     `IODIR=0` (pin drives low), release by setting `IODIR=1` (input/Hi-Z)
     then clearing the latch.
  4. For `CS_CLOUD`, `NRST_EPS` and `NRST_AOCS` (`YMINUS-REQ-018`/`020`; the
     MCP23017 has no native open-drain output mode), any assertion later uses
     `mcp23017_open_drain_set()`: asserted/low = write the latch bit to 0 while
     the pin is still an input, then change that port's `IODIR` bit to output;
     released/high-Z = return the pin to input first, then clear any stale high
     latch while input, leaving the external pull-up to define high. It
     rewrites exactly one port's `IODIR` byte, preserves the other seven bits,
     and refuses pins 7/15. In this first-configuration pass the three
     open-drain lines stay released (input, latch 0) unless the ICD calls for
     an explicit assertion.
  5. Verify no low glitch/pulse on any CS or reset line and no high pulse on
     `EN_BURN` during the whole configuration window (init, latch write,
     direction write, open-drain changes); then verify SPI clock polarity and
     idle levels for all SPI groups against the released ICD/ELE bit map and
     run a bounded loopback only if the harness provides one.
- **Pass:** all pre-configuration levels measured as listed (`EN_BURN` low
  measured with Z− R20 or an ELE-approved external pull-down — without that
  pull-down P4 is BLOCKED; `RESET_RADIO`, `NRST_EPS`, `NRST_AOCS`
  inactive/high; all six CS
  inactive/high, with `CS_CLOUD` verified against the switched CLOUD rail
  state); `SPI_BUS_*` clock frequency, mode (CPOL/CPHA) and frame format
  verified against the OBC interface document/ICD per `OBC-REQ-031`; expander
  configured latch-before-direction with `OLAT` inactive levels written before
  `IODIR` outputs; `CS_CLOUD`/`NRST_EPS`/`NRST_AOCS` stay released (input,
  latch 0) during first configuration, any assertion/release goes through
  `mcp23017_open_drain_set()`, and they are never configured as an output
  holding latch=1 (`YMINUS-REQ-018`/`020`; `JOS/docs/api/mcp23017.md:50,57`;
  `JOS/App/payloads/mcp23017.c:308`); no low glitch or
  pulse observed on CS/reset lines and no high pulse on `EN_BURN` during
  configuration; all CS lines inactive high before and after configuration per
  `YMINUS-REQ-021/022/023`; SPI clock polarity/idle levels verified for all SPI
  groups; no bus contention; loopback transfers the expected pattern if the
  harness provides a loopback path (otherwise the absence of a harness loopback
  path is recorded explicitly).
- **Evidence:** pre-check measurement log including pull-down identity (Z− R20
  or ELE-approved external pull-down), logic-analyzer/I2C captures covering
  the whole configuration window (CS, `RESET_RADIO`, `NRST_EPS`, `NRST_AOCS`,
  `EN_BURN`, `OBC_EXP_SCL`/`OBC_EXP_SDA`, not `EPS_EXP_*`), expander register
  dump, SPI frequency/mode/frame measurement or ICD citation, loopback log or
  recorded absence of a loopback path.
- **Blocked if:** released ICD/ELE bit map or expander pin map is missing; the
  OBC interface document/ICD does not define `SPI_BUS_*` clock frequency, mode
  or frame format (`OBC-REQ-031` Open/TBD — do not assume firmware defaults);
  the bench has no Z− (R20) or ELE-approved external pull-down on `EN_BURN`, so
  `EN_BURN` low cannot be verified on the Y−-only stack (`EN_BURN` floats — no
  pull-down on Y−); CS/reset/`EN_BURN` default states cannot be verified; any
  pre-configuration check fails (stop, do not configure the expander); only
  April OBC V2.0 hardware exists (its J6 does not expose
  `OBC_EXP_SCL`/`SDA`/`INT` and has no expander — §2), or December OBC/Y−
  hardware with the `OBC_EXP` bus and expander is absent and no ELE-approved
  harness/procedure exists.

### P5 — Radio reset, BUSY and initialization

- **Status: BLOCKED** — at this head the flight firmware binds native GPIOs
  PA4 (`CS_TTC`), PB1 (`LoRa_NRST`/`DEPLOY_SENSE` mux), PB0 (`DIO1`) and PC4
  (`BUSY`) (`App/comms/radiolib_driver.cpp:89-101`;
  `App/comms/radiolib_hal.h:44-55`), implements none of `RESET_RADIO`,
  `LORA_DIO3`, `DEPLOY_CONFIRM`, `OBC_EXP_INT`, and `main.c:224` ignores the
  `lora_init()` return. The released December OBC/Y− schematics, expander bit
  map/A0–A2, and an expander-path firmware image are absent. **If only April
  OBC V2.0 + April TELECOM boards exist, P5 is additionally BLOCKED on hardware
  incompatibility:** the April OBC V2.0 J6 does **not** expose
  `OBC_EXP_SCL`/`OBC_EXP_SDA`/`OBC_EXP_INT` and has **no expander**; the
  December OBC J6 pinout is `OBC-REQ-022` (854-22-020, `OBC_EXP_*` on 11–13,
  `SPI_BUS_*` on 14–16, no chip select on the SPI master, deviation 17/19/20)
  and the Bridge− pogo J6 pinout is `BRIDGEMINUS-REQ-016` (repeated in
  `YMINUS-REQ-056`, carrying `SPI_BUS_*`, `CS_BUS_LORA`, `RESET_RADIO`,
  `LORA_BUSY`, `LORA_DIO1`, `LORA_DIO3`, `EN_LORA`, `POK_LORA`, `EN_BURN`,
  `DEPLOY_CONFIRM`, etc.) — incompatible with the April OBC V2.0 J6 / April
  TELECOM J3 fused pinout. P3–P7 all need December OBC/Y− hardware (P3/P4 need
  the `OBC_EXP_*` bus and expander; P5–P7 need the expander path) — see §2.
- **Prerequisite (all required):** P4 pass; December OBC and Y− hardware
  matching `OBC-REQ-022` (854-22-020; `OBC_EXP_*` on 11–13, `SPI_BUS_*` on
  14–16, no chip select on the SPI master, deviation 17/19/20) and
  `BRIDGEMINUS-REQ-016`/`YMINUS-REQ-056` (Bridge− J6 carrying `SPI_BUS_*`,
  `CS_BUS_LORA`, `RESET_RADIO`, `LORA_BUSY`, `LORA_DIO1`, `LORA_DIO3`,
  `EN_LORA`, `POK_LORA`, `EN_BURN`, `DEPLOY_CONFIRM`, etc.) — the April OBC
  V2.0 J6 does **not** expose `OBC_EXP_SCL`/`OBC_EXP_SDA`/`OBC_EXP_INT`, has
  **no expander**, and its J6 / April TELECOM J3 fused pinout is incompatible
  with those December pinouts — or a separate ELE-approved bench
  harness/procedure explicitly defined by ELE (not improvised, not assumed);
  TELECOM board; RF attenuator/shielded enclosure; released December OBC + Y−
  schematic with expander bit map and A0–A2 straps; logic analyzer on Bridge−
  J6 pin 18 `RESET_RADIO` (`BRIDGEMINUS-REQ-016` / `YMINUS-REQ-056`);
  firmware image implementing the expander path (commit/image recorded).
- **Action:** drive `RESET_RADIO` through the expander, measure the active-low
  pulse at Bridge− J6 pin 18 (`RESET_RADIO`; `BRIDGEMINUS-REQ-016` /
  `YMINUS-REQ-056`), release, run the radio init path, read `LORA_BUSY`
  (Bridge− J6 pin 11) through the expander input. April TELECOM J3 is not a
  valid December probe: J3.4 is fused `DEPLOY_SENSE`/`LoRa_NRST` and J3.5 is
  unconnected.
- **Pass:** pulse meets the released SX1268/driver limit; BUSY is observed and
  read correctly; init return is checked and recorded as success with no
  hidden timeout.
- **Evidence:** capture of the `RESET_RADIO` active-low pulse at Bridge− J6
  pin 18, expander register log, init status.
- **Blocked until:** the prerequisites above exist and their documents and
  firmware commit/image are recorded; the December OBC/Y− hardware and
  released schematics/ICD exist (or ELE explicitly defines a separate approved
  bench harness/procedure). If only April OBC V2.0 + April TELECOM boards
  exist, P3–P7 are **BLOCKED** on the hardware incompatibility: the April OBC
  V2.0 J6 does not expose `OBC_EXP_SCL`/`SDA`/`INT` and has no expander
  (P3/P4 need the `OBC_EXP_*` bus and expander; P5–P7 need the expander
  path), and its pinout / April TELECOM J3 fused net is incompatible with
  `OBC-REQ-022` and `BRIDGEMINUS-REQ-016` / `YMINUS-REQ-056`.

### P6 — TX/RX with an RF peer (attenuated)

- **Status: BLOCKED** — same prerequisite gap as P5: the released December
  OBC/Y− schematics and expander-path firmware image are absent. **If only
  April OBC V2.0 + April TELECOM boards exist, P6 is additionally BLOCKED on
  hardware incompatibility** (April OBC V2.0 J6 has no `OBC_EXP_SCL`/`SDA`/
  `INT` and no expander; `OBC-REQ-022` / `BRIDGEMINUS-REQ-016` /
  `YMINUS-REQ-056` pinouts are incompatible with the April OBC V2.0 J6 /
  April TELECOM J3 fused pinout — see P5 and §2).
- **Prerequisite:** P5 pass; December OBC and Y− hardware matching
  `OBC-REQ-022` (854-22-020; `OBC_EXP_*` on 11–13, `SPI_BUS_*` on 14–16, no
  chip select on the SPI master, deviation 17/19/20) and
  `BRIDGEMINUS-REQ-016`/`YMINUS-REQ-056` (Bridge− J6 carrying `SPI_BUS_*`,
  `CS_BUS_LORA`, `RESET_RADIO`, `LORA_BUSY`, `LORA_DIO1`, `LORA_DIO3`,
  `EN_LORA`, `POK_LORA`, `EN_BURN`, `DEPLOY_CONFIRM`, etc.) — the April OBC
  V2.0 J6 does **not** expose `OBC_EXP_SCL`/`OBC_EXP_SDA`/`OBC_EXP_INT`, has
  **no expander**, and its J6 / April TELECOM J3 fused pinout is incompatible
  with those December pinouts — or a separate ELE-approved bench
  harness/procedure explicitly defined by ELE (not improvised, not assumed);
  known-good peer; attenuator/enclosure; legal frequency authorization for the
  bench; released December OBC + Y− schematic with expander bit map/A0–A2;
  logic analyzer on Bridge− J6 pin 12 `LORA_DIO1` (`BRIDGEMINUS-REQ-016` /
  `YMINUS-REQ-056`) and OBC J6 pin 13 `OBC_EXP_INT` (`OBC-REQ-022` /
  `OBC-REQ-024`); expander-path firmware image (commit/image recorded).
- **Action:** send one bounded known payload, confirm the peer receives it;
  send one peer frame, confirm `LORA_DIO1` at Bridge− J6 pin 12, `OBC_EXP_INT`
  at OBC J6 pin 13 and the target payload.
- **Pass:** payload matches; `LORA_DIO1` at Bridge− J6.12 and `OBC_EXP_INT` at
  OBC J6.13 observed; RSSI/PER are recorded as observations, not qualification.
- **Evidence:** peer/target logs, captures at Bridge− J6 pin 12 (`LORA_DIO1`)
  and OBC J6 pin 13 (`OBC_EXP_INT`), attenuator setting.
- **Blocked until:** P5 passes and the expander-path firmware image is
  recorded; the December OBC/Y− hardware and released schematics/ICD exist (or
  ELE explicitly defines a separate approved bench harness/procedure). If only
  April OBC V2.0 + April TELECOM boards exist, P3–P7 are **BLOCKED** on the
  hardware incompatibility (`OBC-REQ-022` / `BRIDGEMINUS-REQ-016` /
  `YMINUS-REQ-056` vs the April OBC V2.0 J6 / April TELECOM J3 fused pinout;
  no `OBC_EXP_*`, no expander — P3/P4 need the `OBC_EXP_*` bus and expander).

### P7 — Deploy sensing in both passive fixture states

- **Status: BLOCKED** — same prerequisite gap as P5: the released December
  OBC/Y− schematics and expander-path firmware image are absent; deploy
  polarity is also unconfirmed. **If only April OBC V2.0 + April TELECOM
  boards exist, P7 is additionally BLOCKED on hardware incompatibility** (April
  OBC V2.0 J6 has no `OBC_EXP_SCL`/`SDA`/`INT` and no expander;
  `OBC-REQ-022` / `BRIDGEMINUS-REQ-016` / `YMINUS-REQ-056` pinouts are
  incompatible with the April OBC V2.0 J6 / April TELECOM J3 fused pinout —
  see P5 and §2).
- **Prerequisite:** P6 pass; ELE-approved passive fixture; December OBC and Y−
  hardware matching `OBC-REQ-022` (854-22-020; `OBC_EXP_*` on 11–13,
  `SPI_BUS_*` on 14–16, no chip select on the SPI master, deviation 17/19/20)
  and `BRIDGEMINUS-REQ-016`/`YMINUS-REQ-056` (Bridge− J6 carrying
  `SPI_BUS_*`, `CS_BUS_LORA`, `RESET_RADIO`, `LORA_BUSY`, `LORA_DIO1`,
  `LORA_DIO3`, `EN_LORA`, `POK_LORA`, `EN_BURN`, `DEPLOY_CONFIRM`, etc.) —
  the April OBC V2.0 J6 does **not** expose `OBC_EXP_SCL`/`OBC_EXP_SDA`/
  `OBC_EXP_INT`, has **no expander**, and its J6 / April TELECOM J3 fused
  pinout is incompatible with those December pinouts — or a separate
  ELE-approved bench harness/procedure explicitly defined by ELE (not
  improvised, not assumed); released December OBC + Y− schematic with
  expander bit map/A0–A2; ELE polarity reference; logic analyzer on Bridge− J6
  pin 9 `DEPLOY_CONFIRM` (`BRIDGEMINUS-REQ-016` / `YMINUS-REQ-056`) and/or the
  `BRIDGEMINUS-REQ-033` SMD probe pad on `DEPLOY_CONFIRM`, plus the expander
  input (`OBC_EXP_SCL`/`OBC_EXP_SDA` read path); firmware implementing
  `DEPLOY_CONFIRM` through the expander (commit/image recorded).
- **Action:** sample `DEPLOY_CONFIRM` in both physical states at Bridge− J6 pin
  9 and/or the `BRIDGEMINUS-REQ-033` probe pad; record the raw levels and the
  expander reads; do not actuate the thermal knife.
- **Pass:** both states produce the ELE-approved values; the expander read
  matches the Bridge− J6.9/probe-pad level; no radio reset or deployment
  command is generated.
- **Evidence:** captures at Bridge− J6 pin 9 (`DEPLOY_CONFIRM`) and/or the
  `BRIDGEMINUS-REQ-033` probe pad, expander register reads, fixture
  photographs, ELE polarity reference.
- **Blocked if:** polarity has not been confirmed (stowed=LOW/deployed=HIGH
  is an inference from the Norm Open contact and the pull-up note, not a
  fact); P6 is blocked; firmware, released ICD/schematic or the Bridge−
  J6.9/probe-pad access is missing.
- **Blocked until:** the December OBC/Y− hardware and released
  schematics/ICD exist (or ELE explicitly defines a separate approved bench
  harness/procedure), and the prerequisites above are recorded. If only April
  OBC V2.0 + April TELECOM boards exist, P3–P7 are **BLOCKED** on the hardware
  incompatibility (`OBC-REQ-022` / `BRIDGEMINUS-REQ-016` / `YMINUS-REQ-056` vs
  the April OBC V2.0 J6 / April TELECOM J3 fused pinout; no `OBC_EXP_*`, no
  expander — P3/P4 need the `OBC_EXP_*` bus and expander).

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
  fused `DEPLOY_SENSE`/`LoRa_NRST`, J3.5 unconnected — J3 mapping and radio
  module identity not confirmed; J3 is not a December probe, the probe points
  are Bridge− J6.18/J6.12/J6.9 and the `BRIDGEMINUS-REQ-033` probe pad),
  design-freeze ICD (including the `EN_BURN` pull-down decision: Z− R20 or
  ELE-approved external pull-down), EPS ICD and EPS CS assignment/binding, ELE
  confirmation of the battery-monitor identity (`TASKS.md` open decision 6).
- Software blockers at this head: the flight firmware binds native GPIOs
  PA4/PB1/PB0/PC4 and the PB1 mux (`App/comms/radiolib_driver.cpp:89-101`;
  `App/comms/radiolib_hal.h:44-55`), has no `RESET_RADIO`, `LORA_DIO3`,
  `DEPLOY_CONFIRM` or `OBC_EXP_INT` implementation, and `main.c:224` ignores
  the `lora_init()` return; `bms_poll()` returns `-1` (`App/bms/bms.c:164-191`).
  **P5–P8 are BLOCKED** until the expander-path firmware image and the
  ICDs/schematics exist.
- **April vs December hardware incompatibility:** the April OBC V2.0 J6 does
  **not** expose `OBC_EXP_SCL`/`OBC_EXP_SDA`/`OBC_EXP_INT` and has **no
  expander**. The December OBC J6 pinout is `OBC-REQ-022` (854-22-020):
  `OBC_EXP_SCL`/`SDA`/`INT` on 11–13, `SPI_BUS_*` on 14–16, no chip select on
  the SPI master, OBC deviation 17/19/20. The Bridge− pogo connector J6 pinout
  is defined by `BRIDGEMINUS-REQ-016` (repeated in `YMINUS-REQ-056`), carrying
  `SPI_BUS_*`, `CS_BUS_LORA`, `RESET_RADIO`, `LORA_BUSY`, `LORA_DIO1`,
  `LORA_DIO3`, `EN_LORA`, `POK_LORA`, `EN_BURN`, `DEPLOY_CONFIRM`, etc. — this
  is incompatible with the April OBC V2.0 J6 / April TELECOM J3 fused pinout.
  Therefore the **April OBC V2.0 + April TELECOM combination cannot exercise
  P3–P7** through the December expander/flight path: P3/P4 need the December
  `OBC_EXP_SCL`/`OBC_EXP_SDA` bus and expander, and P5–P7 need December
  OBC/Y− hardware and the expander path. P3–P7 require December OBC/Y−
  hardware and released schematics/ICD, or a separate ELE-approved bench
  harness/procedure explicitly defined by ELE (not improvised, not assumed).
  **If only April boards exist, record P3–P7 BLOCKED on this incompatibility.**
- Software may be prepared and host-tested now; target execution of P0–P2
  starts only after hardware, harness and the missing ELE/SYS documents exist;
  P3–P7 require the December OBC/Y− hardware (or an ELE-approved harness/
  procedure), with the `OBC_EXP_SCL`/`OBC_EXP_SDA` bus and expander for P3/P4
  and — for P5–P7 — firmware implementing the expander path; released
  ICDs/schematics are required throughout; P8 additionally requires the EPS
  path. P4 is also BLOCKED until the bench includes the `EN_BURN` pull-down
  (Z− R20 or ELE-approved external pull-down — none exists on Y−, so it floats
  on OBC+TELECOM+Y−) and until the OBC interface document/ICD defines
  `SPI_BUS_*` clock frequency, mode and frame format (`OBC-REQ-031` is
  Open/TBD). No step is PASS until its prerequisites and every
  criterion/evidence item are present.
