# Issue #94 update — draft, NOT POSTED

Status: **draft only — NOT POSTED.** This text was prepared from the 2026-12-14
read-only SharePoint review. It has **not** been posted to GitHub and issue #94
has not been modified or closed. It is stored in the repo so the update can be
reviewed and published by a human.

## Proposed issue comment

> **Update from the 2026-12-14 document review — questions 1, 2 and 3 remain OPEN.**
>
> **1. EPS MCU — OPEN. The corpus contradicts itself, including inside SPF V3.**
>
> Reading A — STM32L496VGT3 / STM32L4:
> - `SPF V3`, Table 3.9 – EPS Overview, extract line 1848:
>   `EPS / PDU | STM32L496VGT3, MP2650 charger, BQ76905 monitor, LTC4368 protections`.
> - `SPF V3`, Table 3.13 – Batteries characteristics, paragraph following the
>   table, extract line 2014: "The control and monitoring functions are performed
>   by the STM32L4 microcontroller mounted on the EPS board." (Also extract
>   line 1513 and extract line 2209: the three primary subsystem boards (OBC,
>   AOCS, EPS) are "all built around the same STM32L4 microcontroller family".)
> - `ELE_DREP_Architecture_V01`, "EPS board specifications", extract line 180:
>   "The EPS/PDU board embeds the STM32L496VGT3 microcontroller, the MP2650
>   battery charger, and the BQ76905 battery monitor."
> - `ELE_DREP_Architecture_V01`, "I2C for on-board peripherals", extract
>   line 232: "On the EPS board, I2C connects the STM32L496 to the BQ76905
>   battery monitor."
> - `ELE_DREP_Architecture_V01`, "Microcontroller architecture", extract
>   line 268: "All three primary subsystem boards (OBC, AOCS, EPS) are built
>   around the same STM32L496VGT3 microcontroller from STMicroelectronics."
> - `ELE_DREP_Architecture_V01`, "System summary" table, extract line 310:
>   `EPS / PDU | STM32L496VGT3, MP2650 charger, BQ76905 monitor, LTC4368 protections`.
>
> Reading B — STM32L1:
> - `SPF V3` contradicts itself: Table 1.10 – Subsystems State Table, extract
>   line 745: `EPS MCU (STM32L1 BMS)`.
> - `SPF V3`, Table 2.2 – Operability Table (ST[12] On-Board Monitoring),
>   extract line 1061: "Battery SoC thresholds (B_OPOK, B_COMMOK, B_CRIT,
>   B_SCRIT) are continuously monitored by the EPS STM32L1 and communicated to
>   the OBC via SPI."
> - `SPF V3`, §3.6.4 OBSW Design Description, "Interrupt-driven communication",
>   extract line 2295: `OBC ↔ EPS / BMS STM32L1 (SPI subsystem bus via Y− backbone)`.
> - `SPF V00` (`SYS_SPF_SatelliteProjectFile_V00`), Table 2.8 – Subsystem states
>   per operational mode, extract line 536: `EPS MCU (STM32L1 BMS)`.
> - `SPF V00`, Table 3.2 – Operability of the service types, extract line 836:
>   "Battery SoC thresholds (B_OPOK, B_COMMOK, B_CRIT, B_SCRIT) are continuously
>   monitored by the EPS STM32L1 and communicated to the OBC via SPI."
> - `SW_DREP_Architecture_V01`, §2.1 Multi-processor architecture, extract
>   line 106: `STM32L1 | EPS board`.
> - `SW_DREP_Architecture_V01`, §3.2 Interrupt-driven communication, extract
>   line 168: `OBC ↔ EPS / BMS STM32L1 (SPI subsystem bus via Y− backbone)`.
> - `SW_DREP_Architecture_V01`, §3.6 Battery management integration, extract
>   line 233: "...provided by the BQ27441 Gas Gauge via the EPS STM32L1 over the
>   subsystem SPI bus..."
> - `SW_DREP_Architecture_V01`, §11.5 bms.h — battery management interface,
>   extract line 1062: "...query the BQ27441 Gas Gauge on the EPS STM32L1."
>
> `Schede.xlsx` does not name an EPS MCU. No EPS BOM, gerber or schematic is
> present in the recovered SharePoint corpus; the recovered
> `ELE_april2026_orders` SharePoint folder contains BOM and/or PCB/gerber files
> for AOCS_V2, GPIO_expander, OBC_V2.0, PH_V2.1, TELECOM, antenna_pcb,
> antenna_daughter (PCB/gerber only), batterytest3, pitch_adapter and
> spv1040completo, and no EPS set (recovered
> SharePoint inventory, folder `/sites/J2050space/Shared Documents/SUBTEAMS/ELE/ELE_april2026_orders`).
> However, the 2026-12-03 status update reports EPS (two boards, EM)
> "AWAITING DELIVERY" with "Prototype boards ordered from JLCPCB"
> (`StatusUpdate.txt` extract lines 238–243) and also lists EPS, OBC, TELECOM,
> CLEAR and CLOUD prototypes ordered from JLCPCB (extract line 542; slide dated
> 03.12.2026, extract line 535). A December EPS design/procurement thus exists
> outside the recovered corpus, but its schematic/BOM is not available here and
> does not resolve the MCU/gas-gauge identity. This is both an internal
> contradiction in SPF V3 and a cross-document contradiction
> (`SPF V3` / `ELE_DREP_Architecture_V01` vs `SPF V3` / `SPF V00` /
> `SW_DREP_Architecture_V01`). The documents lack release status, so neither
> reading can be selected from the corpus; **SYS/ELE confirmation of the EPS MCU
> part number is required from a released EPS schematic or BOM.** Until then
> question 1 stays OPEN and the EPS↔OBC frame stays blocked.
>
> **2. Gas gauge — OPEN. The corpus records two different ICs, and SPF V3
> contradicts itself.**
>
> Reading A — BQ76905:
> - `Schede.xlsx` (2026-12-12), `CELLHOLDER-REQ-004` (spreadsheet row 270,
>   extract line 290): "The Cell Holder shall measure both series-group voltages
>   and pack current, support cell balancing and connect its BQ76905 monitor to
>   the EPS over I²C."
> - `Schede.xlsx`, `CELLHOLDER-REQ-012` (spreadsheet row 278, extract line 298):
>   "The board shall connect the BQ76905 I²C interface to MONITOR_SCL /
>   MONITOR_SDA on J9.13 / J9.14 through 1 kΩ series resistors."
> - `Schede.xlsx`, `EPS-REQ-009` (spreadsheet row 318, extract line 338): "The
>   board shall measure each series-group voltage and the pack current and
>   balance the 2S pack through the Cell Holder monitor on MONITOR_SCL /
>   MONITOR_SDA."
> - `SPF V3`, Table 3.9 – EPS Overview, extract line 1848: `BQ76905 monitor`.
> - `SPF V3`, Table 3.13 – Batteries characteristics, extract line 2010:
>   `BQ76905: cell voltage, pack current, temperature, SoC, SoH`; paragraph
>   following the table, extract line 2014: "...collected by the BQ76905 battery
>   monitor."
> - **Secondary contradiction — placement:** `SPF V3` Table 3.9 – EPS Overview
>   (extract line 1848) and Table 3.13 – Batteries characteristics (extract
>   lines 2010, 2014) and `ELE_DREP_Architecture_V01`, "EPS board
>   specifications" (extract line 180) and "I2C for on-board peripherals"
>   (extract line 232) place the BQ76905 on the EPS/PDU board (I2C connects the
>   STM32L496 to the BQ76905 on the EPS board). By contrast, `Schede.xlsx`
>   `CELLHOLDER-REQ-004` (spreadsheet row 270, extract line 290) and
>   `CELLHOLDER-REQ-012` (spreadsheet row 278, extract line 298) place the
>   BQ76905 monitor on the Cell Holder with its I²C on `MONITOR_SCL` /
>   `MONITOR_SDA` at J9.13 / J9.14 toward the EPS, and `EPS-REQ-009`
>   (spreadsheet row 318, extract line 338) measures through the Cell Holder
>   monitor. **Neither the IC nor its placement is resolved.**
>
> Reading B — BQ27441:
> - `SPF V3`, Table 2.3 – Operational Database (TELEMETRY PARAMETERS,
>   `T_BATTERY_SOC`), extract line 1225: "Battery State of Charge (BQ27441 Gas
>   Gauge via EPS)". **This is the same SPF V3 document that lists BQ76905 in
>   Table 3.9 and Table 3.13.**
> - `SPF V00`, Table 3.3 – Operational Database (`T_BATTERY_SOC`), extract
>   line 1016: "Battery State of Charge (BQ27441 Gas Gauge via EPS)".
> - `SW_DREP_Architecture_V01`, §3.6 Battery management integration, extract
>   line 233: "Four SoC thresholds, provided by the BQ27441 Gas Gauge via the EPS
>   STM32L1 over the subsystem SPI bus, govern operational restrictions."
> - `SW_DREP_Architecture_V01`, §11.5 bms.h — battery management interface,
>   extract line 1062: "...the real driver will use hspi1 (or a dedicated EPS SPI
>   bus) to query the BQ27441 Gas Gauge on the EPS STM32L1."
>
> Two different ICs (BQ76905 vs BQ27441), two different drivers, the same battery
> telemetry. Neither reading can be selected from the corpus; **ELE confirmation
> is required**, and the documents lack release status. Question 2 stays OPEN and
> no driver or telemetry direction is decided in JOS.
>
> **3. Document baseline — OPEN.** `SPF V3`, `SPF V00` and the DREPs are subteam
> versions without release status or an approved baseline. `SPF V00` is a V00
> subteam document with unfilled template metadata (date, authors/approvers and
> change-record placeholders, extract lines 15, 31–41, 49–51), no release
> status, and its relationship to `Schede.xlsx` is not documented; it differs in
> content (STM32L1/BQ27441 vs Schede BQ76905) and is evidence with
> contradictions, not an approved baseline. Treat all of them as evidence with
> contradictions (decisions 1, 5 and 6 in `TASKS.md`) and confirm with SYS/ELE
> before treating them as a contract.
>
> **What this does to #94:** question 1 (EPS MCU) remains OPEN; question 2 (gas
> gauge) remains OPEN; question 3 (document baseline) remains OPEN. No firmware
> change is made; `bms_poll()` stays a seam.

