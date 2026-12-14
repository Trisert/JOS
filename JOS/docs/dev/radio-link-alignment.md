# Radio configuration vs link budget — alignment check

Status: analysis only. No code or configuration was changed and no RF
re-qualification is claimed. This note records which parameters are aligned,
which readings contradict each other across the document set, and which need
TT&C confirmation.

## 1. Current driver configuration

Source: `JOS/App/comms/radiolib_driver.cpp`, header comment lines 10–12 and
the `radio.begin(...)` call at line 107. RadioLib is the vendored copy under
`JOS/Core/Inc/RadioLib/`.

| Parameter | Value | Source |
|---|---|---|
| Frequency | 436.0 MHz | `radiolib_driver.cpp:107` |
| Bandwidth | 125 kHz | `radiolib_driver.cpp:107` |
| Spreading factor | SF10 | `radiolib_driver.cpp:107` |
| Coding rate | 4/8 | `radiolib_driver.cpp:107` |
| Sync word | 0x12 | `radiolib_driver.cpp:107` |
| Output power | 22 dBm (chip-level argument to RadioLib; see §3) | `radiolib_driver.cpp:107` |
| Preamble | 8 symbols | `radiolib_driver.cpp:107` |
| TCXO control (`tcxoVoltage`) | `0.0f` — no TCXO control/DIO3 voltage configuration; does not prove the module has no TCXO | `radiolib_driver.cpp:107`; `SX1268.h:41-44`, `SX126x.cpp:1380-1384` |
| Regulator | DCDC (`useRegulatorLDO = false`) | `radiolib_driver.cpp:107`, 9th argument |

RadioLib applies TCXO control only when `!XTAL && tcxoVoltage > 0.0f`
(`SX126x.cpp:1380-1384`), and `tcxoVoltage` is documented as the reference
voltage set on DIO3 (`SX1268.h:41-44`). Passing `0.0f` therefore means the
driver performs no TCXO control or DIO3 voltage configuration; it does not
prove the module has no TCXO. A TCXO module requires the datasheet-specified
voltage value unless its datasheet confirms an internal reference makes
`0.0f` sufficient.

## 2. Documented requirements and readings

Source for the link budget: `TTC_ANL_LinkDataBudget_V01` — *Link and Data
Budget Analysis Report*, date 06.04.2026, Version V01, change record V0.5
dated 22.12.2025 (`LINK_ARPT_V05.txt` lines 12–16 and 43–46).

| Parameter | Value | Where |
|---|---|---|
| Frequency | 436 MHz | Introduction and losses (`LINK_ARPT_V05.txt` lines 123, 169) |
| Bandwidth | 125 kHz | LoRa parameters configuration (`LINK_ARPT_V05.txt` line 138) |
| Spreading factor | SF10 (chosen from link analysis; 610 bps) | Results (`LINK_ARPT_V05.txt` line 189) |
| Coding rate | CR 4/8 ("highest redundancy ... CR = 4/8") | LoRa parameters configuration (`LINK_ARPT_V05.txt` line 161); Results, Table 17 (`line 1121`) |
| Upstream TT&C coding rate (open decision) | 4/5 | `TASKS.md` open-decisions paragraph: "CR 4/8 JOS vs 4/5 upstream TT&C" (no upstream TT&C document cited) |
| Full-power downlink | +30 dBm | Scenario 1 (`LINK_ARPT_V05.txt` line 192); Scenario 2 (`line 401`) |
| Low-power downlink | +22 dBm | Scenario 3, EPS-limited (`LINK_ARPT_V05.txt` line 610) |
| Space module | LoRa1268F30 / SX1268 (LoRa1278F30 drop-in) | Hardware configuration (`LINK_ARPT_V05.txt` line 132) |
| Ground uplink | +32 dBm | Uplink scenario (`LINK_ARPT_V05.txt` line 820) |
| Orbit / elevation | 550 km LEO; 20°/50° scenarios | Introduction (`line 123`) and scenario tables |

### Power and module output readings (side by side)

| Reading | Value | Source |
|---|---|---|
| Driver setting (chip-level) | 22 dBm | `radiolib_driver.cpp:107` |
| Link budget full power | +30 dBm | `LINK_ARPT_V05.txt` lines 192, 401 |
| Link budget EPS-limited | +22 dBm | `LINK_ARPT_V05.txt` line 610 |
| SPF V3 Table X — Operational parameters of LoRa1268F30 module | 31.6 dBm | `RED_SPF_V3.docx.txt` line 2737 |
| TTC_DREP Tab. 4 — Operational parameters of LoRa1268F30 module | 31.6 dBm | `TTC_DREP.txt` line 248 |
| TASKS open gap | "Power 22 vs 31.6 dBm" | `TASKS.md:58` |

These readings are recorded side by side; none is selected here as the single
authoritative setting. Power and module configuration need TT&C confirmation.

## 3. Alignment

