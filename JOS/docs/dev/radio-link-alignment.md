# Radio configuration vs link budget — alignment check

Status: analysis only. No code or configuration was changed and no RF
re-qualification is claimed. This note records which parameters are aligned,
which match only a fallback scenario, and which need TT&C confirmation.

## 1. Current driver configuration

Source: `JOS/App/comms/radiolib_driver.cpp`, header comment lines 10–12 and
the `radio.begin(...)` call at line 107.

| Parameter | Value | Source |
|---|---|---|
| Frequency | 436.0 MHz | `radiolib_driver.cpp:107` |
| Bandwidth | 125 kHz | `radiolib_driver.cpp:107` |
| Spreading factor | SF10 | `radiolib_driver.cpp:107` |
| Coding rate | 4/8 | `radiolib_driver.cpp:107` |
| Sync word | 0x12 | `radiolib_driver.cpp:107` |
| Output power | **22 dBm** | `radiolib_driver.cpp:107` |
| Preamble | 8 symbols | `radiolib_driver.cpp:107` |
| TCXO voltage | **0.0 V (no TCXO)** | `radiolib_driver.cpp:107`, 8th argument |
| Regulator | DCDC (`useRegulatorLDO = false`) | `radiolib_driver.cpp:107`, 9th argument |

## 2. Link-budget requirements

Source: `RED_LINK-ARPT_V0.5` (2026-11-12), text extract used by the
2026-12-14 review.

| Parameter | Value | Where |
|---|---|---|
| Frequency | 436 MHz | Link-budget analysis, 436 MHz frequency column |
| Bandwidth | 125 kHz | §1 bandwidth selection |
| Spreading factor | SF10 (selected by the link analysis) | §1 SF table/analysis |
| Coding rate | CR 4/8 (highest redundancy) | §1 CR selection |
| Full-power downlink | **+30 dBm** | Best/nominal scenarios, e.g. "transmitting at full power of +30 dBm" |
| Low-power downlink | **+22 dBm** | EPS-limited scenario: "transmission power has decreased to +22 dBm" |
| Space module | LoRa1268F30 / SX1268 (LoRa1278F30 drop-in) | §1 hardware configuration |
| Ground uplink | +32 dBm | Uplink scenario |
| Orbit / elevation | 550 km LEO; 20°/50° scenarios | §1 and scenario tables |

## 3. Alignment

| Parameter | Driver | Document target | Verdict |
|---|---|---|---|
| Frequency | 436 MHz | 436 MHz | Aligned |
| Bandwidth | 125 kHz | 125 kHz | Aligned |
| Spreading factor | SF10 | SF10 | Aligned |
| Coding rate | 4/8 | 4/8 | Aligned |
| Sync word | 0x12 | Not stated in the link budget | Unconfirmed, not a link-budget parameter |
| Output power | 22 dBm | +30 dBm full power; +22 dBm only in the EPS-limited scenario | **Fallback-only** — the driver is set to the low-power value, not the full-power target |
| Module | SX1268 / LoRa126XF30 (April identity) | LoRa1268F30/SX1268 in the link budget; **LoRa1262F30-433TCXO** in the December status update | **Conflicting** — the QM module identity changed |
| TCXO | 0.0 V (none) | TCXO module named in the December status update | **Conflicting/unconfirmed** — a TCXO module needs a non-zero `tcxoVoltage` |
| Regulator | DCDC | Not stated | Unconfirmed |

The frequency, bandwidth, SF and CR are aligned and need no change. The
**22 dBm setting is not the +30 dBm full-power target**: it matches the
link-budget scenario where the EPS limits transmission to +22 dBm. Whether
that is an intentional operational cap or a placeholder must be decided by
TT&C; the driver does not contain a policy for switching between 22 and
30 dBm.

## 4. Requires TT&C confirmation

1. Final flight/QM module part number and revision: LoRa126XF30/SX1268
   (April TELECOM BOM and link budget) or LoRa1262F30-433TCXO (December
   status update).
2. TCXO supply voltage and the required RadioLib `tcxoVoltage` value. The
   driver currently passes `0.0f`; this is incompatible with a TCXO module
   unless the module has an internal reference and the datasheet says so.
3. Whether +30 dBm is the operational target and whether 22 dBm is an
   intentional low-power cap or a placeholder. If both are used, the switching
   policy and its authority (EPS state/telemetry) must be defined.
4. PA/LNA supply, current and thermal limits at +30 dBm; the link budget
   describes a module LNA capable of up to +32 dBm, not the JOS setting.
5. Antenna/J2 interface and harness losses at 436 MHz; whether the link
   budget's assumptions still hold for the final module.
6. Whether the link budget must be re-run for the TCXO module and the final
   ground-station antenna.

No code change was made: the certain data is insufficient to choose a TCXO
voltage or a power policy. The driver's 22 dBm remains as-is and is recorded
here as a fallback-scenario value, not as proof of the +30 dBm requirement.
