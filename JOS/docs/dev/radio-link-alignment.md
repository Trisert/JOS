# Radio configuration vs link budget — alignment check

Status: analysis only. No behaviour or configuration was changed and no RF
re-qualification is claimed; the only code edit is a comment-only wording
clarification at `JOS/App/comms/radiolib_driver.cpp:12`. This note records which
parameters are aligned, which readings contradict each other across the document
set, and which need TT&C confirmation.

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
| TCXO control (`tcxoVoltage`) | `0.0f` — no TCXO control/DIO3 voltage configuration; does not prove the module has no TCXO (header comment line 12: `tcxoVoltage=0.0f (no TCXO control configured)`) | `radiolib_driver.cpp:12,107`; `SX1268.h:41-44`, `SX126x.cpp:1380-1384` |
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
Budget Analysis Report*, dated 06.04.2026 (`LINK_ARPT_V05.txt` line 15),
version header V01 (`line 16`). The change record (`lines 22–49`) lists:
V0.1 20.09.2024 "First Release" (`lines 27–29`); V0.2 30.09.2024 "Updated
data budget" (`lines 31–33`); V0.3 24.11.2024 "Updated link and data budget
philosophy" (`lines 35–37`); V0.4 12.04.2025 "Implemented statistical approach
for link computation" (`lines 39–41`); V0.5 22.12.2025 "Updated ground station
antenna" (`lines 43–45`); and V1 11.04.2026 "Updated template"
(`lines 47–49`). Source discrepancy: SPF V3 (`RED_SPF_V3.docx.txt` line 2987)
cites an older `RED_LINK-ARPT_2025-04-12_V0.4` / V0.4 identifier
(`RED_LINK-ARPT_2025-04-12_V0.4TTC_ANR_LinkDataBudget_V01`, also spelled
`TTC_ANR` there rather than `TTC_ANL`).

| Parameter | Value | Where |
|---|---|---|
| Frequency | 436 MHz | Introduction and losses (`LINK_ARPT_V05.txt` lines 123, 169); SPF V3 Table 3.28 (`RED_SPF_V3.docx.txt` line 2590); SW_DREP §6.1 (`SW_DREP_Architecture_V01.docx.txt` line 410: "436 MHz (TBC), UHF amateur band 435–438 MHz") |
| Frequency (conflicting reading) | 433 MHz | SPF V3 Table 3.9 (EPS Overview, caption line 1837), Telecomm row (`RED_SPF_V3.docx.txt` lines 1856–1857: "LoRa 126XF30 (SX1268), 433 MHz"); ELE_DREP LoRa transceiver specifications (`ELE_DREP_Architecture_V01.docx.txt` lines 199–201: "126XF30 (Semtech SX1268-based)", "433 MHz (amateur)"; also lines 318–319) |
| Bandwidth | 125 kHz | LoRa parameters configuration (`LINK_ARPT_V05.txt` line 138) |
| Spreading factor | SF10 (chosen from link analysis; 610 bps) | Results (`LINK_ARPT_V05.txt` line 189) |
| Coding rate | CR 4/8 ("highest redundancy ... CR = 4/8") | LoRa parameters configuration (`LINK_ARPT_V05.txt` line 161); Results, Table 17 (`line 1121`) |
| Upstream TT&C coding rate (open decision) | 4/5 | `TASKS.md` open-decisions paragraph: "CR 4/8 JOS vs 4/5 upstream TT&C" (no upstream TT&C document cited) |
| Full-power downlink | +30 dBm | Scenario 1 (`LINK_ARPT_V05.txt` line 192); Scenario 2 (`line 401`) |
| Low-power downlink | +22 dBm | Scenario 3, EPS-limited (`LINK_ARPT_V05.txt` line 610) |
| Space module | LoRa1268F30 / SX1268 (LoRa1278F30 drop-in) | Hardware configuration (`LINK_ARPT_V05.txt` line 132); SPF V3 Radio Transceiver (`RED_SPF_V3.docx.txt` lines 2724–2725); TTC_DREP (`TTC_DREP.txt` lines 231, 250); SW_DREP §6.1 notes the SX1268 is driven via RadioLib (`SW_DREP_Architecture_V01.docx.txt` line 403) |
| Ground uplink | +32 dBm | Uplink scenario (`LINK_ARPT_V05.txt` line 820) |
| Orbit / elevation | 550 km LEO; 20°/50° scenarios | Introduction (`line 123`) and scenario tables |

