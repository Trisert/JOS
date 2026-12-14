#!/usr/bin/env python3
"""Validate and render Radio GPIO HIL evidence for GitHub issue #54.

This tool never talks to hardware and never executes a HIL case. It validates
records produced by an operator; PASS requires observed output and hashed
artifacts. A syntactically valid NOT RUN template is not qualification.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 3
CASES = (
    ("pin_map", "Released-schematic, J3 and expander map confirmation"),
    ("cold_boot", "Cold boot with expander default state"),
    ("radio_init", "Radio initialization through the expander"),
    ("tx", "TX CS/BUSY/DIO1 sequence and RF frame"),
    ("rx_dio1", "RX DIO1 at the expander and OBC_EXP_INT to the MCU"),
    ("radio_reset", "RESET_RADIO pulse and recovery"),
    ("deploy_sampling", "DEPLOY_CONFIRM sampling in both passive fixture states"),
    ("reset_deploy_interlock", "RESET_RADIO pulse cannot create a deployment indication"),
)
# Signals whose OBC-side carrier is the MCP23017 expander on Y-, plus the one
# MCU interrupt line. DIO1/DIO3/BUSY are expander inputs, not MCU GPIOs.
SIGNALS = (
    "CS_TTC",
    "RESET_RADIO",
    "LORA_BUSY",
    "LORA_DIO1",
    "LORA_DIO3",
    "DEPLOY_CONFIRM",
    "OBC_EXP_INT",
)
# COMMS J3 pins confirmed from released/visible evidence. RESET_RADIO,
# DEPLOY_CONFIRM and LORA_DIO3 are required for completion but remain pending
# the released COMMS schematic/ICD; the April 2026 schematic ties J3.4 to a
# fused DEPLOY_SENSE/LoRa_NRST junction and leaves J3.5 unconnected.
J3_PINS = {
    "CS_TTC": 14,
    "LORA_BUSY": 13,
    "LORA_DIO1": 15,
}
J3_PINS_REQUIRED_FOR_COMPLETION = frozenset(J3_PINS) | {
    "RESET_RADIO",
    "DEPLOY_CONFIRM",
    "LORA_DIO3",
}
J3_PIN_NOTES = {
    "RESET_RADIO": (
        "April 2026 TELECOM schematic ties J3 pin 4 to a fused "
        "DEPLOY_SENSE/LoRa_NRST junction and leaves J3 pin 5 unconnected; "
        "December BRIDGEMINUS-REQ-006 requires LoRa NRESET driven only by "
        "RESET_RADIO, but no released COMMS schematic/ICD confirms the J3 pin."
    ),
    "DEPLOY_CONFIRM": (
        "April 2026 TELECOM schematic J3 pin 4 is the fused "
        "DEPLOY_SENSE/LoRa_NRST net; December DEPLOY_CONFIRM is a Y- expander "
        "input (YMINUS-REQ-019); J3 pin pending the released ICD."
    ),
    "LORA_DIO3": (
        "April 2026 TELECOM schematic leaves the module DIO3 pin unconnected; "
        "December LORA_DIO3 is a Y- expander input (YMINUS-REQ-019); J3 pin "
        "pending the released ICD."
    ),
    "OBC_EXP_INT": (
        "MCU-side J6.13 only (OBC-REQ-022, YMINUS-REQ-067); not routed on J3."
    ),
}
PIN_MAP_FIELDS = frozenset(
    {
        "observed_net",
        "schematic_reference",
        "carrier",
        "port_pin",
        "j3_pin",
        "j3_pin_note",
    }
)
TOP_LEVEL_FIELDS = frozenset(
    {
        "schema_version",
        "issue",
        "operator",
        "started_at",
        "firmware",
        "hardware",
        "pin_map",
        "cases",
        "notes",
    }
)
CASE_FIELDS = frozenset({"id", "title", "status", "observed", "blocker", "evidence"})
EVIDENCE_FIELDS = frozenset({"path", "sha256", "captured_at", "description"})
FIRMWARE_FIELDS = ("commit", "dirty", "image_sha256")
HARDWARE_FIELDS = (
    "obc_board_revision",
    "comms_board_revision",
    "y_minus_board_revision",
    "schematic_document",
    "schematic_revision",
    "comms_schematic_document",
    "comms_schematic_revision",
    "expander_schematic_document",
    "expander_schematic_revision",
    "expander_bit_map_document",
    "obc_expander_address",
    "obc_exp_int_pullup_document",
    "obc_exp_int_exti_edge",
    "j6_harness_document",
    "j6_harness_revision",
    "deploy_fixture_procedure",
    "setup_description",
)
STATUSES = {"NOT_RUN", "PASS", "FAIL", "BLOCKED"}
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _expected_carrier(signal: str) -> str:
    """Return the only allowed carrier for a signal."""
    return "MCU" if signal == "OBC_EXP_INT" else "expander"


def template() -> dict[str, Any]:
    """Return a blank record. Missing metadata is intentional until HIL runs."""
    return {
        "schema_version": SCHEMA_VERSION,
        "issue": 54,
        "operator": None,
        "started_at": None,
        "firmware": {key: None for key in FIRMWARE_FIELDS},
        "hardware": {key: None for key in HARDWARE_FIELDS},
        "pin_map": {
            signal: {
                "observed_net": None,
                "schematic_reference": None,
                "carrier": None,
                "port_pin": None,
                "j3_pin": J3_PINS.get(signal),
                "j3_pin_note": J3_PIN_NOTES.get(signal),
            }
            for signal in SIGNALS
        },
        "cases": [
            {
                "id": case_id,
                "title": title,
                "status": "NOT_RUN",
                "observed": None,
                "blocker": None,
                "evidence": [],
            }
            for case_id, title in CASES
        ],
        "notes": "Preparation template only. No target HIL case has been executed.",
    }


def _is_nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_exact_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _path_has_unsafe_chars(value: str) -> bool:
    return "\x00" in value or any(0xD800 <= ord(char) <= 0xDFFF for char in value)


def _safe_text(value: Any) -> str:
    """Return printable ASCII so error output cannot raise UnicodeEncodeError."""
    return str(value).encode("ascii", "backslashreplace").decode("ascii")


def _valid_timestamp(value: Any) -> bool:
    if not _is_nonempty(value):
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None


def _required_text(errors: list[str], obj: dict[str, Any], key: str, path: str) -> None:
    if not _is_nonempty(obj.get(key)):
        errors.append(f"{path}.{key} must be a non-empty string")


def _optional_text(errors: list[str], obj: dict[str, Any], key: str, path: str) -> None:
    value = obj.get(key)
    if value is not None and not isinstance(value, str):
        errors.append(f"{path}.{key} must be a string or null")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_document(document: Any, evidence_root: Path | None = None) -> list[str]:
    """Validate structure and any supplied evidence; never infer test outcomes."""
    errors: list[str] = []
    if not isinstance(document, dict):
        return ["document must be a JSON object"]
    for key in document:
        if key not in TOP_LEVEL_FIELDS:
            errors.append(f"document has unknown field {key!r}")
    schema_version = document.get("schema_version")
    if not _is_exact_int(schema_version) or schema_version != SCHEMA_VERSION:
        errors.append(f"schema_version must be the integer {SCHEMA_VERSION}")
    issue = document.get("issue")
    if not _is_exact_int(issue) or issue != 54:
        errors.append("issue must be the integer 54")

    firmware = document.get("firmware")
    if not isinstance(firmware, dict):
        errors.append("firmware must be an object")
        firmware = {}
    hardware = document.get("hardware")
    if not isinstance(hardware, dict):
        errors.append("hardware must be an object")
        hardware = {}
    pin_map_value = document.get("pin_map")
    pin_map_is_object = isinstance(pin_map_value, dict)
    if not pin_map_is_object:
        errors.append("pin_map must be an object")
    pin_map = pin_map_value if pin_map_is_object else {}

    for key in firmware:
        if key not in FIRMWARE_FIELDS:
            errors.append(f"firmware has unknown field {key!r}")
    for key in hardware:
        if key not in HARDWARE_FIELDS:
            errors.append(f"hardware has unknown field {key!r}")
    for key in ("operator", "notes"):
        _optional_text(errors, document, key, "document")
    for key in HARDWARE_FIELDS:
        _optional_text(errors, hardware, key, "hardware")

    for key in ("commit", "image_sha256"):
        value = firmware.get(key)
        if value is not None:
            pattern = HEX40 if key == "commit" else HEX64
            if not isinstance(value, str) or not pattern.fullmatch(value):
                errors.append(f"firmware.{key} has an invalid lowercase hex digest")
    if firmware.get("dirty") is not None and not isinstance(firmware.get("dirty"), bool):
        errors.append("firmware.dirty must be true, false, or null")
    if document.get("started_at") is not None and not _valid_timestamp(document["started_at"]):
        errors.append("started_at must be an ISO-8601 timestamp with a timezone")

    if pin_map_is_object:
        for signal in SIGNALS:
            if signal not in pin_map:
                errors.append(f"pin_map is missing signal {signal!r}")
        for key in pin_map:
            if key not in SIGNALS:
                errors.append(f"pin_map has unknown signal key {key!r}")

    seen_j3_pins: dict[int, str] = {}
    for signal in SIGNALS:
        if signal not in pin_map:
            continue
        entry = pin_map.get(signal)
        if not isinstance(entry, dict):
            errors.append(f"pin_map.{signal} must be an object")
            continue
        for key in entry:
            if key not in PIN_MAP_FIELDS:
                errors.append(f"pin_map.{signal} has unknown field {key!r}")
        for key in ("observed_net", "schematic_reference", "port_pin"):
            _optional_text(errors, entry, key, f"pin_map.{signal}")
        expected_carrier = _expected_carrier(signal)
        carrier = entry.get("carrier")
        if carrier is not None and carrier != expected_carrier:
            errors.append(f"pin_map.{signal}.carrier must be {expected_carrier!r} or null")
        if "j3_pin" not in entry:
            errors.append(f"pin_map.{signal}.j3_pin must be an integer 1..20 or null")
        j3_pin = entry.get("j3_pin")
        if signal == "OBC_EXP_INT" and j3_pin is not None:
            errors.append("pin_map.OBC_EXP_INT.j3_pin must be null (not routed on J3)")
        if j3_pin is not None and (
            not isinstance(j3_pin, int) or isinstance(j3_pin, bool) or not 1 <= j3_pin <= 20
        ):
            errors.append(f"pin_map.{signal}.j3_pin must be an integer 1..20 or null")
        elif j3_pin is not None:
            expected_pin = J3_PINS.get(signal)
            if expected_pin is not None and j3_pin != expected_pin:
                errors.append(
                    f"pin_map.{signal}.j3_pin must be {expected_pin} (confirmed J3 pin)"
                )
            if j3_pin in seen_j3_pins:
                errors.append(
                    f"pin_map.{signal}.j3_pin {j3_pin} duplicates "
                    f"pin_map.{seen_j3_pins[j3_pin]}.j3_pin"
                )
            else:
                seen_j3_pins[j3_pin] = signal
        if j3_pin is None:
            if not _is_nonempty(entry.get("j3_pin_note")):
                errors.append(
                    f"pin_map.{signal}.j3_pin_note is required when j3_pin is null"
                )
        else:
            note = entry.get("j3_pin_note")
            if note is not None and not _is_nonempty(note):
                errors.append(
                    f"pin_map.{signal}.j3_pin_note must be a non-empty string or null"
                )

    cases = document.get("cases")
    if not isinstance(cases, list):
        return errors + ["cases must be an array"]
    expected_ids = [case_id for case_id, _ in CASES]
    actual_ids: list[str | None] = []
    for index, case in enumerate(cases):
        if not isinstance(case, dict):
            actual_ids.append(None)
            continue
        case_id = case.get("id")
        if not isinstance(case_id, str):
            errors.append(f"cases[{index}].id must be a string")
            actual_ids.append(None)
            continue
        actual_ids.append(case_id)
    counts = Counter(actual_ids)
    for case_id in expected_ids:
        if counts[case_id] != 1:
            errors.append(f"cases must contain exactly one {case_id!r} entry")
    for unknown in sorted(set(actual_ids) - set(expected_ids), key=str):
        if unknown is not None:
            errors.append(f"unknown case id: {unknown!r}")

    root: Path | None = None
    if evidence_root is not None:
        try:
            root = evidence_root.resolve()
        except (OSError, ValueError):
            errors.append("evidence_root could not be resolved")
    for index, case in enumerate(cases):
        path = f"cases[{index}]"
        if not isinstance(case, dict):
            errors.append(f"{path} must be an object")
            continue
        for key in case:
            if key not in CASE_FIELDS:
                errors.append(f"{path} has unknown field {key!r}")
        for key in ("title", "observed", "blocker"):
            _optional_text(errors, case, key, path)
        status = case.get("status")
        if not isinstance(status, str) or status not in STATUSES:
            errors.append(f"{path}.status must be one of {sorted(STATUSES)}")
        if status == "PASS" and not _is_nonempty(case.get("observed")):
            errors.append(f"{path}.observed is required for PASS")
        if status == "FAIL" and not _is_nonempty(case.get("observed")):
            errors.append(f"{path}.observed is required for FAIL")
        if status == "BLOCKED" and not _is_nonempty(case.get("blocker")):
            errors.append(f"{path}.blocker is required for BLOCKED")
        evidence = case.get("evidence")
        if not isinstance(evidence, list):
            errors.append(f"{path}.evidence must be an array")
            continue
        if status in ("PASS", "FAIL") and not evidence:
            errors.append(f"{path}.evidence must contain an artifact for {status}")
        for evidence_index, artifact in enumerate(evidence):
            artifact_path = f"{path}.evidence[{evidence_index}]"
            if not isinstance(artifact, dict):
                errors.append(f"{artifact_path} must be an object")
                continue
            for key in artifact:
                if key not in EVIDENCE_FIELDS:
                    errors.append(f"{artifact_path} has unknown field {key!r}")
            for key in ("path", "sha256", "captured_at", "description"):
                _required_text(errors, artifact, key, artifact_path)
            digest = artifact.get("sha256")
            if isinstance(digest, str) and not HEX64.fullmatch(digest):
                errors.append(f"{artifact_path}.sha256 must be lowercase SHA-256")
            if not _valid_timestamp(artifact.get("captured_at")):
                errors.append(f"{artifact_path}.captured_at must include a timezone")
            relative = artifact.get("path")
            if _is_nonempty(relative):
                if _path_has_unsafe_chars(relative):
                    errors.append(
                        f"{artifact_path}.path must not contain NUL or surrogate characters"
                    )
                elif Path(relative).is_absolute():
                    errors.append(
                        f"{artifact_path}.path must be relative to the evidence root"
                    )
                elif root is not None:
                    try:
                        candidate = (root / relative).resolve()
                    except (OSError, ValueError):
                        errors.append(f"{artifact_path}.path could not be resolved")
                        continue
                    try:
                        candidate.relative_to(root)
                    except ValueError:
                        errors.append(f"{artifact_path}.path escapes the evidence root")
                        continue
                    try:
                        is_file = candidate.is_file()
                    except (OSError, ValueError):
                        errors.append(f"{artifact_path}.path could not be inspected")
                        continue
                    if not is_file:
                        errors.append(f"{artifact_path}.path does not exist: {relative}")
                    elif isinstance(digest, str) and HEX64.fullmatch(digest):
                        try:
                            actual = _sha256(candidate)
                        except (OSError, ValueError):
                            errors.append(f"{artifact_path}.path could not be read")
                            continue
                        if actual != digest:
                            errors.append(
                                f"{artifact_path}.sha256 mismatch: expected {digest}, got {actual}"
                            )
    return errors


def completion_errors(
    document: dict[str, Any], evidence_verified: bool = False
) -> list[str]:
    """Return unmet qualification requirements, separate from JSON validity.

    ``evidence_verified`` must be True only after ``validate_document()`` has
    checked every referenced artifact against an explicit evidence root. When
    it is False (the default) completion is fail-closed: structural validity
    alone can never report COMPLETE.
    """
    errors: list[str] = []
    if not evidence_verified:
        errors.append(
            "evidence artifacts have not been verified (--evidence-root required)"
        )
    _required_text(errors, document, "operator", "document")
    if not _valid_timestamp(document.get("started_at")):
        errors.append("document.started_at is required for completion")

    firmware_value = document.get("firmware")
    firmware: dict[str, Any] = firmware_value if isinstance(firmware_value, dict) else {}
    hardware_value = document.get("hardware")
    hardware: dict[str, Any] = hardware_value if isinstance(hardware_value, dict) else {}
    commit = firmware.get("commit")
    image_hash = firmware.get("image_sha256")
    if not isinstance(commit, str) or not HEX40.fullmatch(commit):
        errors.append("firmware.commit must identify the exact tested source")
    if firmware.get("dirty") is not False:
        errors.append("firmware.dirty must be false for a qualification run")
    if not isinstance(image_hash, str) or not HEX64.fullmatch(image_hash):
        errors.append("firmware.image_sha256 must identify the flashed image")
    for key in HARDWARE_FIELDS:
        _required_text(errors, hardware, key, "hardware")

    pin_map_value = document.get("pin_map")
    pin_map: dict[str, Any] = pin_map_value if isinstance(pin_map_value, dict) else {}
    seen_completion_pins: dict[int, str] = {}
    for signal in SIGNALS:
        entry_value = pin_map.get(signal)
        entry: dict[str, Any] = entry_value if isinstance(entry_value, dict) else {}
        _required_text(errors, entry, "observed_net", f"pin_map.{signal}")
        _required_text(errors, entry, "schematic_reference", f"pin_map.{signal}")
        _required_text(errors, entry, "port_pin", f"pin_map.{signal}")
        expected_carrier = _expected_carrier(signal)
        if entry.get("carrier") != expected_carrier:
            errors.append(
                f"pin_map.{signal}.carrier must be {expected_carrier!r} for completion"
            )
        j3_pin = entry.get("j3_pin")
        if signal == "OBC_EXP_INT" and j3_pin is not None:
            errors.append("pin_map.OBC_EXP_INT.j3_pin must be null (not routed on J3)")
        valid_pin = (
            isinstance(j3_pin, int)
            and not isinstance(j3_pin, bool)
            and 1 <= j3_pin <= 20
        )
        if signal in J3_PINS_REQUIRED_FOR_COMPLETION and not valid_pin:
            errors.append(f"pin_map.{signal}.j3_pin is required for completion")
        if valid_pin:
            expected_pin = J3_PINS.get(signal)
            if expected_pin is not None and j3_pin != expected_pin:
                errors.append(
                    f"pin_map.{signal}.j3_pin must be {expected_pin} for completion"
                )
            if j3_pin in seen_completion_pins:
                errors.append(
                    f"pin_map.{signal}.j3_pin {j3_pin} duplicates "
                    f"pin_map.{seen_completion_pins[j3_pin]}.j3_pin"
                )
            else:
                seen_completion_pins[j3_pin] = signal
        if j3_pin is None and not _is_nonempty(entry.get("j3_pin_note")):
            errors.append(
                f"pin_map.{signal}.j3_pin_note is required when j3_pin is null"
            )

    cases_value = document.get("cases")
    cases: list[Any] = cases_value if isinstance(cases_value, list) else []
    by_id: dict[str, dict[str, Any]] = {}
    for case in cases:
        if isinstance(case, dict) and isinstance(case.get("id"), str):
            by_id[case["id"]] = case
    for case_id, _ in CASES:
        case = by_id.get(case_id)
        if not isinstance(case, dict) or case.get("status") != "PASS":
            actual = case.get("status") if isinstance(case, dict) else "MISSING"
            errors.append(f"case {case_id} is {actual}, not PASS")
    return errors


def status_counts(document: dict[str, Any]) -> Counter[str]:
    cases = document.get("cases", []) if isinstance(document, dict) else []
    if not isinstance(cases, list):
        return Counter()
    counts: Counter[str] = Counter()
    for case in cases:
        if isinstance(case, dict):
            status = case.get("status", "MISSING")
            counts[status if isinstance(status, str) else "INVALID"] += 1
    return counts


def render_markdown(
    document: dict[str, Any], evidence_verified: bool = False
) -> str:
    counts = status_counts(document)
    missing = completion_errors(document, evidence_verified=evidence_verified)
    complete = not missing
    lines = [
        "# Radio GPIO HIL evidence — issue #54",
        "",
        f"Qualification: {'COMPLETE' if complete else 'NOT COMPLETE'}",
        "",
        "This report renders an operator-supplied record. It is not independent",
        "proof of target execution and must be reviewed with the hashed artifacts.",
        "",
        f"Operator: {document.get('operator') or 'not recorded'}",
        f"Started: {document.get('started_at') or 'not recorded'}",
        "",
        "## Result counts",
        "",
    ]
    for status in ("PASS", "FAIL", "BLOCKED", "NOT_RUN"):
        lines.append(f"- {status}: {counts[status]}")
    lines.extend(["", "## Cases", "", "| Case | Status | Observed / blocker | Evidence |", "|---|---|---|---|"])
    cases = document.get("cases", [])
    for case in cases:
        if not isinstance(case, dict):
            continue
        detail = case.get("observed") or case.get("blocker") or "—"
        detail = str(detail).replace("|", "\\|").replace("\n", " ")
        evidence = case.get("evidence") if isinstance(case.get("evidence"), list) else []
        artifacts = ", ".join(
            str(item.get("path", "invalid")) for item in evidence if isinstance(item, dict)
        )
        lines.append(
            f"| {case.get('id', 'invalid')} | {case.get('status', 'MISSING')} | {detail} | {artifacts or '—'} |"
        )
    if not complete:
        lines.extend(["", "## Outstanding completion requirements", ""])
        lines.extend(f"- {error}" for error in missing)
    lines.append("")
    return "\n".join(lines)


def _load(path: Path) -> Any:
    try:
        with path.open("r", encoding="utf-8") as stream:
            return json.load(stream)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise ValueError(_safe_text(exc)) from exc


def _check(args: argparse.Namespace) -> int:
    if args.require_complete and args.evidence_root is None:
        print(
            "--require-complete requires --evidence-root so artifacts are verified",
            file=sys.stderr,
        )
        return 1
    try:
        document = _load(args.evidence)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        print(f"INVALID: {_safe_text(exc)}", file=sys.stderr)
        return 1
    errors = validate_document(document, args.evidence_root)
    if errors:
        print("INVALID evidence record:", file=sys.stderr)
        for error in errors:
            print(f"- {_safe_text(error)}", file=sys.stderr)
        return 1
    evidence_verified = args.evidence_root is not None
    missing = completion_errors(document, evidence_verified=evidence_verified)
    counts = status_counts(document)
    print(
        "VALID evidence record; qualification "
        + ("COMPLETE" if not missing else "NOT COMPLETE")
        + f"; PASS={counts['PASS']} FAIL={counts['FAIL']} "
        + f"BLOCKED={counts['BLOCKED']} NOT_RUN={counts['NOT_RUN']}"
    )
    if args.require_complete and missing:
        for error in missing:
            print(f"INCOMPLETE: {_safe_text(error)}", file=sys.stderr)
        return 2
    if args.command == "render":
        output = render_markdown(document, evidence_verified=evidence_verified)
        if args.output:
            args.output.write_text(output, encoding="utf-8")
        else:
            print(output, end="")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    init_parser = subparsers.add_parser("init", help="write a new all-NOT_RUN template")
    init_parser.add_argument("output", type=Path)
    for name in ("check", "render"):
        command = subparsers.add_parser(name, help=f"{name} an evidence record")
        command.add_argument("evidence", type=Path)
        command.add_argument("--evidence-root", type=Path)
        command.add_argument("--require-complete", action="store_true")
        if name == "render":
            command.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if args.command == "init":
        if args.output.exists():
            print(f"refusing to overwrite {args.output}", file=sys.stderr)
            return 1
        args.output.write_text(json.dumps(template(), indent=2) + "\n", encoding="utf-8")
        print(f"wrote {args.output}; all cases are NOT_RUN")
        return 0
    return _check(args)


if __name__ == "__main__":
    raise SystemExit(main())