## What changed / what still blocks

| Item | Before | After 2026-12-14 review | Status |
|---|---|---|---|
| Gas gauge | BQ76905 vs BQ27441 | SPF V3 still contradicts itself: BQ76905 in Table 3.9 (extract line 1848) and Table 3.13 (extract lines 2010, 2014) vs BQ27441 in Table 2.3 (`T_BATTERY_SOC`, extract line 1225). `Schede.xlsx` adds BQ76905 evidence (`CELLHOLDER-REQ-004/012`, extract lines 290, 298; `EPS-REQ-009`, extract line 338); `SPF V00` (Table 3.3, extract line 1016) and `SW_DREP_Architecture_V01` (§3.6 line 233, §11.5 line 1062) still say BQ27441. **Secondary contradiction — placement:** SPF V3 Table 3.9 (extract line 1848), Table 3.13 (extract lines 2010, 2014) and `ELE_DREP_Architecture_V01` ("EPS board specifications" line 180, "I2C for on-board peripherals" line 232) place the BQ76905 on the EPS/PDU board (I2C connects STM32L496 to BQ76905 on EPS), whereas `Schede.xlsx` `CELLHOLDER-REQ-004/012` (extract lines 290, 298) place the BQ76905 monitor on the Cell Holder with its I²C on `MONITOR_SCL`/`MONITOR_SDA` at J9.13/J9.14 toward the EPS, and `EPS-REQ-009` (extract line 338) measures through the Cell Holder monitor; neither IC nor placement is resolved | **OPEN — both readings and both placements recorded; ELE confirmation required** |
| EPS MCU | L496 (SPF V3 Table 3.9/ELE DREP) vs L1 (SPF V3 Table 1.10/Table 2.2/§3.6.4, SPF V00, SW DREP) | SPF V3 contradicts itself: Table 3.9 (extract line 1848), paragraph after Table 3.13 (extract line 2014) and ELE DREP (`ELE_DREP_Architecture_V01`, extract lines 180, 232, 268, 310) say STM32L496VGT3/STM32L4 vs Table 1.10 (extract line 745), Table 2.2 (extract line 1061) and §3.6.4 (extract line 2295) saying STM32L1. `SPF V00` (Table 2.8 line 536, Table 3.2 line 836) and `SW_DREP_Architecture_V01` (lines 106, 168, 233, 1062) say STM32L1; `Schede.xlsx` silent; no EPS schematic/BOM found in the recovered corpus, but the 2026-12-03 status update reports EPS (two boards, EM) "AWAITING DELIVERY" / "Prototype boards ordered from JLCPCB" (`StatusUpdate.txt` lines 238–243, 542; slide date line 535) — December design/procurement outside the corpus, schematic/BOM unavailable, MCU unresolved | **OPEN — SYS/ELE decision; internal SPF V3 contradiction** |
| Document baseline | Recovered docs lack release status | SPF V00 is a V00 subteam document with unfilled template metadata (date/authors/approvers/change-record placeholders, extract lines 15, 31–41, 49–51), no release status, and its relationship to `Schede.xlsx` is not documented; differs in content (STM32L1/BQ27441 vs Schede BQ76905) — evidence with contradictions, not an approved baseline | **OPEN** |
| EPS↔OBC frame | Registers/opcodes/endianness undefined | Unchanged | **Blocked on the MCU identity and a released EPS ICD** |