### Power and module output readings (side by side)

| Reading | Value | Source |
|---|---|---|
| Driver setting (chip-level argument to RadioLib) | 22 dBm | `radiolib_driver.cpp:107` |
| SPF V3 Table 3.28 TTC Quick Facts — signal power at LNA input | +22 dBm | `RED_SPF_V3.docx.txt` lines 2603–2604 (table lines 2584–2608) |
| SPF V3 Table 3.28 TTC Quick Facts — signal power at LNA output | +32 / +30 / +30 dBm (three columns, recorded as printed; table header lines 2586–2588: Uplink / Downlink / Beacon) | `RED_SPF_V3.docx.txt` lines 2605–2608 |
| ELE_DREP LoRa transceiver specifications — Max TX power | +30 dBm | `ELE_DREP_Architecture_V01.docx.txt` lines 195, 204–205 |
| Link budget — full-power downlink (Scenarios 1 and 2) | +30 dBm | `LINK_ARPT_V05.txt` lines 192, 401 |
| Link budget — EPS-limited downlink (Scenario 3) | +22 dBm | `LINK_ARPT_V05.txt` line 610 |
| Link budget — module capability quote | "switching circuit for RX/TX operations and a LNA providing up to +32 dBm output power" | `LINK_ARPT_V05.txt` line 132 |
| SPF V3 Table X — Operational parameters of LoRa1268F30 module | 31.6 dBm | `RED_SPF_V3.docx.txt` line 2737 (caption line 2725; parameter line 2736) |
| TTC_DREP Table 4 — Operational parameters of LoRa1268F30 module | 31.6 dBm | `TTC_DREP.txt` line 248 (caption line 250; parameter line 247) |
| TASKS open gap | "Power 22 vs 31.6 dBm" | `TASKS.md:58` |

These readings are recorded side by side; none is selected here as the single
authoritative setting. The driver's 22 dBm is within RadioLib's chip-level
-9..22 dBm range (see §3) and is also printed as the SPF V3 Table 3.28 LNA
input (+22 dBm). The document set contains conflicting module/PA/LNA output
readings (+30 dBm, 31.6 dBm, and +32/+30/+30 dBm); neither 22 dBm nor any of
those readings is selected as the single authoritative setting. Power and
module output configuration need TT&C confirmation.

## 3. Alignment

| Parameter | Driver | Document target | Verdict |
|---|---|---|---|
| Frequency | 436 MHz | 436 MHz in link budget, SPF V3 Table 3.28 and SW_DREP (TBC); 433 MHz in SPF V3 Table 3.9 and ELE_DREP | **Conflicting readings — needs TT&C/ELE confirmation** |
| Bandwidth | 125 kHz | 125 kHz (link budget) | Aligned |
| Spreading factor | SF10 | SF10 (link budget) | Aligned |
| Coding rate | 4/8 | 4/8 (link budget); 4/5 recorded as open upstream TT&C decision in `TASKS.md` | **Aligned with link budget; pending TT&C confirmation** on 4/8 vs 4/5 |
| Sync word | 0x12 | Not stated in the link budget | Unconfirmed, not a link-budget parameter |
| Output power | 22 dBm (chip-level argument; within RadioLib -9..22 dBm range and equal to SPF V3 Table 3.28 LNA input; see §2) | +30 dBm full power and +22 dBm EPS-limited in the link budget; +30 dBm max TX power in ELE_DREP; +32/+30/+30 dBm LNA output in SPF V3 Table 3.28; +32 dBm module LNA capability in the link budget; 31.6 dBm module operating parameter in SPF V3 Table X and TTC_DREP Tab. 4; `TASKS.md:58` records "Power 22 vs 31.6 dBm" | **Conflicting readings — none selected; needs TT&C confirmation** |
| Module | SX1268 / LoRa126XF30 (SPF V3 Table 3.9 and ELE_DREP print 126XF30 / 433 MHz) | LoRa1268F30/SX1268 in the link budget, SPF V3 and TTC_DREP; SX1268 via RadioLib in SW_DREP; **LoRa1262F30-433TCXO** in the 03.12.2026 status update (`StatusUpdate.txt` line 279) | **Conflicting — needs TT&C confirmation** |
| TCXO | `tcxoVoltage = 0.0f`: no TCXO control/DIO3 voltage configuration (`radiolib_driver.cpp:12,107`) | TCXO module named in the status update; no datasheet voltage recorded | **Unconfirmed** — `0.0f` does not prove the module has no TCXO; requires the datasheet-specified voltage unless an internal reference is documented |
| Regulator | DCDC | Not stated | Unconfirmed |

