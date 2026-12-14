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
            "schematic_document": "synthetic OBC schematic",
            "schematic_revision": "synthetic OBC rev",
            "comms_schematic_document": "synthetic COMMS schematic",
            "comms_schematic_revision": "synthetic COMMS rev",
            "expander_schematic_document": "synthetic expander schematic",
            "expander_schematic_revision": "synthetic expander rev",
            "expander_bit_map_document": "synthetic expander bit map",
            "obc_expander_address": "0x20 (synthetic)",
            "obc_exp_int_pullup_document": "synthetic INT pull-up note",
            "j6_harness_document": "synthetic OBC J6 / COMMS J3 harness",
            "j6_harness_revision": "synthetic harness rev",
            "deploy_fixture_procedure": "synthetic passive fixture procedure",
            "setup_description": "validator fixture only; no hardware",
        }
        for signal in hil.SIGNALS:
            document["pin_map"][signal] = {
                "observed_net": "synthetic net",
                "schematic_reference": "synthetic ref",
                "carrier": "synthetic carrier",
                "port_pin": "synthetic port pin",
                "j3_pin": hil.J3_PINS.get(signal),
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

    def test_complete_record_accepts_matching_evidence_digest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            document = self._complete_synthetic_record(root)
            self.assertEqual(hil.validate_document(document, root), [])
            self.assertEqual(hil.completion_errors(document), [])
            self.assertIn("Qualification: COMPLETE", hil.render_markdown(document))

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
            path = Path(directory) / "evidence.json"
            path.write_text(json.dumps(self.document), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(hil.main(["check", str(path)]), 0)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(hil.main(["check", str(path), "--require-complete"]), 2)

    def test_cli_init_refuses_to_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "evidence.json"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(hil.main(["init", str(path)]), 0)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(hil.main(["init", str(path)]), 1)


if __name__ == "__main__":
    unittest.main()
