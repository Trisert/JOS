# EM bench bring-up — prerequisites and executable checklist (SFW-01.5)

Status: **preparation only.** No OBC EM, TELECOM or Y− board is present in
this session; no bring-up step has been executed and no PASS, measurement or
board revision is claimed. This checklist is written so that the software
steps can start as soon as the boards and harness arrive.

## 1. Scope and authority

The EM bench is the first powered OBC + TELECOM + Y−/expander assembly used to
validate the flight software. It is not a qualification campaign. The
authoritative inputs available today are:

| Input | Date / identity | What it fixes |
|---|---|---|
| OBC V2.0 gerber + BOM | 2026-04-08, Nicola Gaiani, `ELE_april2026_orders` | April OBC fabrication artwork and BOM |
| TELECOM schematic | 2026-04-18, `TTC_SCH_BoardAntenna.pdf`, KiCad 9.0.5 | COMMS J3 pinout; **Rev field empty** |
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
| ICD (J6/J11, harness) | Design-freeze deliverable, 28–29/12 | **Absent** | No released interface authority for the bench |
| Bench PSU with current limit | First power-on, protection | Not confirmed | Do not power an unverified assembly without it |
| DMM | Rail/continuity checks | Not confirmed | Basic incoming inspection blocked |
| Oscilloscope | Clock, reset, watchdog, rail ripple | Not confirmed | No waveform evidence |
| Logic analyzer (≥8 channels) | SPI, CS, BUSY, DIO1, NRST, DEPLOY_SENSE, `OBC_EXP_INT`, I2C | Not confirmed | No digital evidence for the radio path |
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
| 4 | DEPLOY_SENSE | 16 | NC |
| 5 | LoRa_NRST | 17 | NC |
| 6 | NC | 18 | TEMP_OUT |
| 7 | SPI_CLK | 19 | TEMP_IN |
| 8 | SPI_MISO | 20 | GND |
| 9 | SPI_MOSI | | |
| 10–12 | NC | | |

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
  pulled up to always-on 3.3 V.
- `BRIDGEMINUS-REQ-006`: LoRa NRESET driven only by `RESET_RADIO`, no other
  signal on that net.
- `OBC-REQ-017/018/019`: internal oscillator, no external crystal, 5 % time
  accuracy, ground sync.
- `OBC-REQ-052`: STWD100 reset within 2.24 s worst case (1.6 s typ, 1.12 s
  min); JP1 2-3 enables the watchdog in integration.
- `EPS-REQ-069/070`: EPS resets the OBC after 60 s without SPI, repeating
  every 60 s.
- `CELLHOLDER-REQ-004/012`, `EPS-REQ-009`: BQ76905 on the Cell Holder, I2C
  `MONITOR_SCL/SDA` to the EPS on J9.13/14 via 1 kΩ.

The design is recorded as "Implemented (schematic), PCB 0"; the OBC/Y−
schematics and the ICD are not in the corpus. The bench checklist below stops
at the boundary of what those documents define.

## 4. Executable checklist (start when hardware arrives)

Each step lists its prerequisite, action, pass criterion and evidence. A step
whose prerequisite is missing is recorded as `BLOCKED`, never as `PASS`.

### P0 — Incoming inspection and identity (no power)

- **Prerequisite:** boards delivered, ESD protection, DMM.
- **Action:** record board silkscreen revision, serial numbers, BOM
  differences from OBC V2.0/TELECOM, connector keying and damage; verify no
  short between +VBAT and GND; photograph the assembly.
- **Pass:** identity and revision recorded; no short; connectors mate without
  force.
- **Evidence:** photographs, DMM readings, delivery documents.

### P1 — First power and MCU boot (current-limited)

- **Prerequisite:** P0 pass; bench PSU; SWD probe; approved harness.
- **Action:** set a low current limit, apply +VBAT, measure rails, flash the
  recorded clean image, attach SWD/SWO, capture boot output and MCU identity.
- **Pass:** rails within the board specification; MCU boots; the flashed
  image's commit and SHA-256 match the record; no unexpected reset.
- **Evidence:** PSU log, rail measurements, SWD ID, boot log, image digest.
- **Blocked if:** harness/ICD missing or the board revision differs from the
  documented one.

### P2 — Clock, timebase and watchdog

- **Prerequisite:** P1 pass; oscilloscope on SWO/debug or a test point.
- **Action:** verify the internal-oscillator timebase and the 1 kHz
  HAL/FreeRTOS ticks; measure the STWD100 WDI edge interval; confirm JP1
  position; observe a deliberate watchdog reset only if ELE approves.