The bandwidth and spreading factor are aligned. The frequency is aligned with
the link budget, SPF V3 Table 3.28 and SW_DREP (436 MHz, marked TBC in
SW_DREP), but SPF V3 Table 3.9 and ELE_DREP print 433 MHz; the two readings
are recorded and need TT&C/ELE confirmation. The coding rate matches the link
budget's CR 4/8 selection, but it is **not closed**: `TASKS.md` records the
open netlist/upstream decision "CR 4/8 JOS vs 4/5 upstream TT&C" (no upstream
document source is cited there), so it remains pending TT&C confirmation.

The power readings do not agree and are not resolved by picking one: 22 dBm
in the driver; +22 dBm at the SPF V3 Table 3.28 LNA input; +32/+30/+30 dBm at
the SPF V3 Table 3.28 LNA output; +30 dBm full power and +22 dBm EPS-limited
in the link budget; +30 dBm Max TX power in ELE_DREP; +32 dBm module LNA
capability in the link budget; and 31.6 dBm module operating power in SPF V3
Table X and TTC_DREP Tab. 4 (`TASKS.md:58` records "Power 22 vs 31.6 dBm").
The driver's 22 dBm is within RadioLib's -9..22 dBm chip-level range and is
also printed as the SPF V3 Table 3.28 LNA input, but that does not resolve the
conflicting module/PA/LNA output readings; none is selected here. Power and
module output configuration need TT&C confirmation. The driver contains no
policy for switching between power levels.

### Chip-level setting vs module-level output

Vendored RadioLib `SX1268::checkOutputPower` and `SX1262::checkOutputPower`
accept only **-9..22 dBm** (`SX1268.cpp:110-115`; `SX1262.cpp:109-114`). A
power argument above 22 dBm is rejected with
`RADIOLIB_ERR_INVALID_OUTPUT_POWER`, so **+30 dBm and 31.6 dBm cannot be
selected through RadioLib `begin()` / `setOutputPower()`** as a chip-level
argument. The link budget describes the LoRa1268F30 module as having a
"switching circuit for RX/TX operations and a LNA providing up to +32 dBm
output power" (`LINK_ARPT_V05.txt` line 132).

How the module-level output is set (internal PA/LNA, fixed, or a control pin)
is **not documented in the available sources**:

- The module pin tables list only VCC, GND, NRESET, BUSY, NSS, SCK, MISO,
  MOSI, DIO1, GND_ANT and ANT — no PA control pin, and DIO3 is not listed
  (all other pins are unconnected): TTC_DREP (06.04.2026) Table 5
  (`TTC_DREP.txt` lines 251–324) and SPF V3 (06.06.2026) Table X pin table
  (`RED_SPF_V3.docx.txt` lines 2739–2799).
- The module datasheet `TTC_DSH_LoRa126XF30_V2.4` is referenced
  (`LINK_ARPT_V05.txt` line 78; `TTC_DREP.txt` lines 67, 231;
  `RED_SPF_V3.docx.txt` line 2724) but is not in the corpus.

TT&C must supply the module datasheet/schematic. No module-level PA control
scheme is prescribed here, and such control is not claimed to be required.

- **Chip-level setting:** the current 22 dBm setting is within the RadioLib
  range and no code or configuration change is made.
- **Module-level setting:** unresolved; how +30 dBm or 31.6 dBm (or the
  +32/+30/+30 dBm LNA output readings) are set is not documented in the
  available sources. TT&C must supply the datasheet/schematic.

## 4. Requires TT&C confirmation

