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

SCHEMA_VERSION = 1
CASES = (
    ("pin_map", "Released-schematic and GPIO map confirmation"),
    ("cold_boot", "Cold boot"),
    ("radio_init", "Radio initialization"),
    ("tx", "TX GPIO/BUSY/DIO1 sequence"),
    ("rx_dio1", "RX and DIO1 interrupt"),
    ("radio_reset", "Radio reset pulse and recovery"),
    ("deploy_sampling", "DEPLOY_SENSE sampling in both safe fixture states"),
    ("reset_deploy_interlock", "NRST pulse cannot create a deployment indication"),
)
PINS = ("CS_TTC", "LoRa_Busy", "GPIO_INT", "LoRa_NRST")
STATUSES = {"NOT_RUN", "PASS", "FAIL", "BLOCKED"}
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def template() -> dict[str, Any]:
    """Return a blank record. Missing metadata is intentional until HIL runs."""
    return {
        "schema_version": SCHEMA_VERSION,
        "issue": 54,
        "operator": None,
        "started_at": None,
        "firmware": {"commit": None, "dirty": None, "image_sha256": None},
        "hardware": {
            "obc_board_revision": None,
            "comms_board_revision": None,
            "schematic_document": None,
            "schematic_revision": None,
            "comms_schematic_document": None,
            "comms_schematic_revision": None,
            "j6_harness_document": None,
            "j6_harness_revision": None,
            "deploy_fixture_procedure": None,
            "setup_description": None,
        },
        "pin_map": {
            pin: {"observed_net": None, "schematic_reference": None} for pin in PINS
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
        "notes": None,
    }


def _is_nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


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
    if document.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION}")
    if document.get("issue") != 54:
        errors.append("issue must be 54")

    firmware = document.get("firmware")
    if not isinstance(firmware, dict):
        errors.append("firmware must be an object")
        firmware = {}
    hardware = document.get("hardware")
    if not isinstance(hardware, dict):
        errors.append("hardware must be an object")
        hardware = {}
    pin_map = document.get("pin_map")
    if not isinstance(pin_map, dict):
        errors.append("pin_map must be an object")
        pin_map = {}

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

    for pin in PINS:
        entry = pin_map.get(pin)
        if not isinstance(entry, dict):
            errors.append(f"pin_map.{pin} must be an object")

    cases = document.get("cases")
    if not isinstance(cases, list):
        return errors + ["cases must be an array"]
    expected_ids = [case_id for case_id, _ in CASES]
    actual_ids = [case.get("id") if isinstance(case, dict) else None for case in cases]
    counts = Counter(actual_ids)
    for case_id in expected_ids:
        if counts[case_id] != 1:
            errors.append(f"cases must contain exactly one {case_id!r} entry")
    for unknown in sorted(set(actual_ids) - set(expected_ids), key=str):
        errors.append(f"unknown case id: {unknown!r}")

    root = evidence_root.resolve() if evidence_root is not None else None
    for index, case in enumerate(cases):
        path = f"cases[{index}]"
        if not isinstance(case, dict):
            errors.append(f"{path} must be an object")
            continue
        status = case.get("status")
        if status not in STATUSES:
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
        if status in {"PASS", "FAIL"} and not evidence:
            errors.append(f"{path}.evidence must contain an artifact for {status}")
        for evidence_index, artifact in enumerate(evidence):
            artifact_path = f"{path}.evidence[{evidence_index}]"
            if not isinstance(artifact, dict):
                errors.append(f"{artifact_path} must be an object")
                continue
            for key in ("path", "sha256", "captured_at", "description"):
                _required_text(errors, artifact, key, artifact_path)
            digest = artifact.get("sha256")
            if isinstance(digest, str) and not HEX64.fullmatch(digest):
                errors.append(f"{artifact_path}.sha256 must be lowercase SHA-256")
            if not _valid_timestamp(artifact.get("captured_at")):
                errors.append(f"{artifact_path}.captured_at must include a timezone")
            relative = artifact.get("path")
            if root is not None and _is_nonempty(relative):
                candidate = (root / relative).resolve()
                try:
                    candidate.relative_to(root)
                except ValueError:
                    errors.append(f"{artifact_path}.path escapes the evidence root")
                    continue
                if not candidate.is_file():
                    errors.append(f"{artifact_path}.path does not exist: {relative}")
                elif isinstance(digest, str) and HEX64.fullmatch(digest):
                    actual = _sha256(candidate)
                    if actual != digest:
                        errors.append(
                            f"{artifact_path}.sha256 mismatch: expected {digest}, got {actual}"
                        )
    return errors


def completion_errors(document: dict[str, Any]) -> list[str]:
    """Return unmet qualification requirements, separate from JSON validity."""
    errors: list[str] = []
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
    for key in (
        "obc_board_revision",
        "comms_board_revision",
        "schematic_document",
        "schematic_revision",
        "comms_schematic_document",
        "comms_schematic_revision",
        "j6_harness_document",
        "j6_harness_revision",
        "deploy_fixture_procedure",
        "setup_description",
    ):
        _required_text(errors, hardware, key, "hardware")

    pin_map_value = document.get("pin_map")
    pin_map: dict[str, Any] = pin_map_value if isinstance(pin_map_value, dict) else {}
    for pin in PINS:
        entry_value = pin_map.get(pin)
        entry: dict[str, Any] = entry_value if isinstance(entry_value, dict) else {}
        _required_text(errors, entry, "observed_net", f"pin_map.{pin}")
        _required_text(errors, entry, "schematic_reference", f"pin_map.{pin}")

    cases_value = document.get("cases")
    cases: list[Any] = cases_value if isinstance(cases_value, list) else []
    by_id: dict[Any, dict[str, Any]] = {
        case.get("id"): case for case in cases if isinstance(case, dict)
    }
    for case_id, _ in CASES:
        case = by_id.get(case_id)
        if not isinstance(case, dict) or case.get("status") != "PASS":
            actual = case.get("status") if isinstance(case, dict) else "MISSING"
            errors.append(f"case {case_id} is {actual}, not PASS")
    return errors


def status_counts(document: dict[str, Any]) -> Counter[str]:
    cases = document.get("cases", []) if isinstance(document, dict) else []
    return Counter(
        case.get("status", "MISSING") for case in cases if isinstance(case, dict)
    )


def render_markdown(document: dict[str, Any]) -> str:
    counts = status_counts(document)
    complete = not completion_errors(document)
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
        lines.extend(f"- {error}" for error in completion_errors(document))
    lines.append("")
    return "\n".join(lines)


def _load(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def _check(args: argparse.Namespace) -> int:
    try:
        document = _load(args.evidence)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    errors = validate_document(document, args.evidence_root)
    if errors:
        print("INVALID evidence record:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    missing = completion_errors(document)
    counts = status_counts(document)
    print(
        "VALID evidence record; qualification "
        + ("COMPLETE" if not missing else "NOT COMPLETE")
        + f"; PASS={counts['PASS']} FAIL={counts['FAIL']} "
        + f"BLOCKED={counts['BLOCKED']} NOT_RUN={counts['NOT_RUN']}"
    )
    if args.require_complete and missing:
        for error in missing:
            print(f"INCOMPLETE: {error}", file=sys.stderr)
        return 2
    if args.command == "render":
        output = render_markdown(document)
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