- **Pass:** tick period within the documented tolerance; WDI edge shorter
  than 1.12 s; reset behavior matches `OBC-REQ-052`.
- **Evidence:** scope captures, tick logs, JP1 photograph.
- **Note:** the 5 % accuracy is a requirement, not a measured result; record
  the measured value without claiming compliance unless the procedure says so.

### P3 — I2C expander discovery (read-only)

- **Prerequisite:** P1 pass; Y−/expander board and its schematic; logic
  analyzer on SCL/SDA.
- **Action:** scan `0x20..0x27` read-only, record which address responds, read
  `IODIR`/`IPOL`/`OLAT` without writing, and compare with the ELE bit map.
- **Pass:** exactly the documented address responds; the strap A0–A2 value
  matches the schematic; no bus error.
- **Evidence:** scan log, I2C capture, strap measurement.
- **Blocked if:** A0–A2 strap or bit map is absent. The driver is fail-closed
  and must not be initialised with a guessed address.

### P4 — SPI buses and CS idle states

- **Prerequisite:** P3 pass; harness; logic analyzer; expander configured per
  the ELE bit map.
- **Action:** verify SPI1/SPI2/CAM/CLOUD clock polarity and idle levels; check
  every CS is inactive high before and after expander configuration; run a
  bounded loopback only if the harness provides one.
- **Pass:** CS default states match `YMINUS-REQ-021/022`; no bus contention;
  loopback (if present) transfers the expected pattern.
- **Evidence:** captures, register dump, loopback log.

### P5 — Radio reset, BUSY and initialization

- **Prerequisite:** P4 pass; TELECOM board; RF attenuator/shielded enclosure;
  logic analyzer on J3 pin 5, 13, 14, 15.
- **Action:** drive `RESET_RADIO` through the expander, measure the active-low
  pulse at J3.5, release, run the radio init path, read BUSY through the
  expander input.
- **Pass:** pulse meets the released SX1268/driver limit; BUSY is observed and
  read correctly; init returns success with no hidden timeout.
- **Evidence:** J3 captures, expander register log, init status.

### P6 — TX/RX with an RF peer (attenuated)

- **Prerequisite:** P5 pass; known-good peer; attenuator/enclosure; legal
  frequency authorization for the bench.
- **Action:** send one bounded known payload, confirm the peer receives it;
  send one peer frame, confirm DIO1 at J3, `OBC_EXP_INT` at J6.13 and the
  target payload.
- **Pass:** payload matches; DIO1 and `OBC_EXP_INT` observed; RSSI/PER are
  recorded as observations, not qualification.
- **Evidence:** peer/target logs, captures, attenuator setting.

### P7 — Deploy sensing in both passive fixture states

- **Prerequisite:** P6 pass; ELE-approved passive fixture; logic analyzer on
  J3.4 and the expander input.
- **Action:** sample `DEPLOY_CONFIRM` in both physical states; record the raw
  levels and the expander reads; do not actuate the thermal knife.
- **Pass:** both states produce the ELE-approved values; no radio reset or
  deployment command is generated.
- **Evidence:** captures, fixture photographs, ELE polarity reference.
- **Blocked if:** polarity has not been confirmed. Stowed=LOW/deployed=HIGH
  is an inference from the Norm Open contact and the pull-up note, not a fact.

### P8 — EPS SPI link (only if an EPS board exists)

- **Prerequisite:** P1–P4 pass; EPS board, Cell Holder and harness; EPS
  schematic/ICD.
- **Action:** verify the 60 s keep-alive transaction, read BQ76905 telemetry
  through the EPS, and confirm the OBC does not get reset.
- **Pass:** transaction cadence shorter than 60 s; telemetry frame matches the
  EPS ICD; no reset.
- **Evidence:** SPI capture, telemetry log, reset log.
- **Blocked if:** no EPS board/schematic; this step is out of scope for an
  OBC+TELECOM-only bench.

## 5. What is not claimed and what blocks it

- No bring-up is claimed: no board, harness, instrument or operator session is
  present.
- Blockers: OBC EM/TELECOM delivery, Y−/expander board, harness/ICD, released
  December OBC/Y− schematics, expander A0–A2/bit map, released COMMS
  schematic (Rev blank) and mating connector, EPS board, passive deploy
  fixture/polarity.
- The April OBC V2.0 + TELECOM combination cannot exercise the December radio
  control path without the Y− expander or a bench harness that ELE has not
  defined. Do not improvise one.
- Software may be prepared and host-tested now; target execution starts only
  after P0 and the missing ELE/SYS items are resolved.