## Files checked

- `Schede.xlsx` (2026-12-12): `CELLHOLDER-REQ-004` (spreadsheet row 270,
  extract line 290), `CELLHOLDER-REQ-012` (spreadsheet row 278, extract
  line 298), `EPS-REQ-009` (spreadsheet row 318, extract line 338);
  `EPS-REQ-069/070`; no EPS MCU part number in the requirement rows.
- `SPF V3` (`RED_SPF_V3.docx.txt`): Table 1.10 – Subsystems State Table
  (extract line 745); Table 2.2 – Operability Table, ST[12] (extract line 1061);
  Table 2.3 – Operational Database, TELEMETRY PARAMETERS `T_BATTERY_SOC`
  (extract line 1225); Table 3.9 – EPS Overview (extract line 1848);
  Table 3.13 – Batteries characteristics (extract lines 2010, 2014); diagram
  notes (extract lines 1513, 2209); §3.6.4 OBSW Design Description,
  "Interrupt-driven communication" (extract line 2295).
- `SPF V00` (`SPF_V00.txt`): template metadata placeholders (date, authors /
  reviewer / approver, change record V00 "First release", extract lines 15,
  31–41, 49–51); Table 2.8 – Subsystem states per operational mode (extract
  line 536); Table 3.2 – Operability of the service types (extract line 836);
  Table 3.3 – Operational Database `T_BATTERY_SOC` (extract line 1016).