| Parameter | Driver | Document target | Verdict |
|---|---|---|---|
| Frequency | 436 MHz | 436 MHz (link budget) | Aligned |
| Bandwidth | 125 kHz | 125 kHz (link budget) | Aligned |
| Spreading factor | SF10 | SF10 (link budget) | Aligned |
| Coding rate | 4/8 | 4/8 (link budget); 4/5 recorded as open upstream TT&C decision in `TASKS.md` | **Aligned with link budget; pending TT&C confirmation** on 4/8 vs 4/5 |
| Sync word | 0x12 | Not stated in the link budget | Unconfirmed, not a link-budget parameter |
| Output power | 22 dBm | +30 dBm full power and +22 dBm EPS-limited in the link budget; 31.6 dBm module operating parameter in SPF V3 Table X and TTC_DREP Tab. 4; `TASKS.md:58` records "Power 22 vs 31.6 dBm" | **Conflicting readings — needs TT&C confirmation** (driver 22 dBm matches only the EPS-limited link-budget scenario) |
| Module | SX1268 / LoRa126XF30 (April identity) | LoRa1268F30/SX1268 in the link budget; **LoRa1262F30-433TCXO** in the 03.12.2026 status update (`StatusUpdate.txt` line 279) | **Conflicting — needs TT&C confirmation** |
| TCXO | `tcxoVoltage = 0.0f`: no TCXO control/DIO3 voltage configuration | TCXO module named in the status update; no datasheet voltage recorded | **Unconfirmed** — `0.0f` does not prove the module has no TCXO; requires the datasheet-specified voltage unless an internal reference is documented |
| Regulator | DCDC | Not stated | Unconfirmed |

The frequency, bandwidth and spreading factor are aligned. The coding rate
matches the link budget's CR 4/8 selection, but it is **not closed**: `TASKS.md`
records the open netlist/upstream decision "CR 4/8 JOS vs 4/5 upstream TT&C"
(no upstream document source is cited there), so it remains pending TT&C
confirmation.

The power readings do not agree and are not resolved by picking one: 22 dBm
in the driver, +30 dBm full power and +22 dBm EPS-limited in the link budget,
and 31.6 dBm as the LoRa1268F30 module operating parameter in SPF V3 Table X
and TTC_DREP Tab. 4 (`TASKS.md:58` records "Power 22 vs 31.6 dBm"). The
driver's 22 dBm matches the link-budget scenario where EPS limits transmission
to +22 dBm, but it is not evidence for the +30 dBm full-power target or the
31.6 dBm module rating. Power and module configuration need TT&C confirmation.
The driver contains no policy for switching between power levels.

### Chip-level setting vs module-level PA output

Vendored RadioLib `SX1268::checkOutputPower` and `SX1262::checkOutputPower`
accept only **-9..22 dBm** (`SX1268.cpp:110-115`; `SX1262.cpp:109-114`). A
power argument above 22 dBm is rejected with
`RADIOLIB_ERR_INVALID_OUTPUT_POWER`, so **+30 dBm and 31.6 dBm cannot be
selected through RadioLib `begin()` / `setOutputPower()`**. Those higher
figures are module-level PA/LNA output: the LoRa1268F30 "incorporates a
switching circuit for RX/TX operations and a LNA providing up to +32 dBm
output power" (`LINK_ARPT_V05.txt` line 132). Reaching them requires
module-specific PA control, distinct from the chip-level power argument.

- **Chip-level plan:** the current 22 dBm setting is within the RadioLib range
  and no code change is made.
- **Module-level plan:** if +30 dBm or 31.6 dBm is required, define the
  module-specific PA control (and PA/LNA supply, current and thermal limits)
  separately from RadioLib's chip-level power argument.

## 4. Requires TT&C confirmation

1. **Module identity and revision:** LoRa1268F30/SX1268 (link budget; April
   TELECOM BOM) or LoRa1262F30-433TCXO (03.12.2026 status update).
2. **TCXO supply voltage / `tcxoVoltage`:** the driver passes `0.0f`, which
   means no TCXO control/DIO3 voltage configuration (`SX1268.h:41-44`;
   `SX126x.cpp:1380-1384`) and does not prove the module has no TCXO. A TCXO
   module requires the datasheet-specified voltage value unless its datasheet
   confirms an internal reference makes `0.0f` sufficient.
3. **Coding rate:** confirm CR 4/8 (`TTC_ANL_LinkDataBudget_V01`, extract lines
   161 and 1121) against CR 4/5 recorded as the open upstream TT&C decision in
   `TASKS.md` (no upstream document source cited).
4. **Power target and policy:** choose between +30 dBm full power (link
   budget), the 31.6 dBm module operating parameter (SPF V3 Table X;
   TTC_DREP Tab. 4) and 22 dBm (driver; EPS-limited link-budget scenario).
   Whether 22 dBm is an intentional low-power cap or a placeholder must be
   decided by TT&C; if multiple levels are used, define the switching policy
   and its authority (EPS state/telemetry).
5. **Chip-level vs module-level power plan:** current 22 dBm is within the
   RadioLib -9..22 dBm range and no code change is made. Reaching +30 dBm or
   31.6 dBm is a separate module-level PA control question (the link budget's
   LNA up to +32 dBm is module capability, not a JOS setting); confirm PA/LNA
   supply, current and thermal limits.
6. **Antenna/J2 interface and harness losses** at 436 MHz; whether the link
   budget's assumptions still hold for the final module.
7. **Link-budget re-run** for the TCXO module and the final ground-station
   antenna.

No code change was made: the available data is insufficient to choose a TCXO
voltage, a power target, or a module-level PA control scheme. The driver's
22 dBm remains as-is; it is recorded here as one of several conflicting
readings, not as proof of the +30 dBm or 31.6 dBm requirement.
