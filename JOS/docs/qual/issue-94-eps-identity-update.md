# Issue #94 update — draft, not posted

Status: **draft only.** This text was prepared from the 2026-12-14 read-only
SharePoint review. It has **not** been posted to GitHub and issue #94 has not
been modified or closed. It is stored in the repo so the update can be
reviewed and published by a human.

## Proposed issue comment

> **Update from the 2026-12-14 document review — gas gauge resolved, EPS MCU
> still open.**
>
> **1. Gas gauge — can be closed as BQ76905.** The newer ELE requirement set
> (`Schede.xlsx`, 2026-12-12) is consistent with SPF V3:
> - `CELLHOLDER-REQ-004`: the Cell Holder measures both series-group voltages
>   and pack current, supports balancing, and connects its **BQ76905** monitor
>   to the EPS over I2C.
> - `CELLHOLDER-REQ-012`: BQ76905 I2C to `MONITOR_SCL`/`MONITOR_SDA` on
>   J9.13/J9.14 through 1 kΩ series resistors.
> - `EPS-REQ-009`: the EPS measures through the Cell Holder monitor on
>   `MONITOR_SCL`/`MONITOR_SDA`.
>
> `BQ27441` appears only in older text (`SW_DREP_Architecture_V01` and
> `SPF V00`, 2026-11-29: "Battery State of Charge (BQ27441 Gas Gauge via
> EPS)"). Treat those as stale. ELE's formal confirmation is still welcome,
> but the documents no longer conflict on the monitor.
>
> **2. EPS MCU — still open, and the newest SYS document says STM32L1.**
> - `SPF V00` (2026-11-29, Jacopo Coccimiglio) says "EPS MCU (STM32L1 BMS)"
>   and "the EPS STM32L1".
> - SPF V3 Tab. 3.9 says `EPS/PDU | STM32L496VGT3`, and the same document
>   says the three primary subsystem boards are all STM32L4.
> - `ELE_DREP_Architecture_V01` says STM32L496VGT3.
> - `Schede.xlsx` does not name any EPS MCU.
> - There is no EPS BOM, gerber or schematic in SharePoint (the EPS was not
>   in the April order).
>
> So the newest SYS document points to **L1**, while SPF V3/ELE point to
> **L496**. This is a genuine SYS/ELE decision; it cannot be resolved from the
> corpus. Please confirm the EPS MCU part number from a released EPS
> schematic or BOM.
>
> **3. Document baseline — still not approved.** SPF V3, the DREPs and SPF
> V00 are subteam versions without release status; SPF V00 is a roll-up, not
> an approved baseline. Treat them as best available evidence and confirm
> with SYS/ELE.
>
> **What changes in #94:** question 2 (gas gauge) can be closed as BQ76905.
> Question 1 (EPS MCU) remains open. Question 3 (baseline) remains open.
> No firmware change is made until the MCU identity is confirmed; `bms_poll()`
> stays a seam.

## What changed / what still blocks

| Item | Before | After 2026-12-14 review | Status |
|---|---|---|---|
| Gas gauge | BQ76905 vs BQ27441 | BQ76905 on the Cell Holder, I2C to EPS; BQ27441 only in older text | **Resolved in documents**; formal ELE confirmation optional |
| EPS MCU | L496 (SPF V3/ELE DREP) vs L1 (older docs) | SPF V00 (29/11) still says L1; SPF V3/ELE DREP say L496; Schede silent; no EPS schematic/BOM | **Open — SYS/ELE decision** |
| Document baseline | Recovered docs lack release status | SPF V00 is also a roll-up without release status | **Open** |
| EPS↔OBC frame | Registers/opcodes/endianness undefined | Unchanged | **Blocked on the MCU identity and a released EPS ICD** |

## Files checked

- `Schede.xlsx` (2026-12-12): `CELLHOLDER-REQ-004/012`, `EPS-REQ-009`,
  `EPS-REQ-069/070`.
- `SPF V00` (2026-11-29): "EPS MCU (STM32L1 BMS)".
- SPF V3 Tab. 3.9: `EPS/PDU | STM32L496VGT3`.
- `ELE_DREP_Architecture_V01`: STM32L496VGT3.
- `SW_DREP_Architecture_V01`: STM32L1 and BQ27441 (older text).

No GitHub issue was modified; this file is the reviewable draft.