- `ELE_DREP_Architecture_V01.docx.txt`: "EPS board specifications" (extract
  line 180), "I2C for on-board peripherals" (extract line 232),
  "Microcontroller architecture" (extract line 268), "System summary" table
  (extract line 310).
- `SW_DREP_Architecture_V01.docx.txt`: §2.1 Multi-processor architecture
  (extract line 106), §3.2 Interrupt-driven communication (extract line 168),
  §3.6 Battery management integration (extract line 233), §11.5 bms.h — battery
  management interface (extract line 1062).
- `StatusUpdate.txt` (status update dated 2026-12-03, slide header extract line
  535): "Status of the flight items" table — EPS (two boards), ELE, Custom, EM,
  "AWAITING DELIVERY", "Prototype boards ordered from JLCPCB" (extract lines
  238–243); electronics slide — "Prototype boards ordered from JLCPCB: EPS,
  OBC, TELECOM, CLEAR, CLOUD" (extract line 542).
- Recovered SharePoint inventory (folder
  `/sites/J2050space/Shared Documents/SUBTEAMS/ELE/ELE_april2026_orders`): the
  `ELE_april2026_orders` folder contains BOM and/or PCB/gerber files for
  AOCS_V2, GPIO_expander, OBC_V2.0, PH_V2.1, TELECOM, antenna_pcb,
  antenna_daughter (PCB/gerber only), batterytest3, pitch_adapter and
  spv1040completo, and no EPS set.

No EPS BOM, gerber or schematic is present in the recovered SharePoint corpus;
the recovered `ELE_april2026_orders` SharePoint folder contains BOM and/or
PCB/gerber files for AOCS_V2, GPIO_expander, OBC_V2.0, PH_V2.1, TELECOM,
antenna_pcb, antenna_daughter (PCB/gerber only), batterytest3, pitch_adapter
and spv1040completo, and no EPS set (recovered SharePoint inventory, folder
`/sites/J2050space/Shared Documents/SUBTEAMS/ELE/ELE_april2026_orders`). The
2026-12-03 status update reports an
EPS (two boards, EM) prototype awaiting delivery with prototype boards ordered
from JLCPCB (`StatusUpdate.txt` lines 238–243, 542), so a December EPS
design/procurement exists outside the recovered corpus; its schematic/BOM is
not available here and does not resolve the MCU/gas-gauge identity. No GitHub
issue was modified; this file is the reviewable draft and is **NOT POSTED**.
