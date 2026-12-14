"""Unit tests for the evidence validator, using synthetic fixtures only."""

from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from tools import radio_gpio_hil as hil


class RadioGPIOEvidenceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.document = hil.template()

    def _complete_synthetic_record(self, root: Path) -> dict:
        document = copy.deepcopy(self.document)
        artifact = root / "synthetic-fixture.log"
        payload = b"synthetic validator fixture; not a HIL result\n"
        artifact.write_bytes(payload)
        digest = hashlib.sha256(payload).hexdigest()
        document.update({"operator": "unit-test fixture", "started_at": "2026-12-13T00:00:00Z"})
        document["firmware"] = {
            "commit": "a" * 40,
            "dirty": False,
            "image_sha256": "1" * 64,
        }
        document["hardware"] = {
            "obc_board_revision": "synthetic-OBC",
            "comms_board_revision": "synthetic-COMMS",
            "y_minus_board_revision": "synthetic-Yminus",
            "schematic_document": "synthetic OBC schematic",
            "schematic_revision": "synthetic OBC rev",
            "comms_schematic_document": "synthetic COMMS schematic",
            "comms_schematic_revision": "synthetic COMMS rev",
            "expander_schematic_document": "synthetic expander schematic",
            "expander_schematic_revision": "synthetic expander rev",
            "expander_bit_map_document": "synthetic expander bit map",
            "obc_expander_address": "0x20 (synthetic)",
            "obc_exp_int_pullup_document": "synthetic INT pull-up note",
            "obc_exp_int_exti_edge": "rising (synthetic)",
            "j6_harness_document": "synthetic OBC J6 / COMMS J3 harness",
            "j6_harness_revision": "synthetic harness rev",
            "deploy_fixture_procedure": "synthetic passive fixture procedure",
            "setup_description": "validator fixture only; no hardware",
        }
        # Synthetic J3 pins 16/17/18 are placeholders, not a hardware mapping.
        synthetic_pins = {
            "RESET_RADIO": 16,
            "DEPLOY_CONFIRM": 17,
            "LORA_DIO3": 18,
        }
        for signal in hil.SIGNALS:
            pin = synthetic_pins.get(signal, hil.J3_PINS.get(signal))
            document["pin_map"][signal] = {
                "observed_net": "synthetic net",
                "schematic_reference": "synthetic ref",
                "carrier": hil._expected_carrier(signal),
                "port_pin": "synthetic port pin",
                "j3_pin": pin,
                "j3_pin_note": None if pin is not None else "synthetic pending ICD",
            }
        for case in document["cases"]:
            case.update(
                {
                    "status": "PASS",
                    "observed": "synthetic validator input; not an executed test",
                    "evidence": [
                        {
                            "path": artifact.name,
                            "sha256": digest,
                            "captured_at": "2026-12-13T00:00:00Z",
                            "description": "synthetic fixture",
                        }
                    ],
                }
            )
        return document

    def test_template_is_valid_but_not_qualification(self) -> None:
        self.assertEqual(hil.validate_document(self.document), [])
        self.assertTrue(hil.completion_errors(self.document))
        self.assertEqual(hil.status_counts(self.document)["NOT_RUN"], len(hil.CASES))
        self.assertIn("Qualification: NOT COMPLETE", hil.render_markdown(self.document))

    def test_checked_in_template_matches_generator(self) -> None:
        template_path = (
            Path(__file__).resolve().parents[1]
            / "docs"
            / "qual"
            / "radio-gpio-hil-evidence.template.json"
        )
        self.assertEqual(json.loads(template_path.read_text(encoding="utf-8")), hil.template())

    def test_template_validates_and_carries_j3_notes(self) -> None:
        self.assertEqual(hil.validate_document(self.document), [])
        pin_map = self.document["pin_map"]
        self.assertEqual(pin_map["CS_TTC"]["j3_pin"], 14)
        self.assertEqual(pin_map["LORA_BUSY"]["j3_pin"], 13)
        self.assertEqual(pin_map["LORA_DIO1"]["j3_pin"], 15)
        for signal in ("RESET_RADIO", "DEPLOY_CONFIRM", "LORA_DIO3", "OBC_EXP_INT"):
            self.assertIsNone(pin_map[signal]["j3_pin"])
            self.assertTrue(pin_map[signal]["j3_pin_note"].strip())
        self.assertIn("J3 pin 4", pin_map["RESET_RADIO"]["j3_pin_note"])
        self.assertIn("unconnected", pin_map["RESET_RADIO"]["j3_pin_note"])
        self.assertIn("fused", pin_map["DEPLOY_CONFIRM"]["j3_pin_note"])
        self.assertIn("not routed on J3", pin_map["OBC_EXP_INT"]["j3_pin_note"])

    def test_complete_record_accepts_matching_evidence_digest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            document = self._complete_synthetic_record(root)
            self.assertEqual(hil.validate_document(document, root), [])
            self.assertTrue(
                any(
                    "evidence artifacts have not been verified" in error
                    for error in hil.completion_errors(document)
                )
            )
            self.assertIn("Qualification: NOT COMPLETE", hil.render_markdown(document))
            self.assertEqual(hil.completion_errors(document, evidence_verified=True), [])
            self.assertIn(
                "Qualification: COMPLETE",
                hil.render_markdown(document, evidence_verified=True),
            )

    def test_completion_requires_reset_radio_deploy_confirm_and_lora_dio3_j3_pins(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for signal in ("RESET_RADIO", "DEPLOY_CONFIRM", "LORA_DIO3"):
                document = self._complete_synthetic_record(root)
                self.assertEqual(
                    hil.completion_errors(document, evidence_verified=True), []
                )
                document["pin_map"][signal]["j3_pin"] = None
                document["pin_map"][signal]["j3_pin_note"] = "pending released ICD"
                self.assertEqual(hil.validate_document(document, root), [])
                errors = hil.completion_errors(document, evidence_verified=True)
                self.assertTrue(
                    any(f"pin_map.{signal}.j3_pin is required" in error for error in errors)
                )

    def test_null_lora_dio3_j3_pin_blocks_completion(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            document = self._complete_synthetic_record(root)
            document["pin_map"]["LORA_DIO3"]["j3_pin"] = None
            document["pin_map"]["LORA_DIO3"]["j3_pin_note"] = "pending released ICD"
            self.assertEqual(hil.validate_document(document, root), [])
            errors = hil.completion_errors(document, evidence_verified=True)
            self.assertTrue(
                any(
                    "pin_map.LORA_DIO3.j3_pin is required" in error
                    for error in errors
                )
            )

    def test_wrong_confirmed_j3_pin_fails_validation(self) -> None:
        for signal, expected in hil.J3_PINS.items():
            document = copy.deepcopy(self.document)
            document["pin_map"][signal]["j3_pin"] = 2
            errors = hil.validate_document(document)
            self.assertTrue(
                any(f"pin_map.{signal}.j3_pin must be {expected}" in error for error in errors)
            )

    def test_duplicate_j3_pins_are_rejected(self) -> None:
        self.document["pin_map"]["RESET_RADIO"]["j3_pin"] = 14
        errors = hil.validate_document(self.document)
        self.assertTrue(any("duplicates" in error for error in errors))

    def test_unknown_pin_map_signal_key_is_rejected(self) -> None:
        self.document["pin_map"]["EXTRA_SIGNAL"] = copy.deepcopy(
            self.document["pin_map"]["CS_TTC"]
        )
        errors = hil.validate_document(self.document)
        self.assertTrue(any("unknown signal key" in error for error in errors))

    def test_missing_pin_map_signal_is_rejected(self) -> None:
        del self.document["pin_map"]["LORA_DIO3"]
        errors = hil.validate_document(self.document)
        self.assertTrue(any("missing signal 'LORA_DIO3'" in error for error in errors))

    def test_unknown_pin_map_field_is_rejected(self) -> None:
        self.document["pin_map"]["CS_TTC"]["unexpected_field"] = "x"
        errors = hil.validate_document(self.document)
        self.assertTrue(any("unknown field" in error for error in errors))

    def test_bad_carrier_is_rejected(self) -> None:
        self.document["pin_map"]["LORA_DIO1"]["carrier"] = "STM32 PB0/EXTI0"
        errors = hil.validate_document(self.document)
        self.assertTrue(any("carrier must be 'expander'" in error for error in errors))
        self.document["pin_map"]["LORA_DIO1"]["carrier"] = "expander"
        self.document["pin_map"]["OBC_EXP_INT"]["carrier"] = "expander"
        errors = hil.validate_document(self.document)
        self.assertTrue(any("carrier must be 'MCU'" in error for error in errors))

    def test_null_j3_pin_without_note_is_rejected(self) -> None:
        for note in (None, "", "   "):
            document = copy.deepcopy(self.document)
            document["pin_map"]["DEPLOY_CONFIRM"]["j3_pin_note"] = note
            errors = hil.validate_document(document)
            self.assertTrue(any("j3_pin_note is required" in error for error in errors))

    def test_completion_requires_y_minus_revision_and_exti_edge(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for key in ("y_minus_board_revision", "obc_exp_int_exti_edge"):
                document = self._complete_synthetic_record(root)
                document["hardware"][key] = None
                errors = hil.completion_errors(document)
                self.assertTrue(any(key in error for error in errors))

    def test_pass_without_evidence_is_rejected(self) -> None:
        self.document["cases"][1]["status"] = "PASS"
        self.document["cases"][1]["observed"] = "claimed without artifact"
        errors = hil.validate_document(self.document)
        self.assertTrue(any("evidence must contain" in error for error in errors))

    def test_fail_requires_observed_result(self) -> None:
        self.document["cases"][1]["status"] = "FAIL"
        self.document["cases"][1]["evidence"] = [
            {
                "path": "failure.log",
                "sha256": "2" * 64,
                "captured_at": "2026-12-13T00:00:00Z",
                "description": "expected failure record",
            }
        ]
        errors = hil.validate_document(self.document)
        self.assertTrue(any("observed is required for FAIL" in error for error in errors))

    def test_duplicate_case_is_rejected(self) -> None:
        self.document["cases"][1]["id"] = self.document["cases"][0]["id"]
        errors = hil.validate_document(self.document)
        self.assertTrue(any("exactly one" in error for error in errors))

    def test_unhashable_case_id_is_rejected_without_raising(self) -> None:
        self.document["cases"][1]["id"] = ["cold_boot"]
        errors = hil.validate_document(self.document)
        self.assertTrue(any("id must be a string" in error for error in errors))
        self.assertTrue(any("exactly one 'cold_boot'" in error for error in errors))

    def test_evidence_digest_mismatch_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            document = self._complete_synthetic_record(root)
            document["cases"][0]["evidence"][0]["sha256"] = "0" * 64
            errors = hil.validate_document(document, root)
            self.assertTrue(any("sha256 mismatch" in error for error in errors))

    def test_evidence_path_cannot_escape_root(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            document = self._complete_synthetic_record(root)
            document["cases"][0]["evidence"][0]["path"] = "../outside.log"
            errors = hil.validate_document(document, root)
            self.assertTrue(any("escapes the evidence root" in error for error in errors))

    def test_absolute_artifact_path_is_rejected_even_inside_root(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            document = self._complete_synthetic_record(root)
            document["cases"][0]["evidence"][0]["path"] = str(
                root / "synthetic-fixture.log"
            )
            errors = hil.validate_document(document, root)
            self.assertTrue(any("path must be relative" in error for error in errors))

    def test_completion_requires_comms_harness_and_fixture_procedure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            document = self._complete_synthetic_record(root)
            document["hardware"]["comms_schematic_document"] = None
            document["hardware"]["j6_harness_document"] = None
            document["hardware"]["deploy_fixture_procedure"] = None
            errors = hil.completion_errors(document)
            self.assertTrue(any("comms_schematic_document" in error for error in errors))
            self.assertTrue(any("j6_harness_document" in error for error in errors))
            self.assertTrue(any("deploy_fixture_procedure" in error for error in errors))

    def test_j3_pin_outside_connector_is_rejected(self) -> None:
        self.document["pin_map"]["CS_TTC"]["j3_pin"] = 21
        errors = hil.validate_document(self.document)
        self.assertTrue(any("j3_pin" in error for error in errors))

    def test_completion_requires_expander_identity_and_bit_map(self) -> None:
        self.document["hardware"]["obc_expander_address"] = None
        self.document["hardware"]["expander_bit_map_document"] = None
        self.document["pin_map"]["DEPLOY_CONFIRM"]["port_pin"] = None
        errors = hil.completion_errors(self.document)
        self.assertTrue(any("obc_expander_address" in error for error in errors))
        self.assertTrue(any("expander_bit_map_document" in error for error in errors))
        self.assertTrue(any("DEPLOY_CONFIRM.port_pin" in error for error in errors))

    def test_cli_distinguishes_valid_template_from_complete(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "evidence.json"
            path.write_text(json.dumps(self.document), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(hil.main(["check", str(path)]), 0)
            self.assertIn("qualification NOT COMPLETE", stdout.getvalue())
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
                io.StringIO()
            ):
                self.assertEqual(
                    hil.main(
                        [
                            "check",
                            str(path),
                            "--evidence-root",
                            str(root),
                            "--require-complete",
                        ]
                    ),
                    2,
                )

    def test_cli_without_evidence_root_never_reports_complete(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            document = self._complete_synthetic_record(root)
            (root / "synthetic-fixture.log").unlink()
            path = root / "evidence.json"
            path.write_text(json.dumps(document), encoding="utf-8")

            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(hil.main(["check", str(path)]), 0)
            self.assertIn("qualification NOT COMPLETE", stdout.getvalue())
            self.assertNotIn("qualification COMPLETE", stdout.getvalue())

            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(hil.main(["render", str(path)]), 0)
            self.assertIn("Qualification: NOT COMPLETE", stdout.getvalue())
            self.assertNotIn("Qualification: COMPLETE", stdout.getvalue())

            output_path = root / "report.md"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(
                    hil.main(["render", str(path), "--output", str(output_path)]),
                    0,
                )
            report = output_path.read_text(encoding="utf-8")
            self.assertIn("Qualification: NOT COMPLETE", report)
            self.assertNotIn("Qualification: COMPLETE", report)
            self.assertIn("evidence artifacts have not been verified", report)

    def test_cli_with_evidence_root_reports_complete_with_valid_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            document = self._complete_synthetic_record(root)
            path = root / "evidence.json"
            path.write_text(json.dumps(document), encoding="utf-8")

            for command in ("check", "render"):
                with contextlib.redirect_stdout(io.StringIO()) as stdout:
                    self.assertEqual(
                        hil.main(
                            [command, str(path), "--evidence-root", str(root)]
                        ),
                        0,
                    )
                output = stdout.getvalue()
                self.assertIn("qualification COMPLETE", output)
                self.assertNotIn("NOT COMPLETE", output)
                self.assertNotIn("Qualification: NOT COMPLETE", output)

            output_path = root / "report.md"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(
                    hil.main(
                        [
                            "render",
                            str(path),
                            "--evidence-root",
                            str(root),
                            "--output",
                            str(output_path),
                        ]
                    ),
                    0,
                )
            report = output_path.read_text(encoding="utf-8")
            self.assertIn("Qualification: COMPLETE", report)
            self.assertNotIn("NOT COMPLETE", report)

    def test_cli_with_evidence_root_rejects_missing_or_mismatched_artifact(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            document = self._complete_synthetic_record(root)
            artifact = root / "synthetic-fixture.log"
            original_digest = document["cases"][0]["evidence"][0]["sha256"]
            path = root / "evidence.json"

            document["cases"][0]["evidence"][0]["sha256"] = "0" * 64
            path.write_text(json.dumps(document), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as stdout, (
                contextlib.redirect_stderr(io.StringIO())
            ) as stderr:
                self.assertEqual(
                    hil.main(["check", str(path), "--evidence-root", str(root)]),
                    1,
                )
            self.assertIn("sha256 mismatch", stderr.getvalue())
            self.assertNotIn("qualification COMPLETE", stdout.getvalue())

            document["cases"][0]["evidence"][0]["sha256"] = original_digest
            path.write_text(json.dumps(document), encoding="utf-8")
            artifact.unlink()
            with contextlib.redirect_stdout(io.StringIO()) as stdout, (
                contextlib.redirect_stderr(io.StringIO())
            ) as stderr:
                self.assertEqual(
                    hil.main(["render", str(path), "--evidence-root", str(root)]),
                    1,
                )
            self.assertIn("does not exist", stderr.getvalue())
            self.assertNotIn("Qualification: COMPLETE", stdout.getvalue())

    def test_unknown_hardware_and_firmware_fields_are_rejected(self) -> None:
        self.document["hardware"]["unexpected_field"] = "x"
        self.document["firmware"]["unexpected_field"] = "x"
        errors = hil.validate_document(self.document)
        self.assertTrue(
            any(
                "hardware has unknown field 'unexpected_field'" in error
                for error in errors
            )
        )
        self.assertTrue(
            any(
                "firmware has unknown field 'unexpected_field'" in error
                for error in errors
            )
        )

    def test_wrong_field_types_are_rejected_without_raising(self) -> None:
        self.document["operator"] = True
        self.document["notes"] = ["not", "a", "string"]
        self.document["hardware"]["obc_board_revision"] = 123
        self.document["hardware"]["y_minus_board_revision"] = False
        self.document["pin_map"]["CS_TTC"]["observed_net"] = {"net": 1}
        self.document["cases"][0]["status"] = ["PASS"]
        errors = hil.validate_document(self.document)
        self.assertTrue(
            any("document.operator must be a string or null" in error for error in errors)
        )
        self.assertTrue(
            any("document.notes must be a string or null" in error for error in errors)
        )
        self.assertTrue(
            any(
                "hardware.obc_board_revision must be a string or null" in error
                for error in errors
            )
        )
        self.assertTrue(
            any(
                "hardware.y_minus_board_revision must be a string or null" in error
                for error in errors
            )
        )
        self.assertTrue(
            any(
                "pin_map.CS_TTC.observed_net must be a string or null" in error
                for error in errors
            )
        )
        self.assertTrue(
            any("cases[0].status must be one of" in error for error in errors)
        )

    def test_cli_invalid_utf8_reports_invalid_without_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "evidence.json"
            path.write_bytes(b"\xff\xfeinvalid utf-8\n")
            for command in ("check", "render"):
                with contextlib.redirect_stdout(io.StringIO()) as stdout, (
                    contextlib.redirect_stderr(io.StringIO())
                ) as stderr:
                    self.assertEqual(hil.main([command, str(path)]), 1)
                self.assertEqual(stdout.getvalue(), "")
                self.assertIn("INVALID:", stderr.getvalue())
                self.assertNotIn("Traceback", stderr.getvalue())

    def test_cli_require_complete_requires_evidence_root(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            document = self._complete_synthetic_record(root)
            path = root / "evidence.json"
            path.write_text(json.dumps(document), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as stdout, (
                contextlib.redirect_stderr(io.StringIO())
            ) as stderr:
                self.assertEqual(
                    hil.main(["check", str(path), "--require-complete"]), 1
                )
            self.assertNotIn("qualification COMPLETE", stdout.getvalue())
            self.assertIn("--evidence-root", stderr.getvalue())
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(
                    hil.main(
                        [
                            "check",
                            str(path),
                            "--evidence-root",
                            str(root),
                            "--require-complete",
                        ]
                    ),
                    0,
                )
            self.assertIn("qualification COMPLETE", stdout.getvalue())

    def test_cli_init_refuses_to_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "evidence.json"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(hil.main(["init", str(path)]), 0)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(hil.main(["init", str(path)]), 1)

    def test_obc_exp_int_template_keeps_null_j3_pin_with_note(self) -> None:
        entry = self.document["pin_map"]["OBC_EXP_INT"]
        self.assertIsNone(entry["j3_pin"])
        self.assertTrue(entry["j3_pin_note"].strip())
        self.assertIn("not routed on J3", entry["j3_pin_note"])

    def test_obc_exp_int_non_null_j3_pin_fails_validation(self) -> None:
        self.document["pin_map"]["OBC_EXP_INT"]["j3_pin"] = 12
        self.document["pin_map"]["OBC_EXP_INT"]["j3_pin_note"] = "not routed on J3"
        errors = hil.validate_document(self.document)
        self.assertTrue(
            any(
                "pin_map.OBC_EXP_INT.j3_pin must be null (not routed on J3)" in error
                for error in errors
            )
        )

    def test_obc_exp_int_non_null_j3_pin_blocks_completion(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            document = self._complete_synthetic_record(root)
            document["pin_map"]["OBC_EXP_INT"]["j3_pin"] = 12
            document["pin_map"]["OBC_EXP_INT"]["j3_pin_note"] = "not routed on J3"
            self.assertTrue(
                any(
                    "pin_map.OBC_EXP_INT.j3_pin must be null (not routed on J3)" in error
                    for error in hil.validate_document(document, root)
                )
            )
            self.assertTrue(
                any(
                    "pin_map.OBC_EXP_INT.j3_pin must be null (not routed on J3)" in error
                    for error in hil.completion_errors(document, evidence_verified=True)
                )
            )

    def test_artifact_path_with_nul_or_surrogate_is_rejected_without_raising(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for bad in ("bad\x00.txt", "bad\ud800.txt", "bad\udfff.txt"):
                with self.subTest(path=repr(bad)):
                    document = self._complete_synthetic_record(root)
                    document["cases"][0]["evidence"][0]["path"] = bad
                    errors = hil.validate_document(document, root)
                    self.assertTrue(
                        any(
                            "must not contain NUL or surrogate characters" in error
                            for error in errors
                        )
                    )

    def test_cli_rejects_nul_and_surrogate_artifact_paths_without_traceback(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for index, bad in enumerate(("bad\x00.txt", "bad\ud800.txt")):
                document = self._complete_synthetic_record(root)
                document["cases"][0]["evidence"][0]["path"] = bad
                path = root / f"evidence-{index}.json"
                path.write_text(json.dumps(document), encoding="utf-8")
                for command in ("check", "render"):
                    with self.subTest(path=repr(bad), command=command):
                        with contextlib.redirect_stdout(io.StringIO()) as stdout, (
                            contextlib.redirect_stderr(io.StringIO())
                        ) as stderr:
                            self.assertEqual(
                                hil.main(
                                    [
                                        command,
                                        str(path),
                                        "--evidence-root",
                                        str(root),
                                    ]
                                ),
                                1,
                            )
                        error_output = stderr.getvalue()
                        self.assertEqual(stdout.getvalue(), "")
                        self.assertIn("INVALID", error_output)
                        self.assertIn("NUL or surrogate", error_output)
                        self.assertNotIn("Traceback", error_output)
                        error_output.encode("ascii")

    def test_cli_path_with_nul_reports_invalid_without_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "bad\x00.json")
            with contextlib.redirect_stdout(io.StringIO()) as stdout, (
                contextlib.redirect_stderr(io.StringIO())
            ) as stderr:
                self.assertEqual(hil.main(["check", path]), 1)
            error_output = stderr.getvalue()
            self.assertEqual(stdout.getvalue(), "")
            self.assertIn("INVALID:", error_output)
            self.assertNotIn("Traceback", error_output)
            error_output.encode("ascii")

    def test_non_integer_schema_version_and_issue_are_rejected(self) -> None:
        for field, value in (
            ("schema_version", 3.0),
            ("issue", 54.0),
            ("schema_version", True),
            ("issue", False),
        ):
            with self.subTest(field=field, value=value):
                document = copy.deepcopy(self.document)
                document[field] = value
                errors = hil.validate_document(document)
                if field == "schema_version":
                    expected = f"schema_version must be the integer {hil.SCHEMA_VERSION}"
                else:
                    expected = "issue must be the integer 54"
                self.assertTrue(
                    any(expected in error for error in errors), errors
                )

    def test_unknown_top_level_field_is_rejected(self) -> None:
        self.document["unexpected_field"] = "x"
        errors = hil.validate_document(self.document)
        self.assertTrue(
            any(
                "document has unknown field 'unexpected_field'" in error
                for error in errors
            )
        )

    def test_unknown_case_field_is_rejected(self) -> None:
        self.document["cases"][0]["unexpected_field"] = "x"
        errors = hil.validate_document(self.document)
        self.assertTrue(
            any(
                "cases[0] has unknown field 'unexpected_field'" in error
                for error in errors
            )
        )

    def test_unknown_evidence_field_is_rejected(self) -> None:
        self.document["cases"][0]["evidence"] = [
            {
                "path": "artifact.log",
                "sha256": "a" * 64,
                "captured_at": "2026-12-13T00:00:00Z",
                "description": "synthetic fixture",
                "unexpected_field": "x",
            }
        ]
        errors = hil.validate_document(self.document)
        self.assertTrue(
            any(
                "cases[0].evidence[0] has unknown field 'unexpected_field'" in error
                for error in errors
            )
        )


if __name__ == "__main__":
    unittest.main()