1. **Frequency:** 436 MHz (link budget; SPF V3 Table 3.28; SW_DREP "436 MHz
   (TBC)") vs 433 MHz (SPF V3 Table 3.9; ELE_DREP).
2. **Module identity and revision:** LoRa1268F30/SX1268 (link budget; April
   2026 TELECOM BOM; SPF V3; TTC_DREP) or LoRa1262F30-433TCXO (03.12.2026
   status update); SPF V3 Table 3.9 and ELE_DREP print LoRa 126XF30 /
   433 MHz. The module datasheet `TTC_DSH_LoRa126XF30_V2.4` referenced by the
   documents is not in the corpus.
3. **TCXO supply voltage / `tcxoVoltage`:** the driver passes `0.0f`
   (`radiolib_driver.cpp:107`), which means no TCXO control/DIO3 voltage
   configuration (`radiolib_driver.cpp:12` comment; `SX1268.h:41-44`;
   `SX126x.cpp:1380-1384`) and does not prove the module has no TCXO. A TCXO
   module requires the datasheet-specified voltage value unless its datasheet
   confirms an internal reference makes `0.0f` sufficient.
4. **Coding rate:** confirm CR 4/8 (`TTC_ANL_LinkDataBudget_V01`, extract lines
   161 and 1121) against CR 4/5 recorded as the open upstream TT&C decision in
   `TASKS.md` (no upstream document source cited).
5. **Power target and policy:** choose among driver 22 dBm (within RadioLib's
   -9..22 dBm chip-level range and equal to the SPF V3 Table 3.28 LNA input),
   +22 dBm EPS-limited (link budget), +30 dBm full power (link budget),
   +30 dBm max TX power (ELE_DREP), +32/+30/+30 dBm LNA output (SPF V3
   Table 3.28), +32 dBm module LNA capability (link budget), and the 31.6 dBm
   module operating parameter (SPF V3 Table X; TTC_DREP Tab. 4). None is
   selected here. Whether 22 dBm is an intentional low-power cap or a
   placeholder must be decided by TT&C; if multiple levels are used, define
   the switching policy and its authority (EPS state/telemetry).
6. **Module-level output setting:** the current 22 dBm chip-level setting is
   within the RadioLib -9..22 dBm range and no code or configuration change is
   made. How the module-level output is set (internal PA/LNA, fixed, or a
   control pin) is not documented in the available sources: TTC_DREP
   (06.04.2026) Table 5 and SPF V3 (06.06.2026) Table X pin table list no PA
   control pin (DIO3 not listed; all other pins unconnected) and the
   referenced module datasheet/schematic `TTC_DSH_LoRa126XF30_V2.4` is not in
   the corpus. TT&C must supply the datasheet/schematic; no PA control scheme
   is prescribed.
7. **Antenna/J2 interface and harness losses** at 436 MHz; whether the link
   budget's assumptions still hold for the final module.
8. **Link-budget re-run** for the TCXO module and the final ground-station
   antenna.

No behaviour or configuration change was made: the available data is
insufficient to choose a TCXO voltage, a power target, or a module-level
output setting. The only code edit is the comment-only wording correction at
`radiolib_driver.cpp:12`. The driver's 22 dBm remains as-is; it is recorded
here as one of several conflicting readings, not as proof of the +30 dBm or
31.6 dBm requirement.

## 5. Sources consulted

- `RED_SPF_V3.docx.txt` (SPF V3): Table 3.9 caption line 1837 and Telecomm
  row lines 1856–1858; Table 3.28 lines 2584–2608; Radio Transceiver
  lines 2723–2737; Table X pin table lines 2739–2799; data-budget reference
  line 2987.
- `ELE_DREP_Architecture_V01.docx.txt`: LoRa transceiver specifications lines
  195–205; Telecomm row lines 318–319.
- `SW_DREP_Architecture_V01.docx.txt`: §6.1 Radio link summary lines 401–410
  (RadioLib/SX1268 note line 403; "436 MHz (TBC)" line 410).
- `LINK_ARPT_V05.txt` (`TTC_ANL_LinkDataBudget_V01`): date/version lines 15–16;
  change record lines 22–49; reference documents line 78; frequency lines
  123, 169; hardware configuration line 132; BW line 138; CR line 161; SF
  line 189; scenarios lines 192, 401, 610, 820; Table 17 line 1121.
- `TTC_DREP.txt`: reference documents line 67; radio transceiver line 231;
  Table 4 lines 232–250 (value line 248); Table 5 lines 251–324.
- `StatusUpdate.txt`: TT&C board and LoRa module status lines 274–279
  (LoRa1262F30-433TCXO line 279).
- `TASKS.md`: row 23 line 58 ("Power 22 vs 31.6 dBm"); row 52; open
  decisions paragraph (CR 4/8 vs 4/5).
