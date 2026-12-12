import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from run_qa import CUTOFF, ROOT, audit, iso_date


class StudyQaTest(unittest.TestCase):
    def test_fixture_findings_and_source_records(self):
        findings, participant_count, visit_count = audit(ROOT / "data", CUTOFF)
        self.assertEqual((participant_count, visit_count), (7, 15))
        self.assertEqual(
            [(rule, participant, visit, code, record)
             for rule, participant, visit, code, _, record, _, _ in findings],
            [
                ("OUTSIDE_VISIT_WINDOW", "DEMO-002", "V003", "D14", 4),
                ("DUPLICATE_VISIT", "DEMO-003", "V005", "D14", 6),
                ("DUPLICATE_VISIT", "DEMO-003", "V006", "D14", 7),
                ("MISSING_VISIT", "DEMO-003", "", "D30", 4),
                ("INVALID_VISIT_DATE", "DEMO-004", "V007", "D14", 8),
                ("MISSING_VISIT_DATE", "DEMO-004", "V008", "D30", 9),
                ("AFTER_SNAPSHOT", "DEMO-005", "V010", "D30", 11),
                ("UNKNOWN_VISIT_CODE", "DEMO-006", "V013", "UNSCHEDULED", 14),
                ("INVALID_BASELINE_DATE", "DEMO-007", "", "", 8),
                ("UNKNOWN_PARTICIPANT", "DEMO-999", "V014", "D14", 15),
            ],
        )

    def test_missing_visit_only_after_last_allowed_day(self):
        def missing_on(cutoff):
            findings, _, _ = audit(ROOT / "data", cutoff)
            return [
                row for row in findings
                if row[0] == "MISSING_VISIT" and row[1] == "DEMO-003"
            ]

        self.assertEqual(missing_on("2025-02-19"), [])
        self.assertEqual(len(missing_on("2025-02-20")), 1)

    def test_date_validation_is_strict(self):
        self.assertEqual(iso_date("2024-02-29"), "2024-02-29")
        for invalid in ("2025-02-29", "2025-13-01", "20250203", " 2025-02-03", ""):
            with self.subTest(invalid=invalid):
                self.assertIsNone(iso_date(invalid))

    def test_cli_reproduces_examples_and_can_gate_on_findings(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, str(ROOT / "run_qa.py"), "--output-dir", directory,
                 "--fail-on-findings"],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("10 findings across 7 participants and 15 visits", result.stdout)
            for filename in ("report.md", "exceptions.csv", "schedule.csv"):
                self.assertEqual(
                    (Path(directory) / filename).read_bytes(),
                    (ROOT / "example-output" / filename).read_bytes(),
                )

    def test_valid_empty_exports_write_a_header_only_report(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "participants.csv").write_text("participant_id,baseline_date\n", encoding="utf-8")
            (root / "visits.csv").write_text(
                "visit_id,participant_id,visit_code,visit_date\n", encoding="utf-8"
            )
            result = subprocess.run(
                [sys.executable, str(ROOT / "run_qa.py"), "--data-dir", directory,
                 "--output-dir", str(root / "out"), "--fail-on-findings"],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            for filename in ("exceptions.csv", "schedule.csv"):
                with (root / "out" / filename).open(newline="", encoding="utf-8") as output:
                    reader = csv.DictReader(output)
                    self.assertTrue(reader.fieldnames)
                    self.assertEqual(list(reader), [])

    def test_repeated_primary_identifier_fails_with_source_context(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "participants.csv").write_text(
                "participant_id,baseline_date\nDEMO-001,2025-01-01\nDEMO-001,2025-01-02\n",
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, str(ROOT / "run_qa.py"), "--data-dir", directory,
                 "--output-dir", str(root / "out")],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("participants.csv: repeated participant_id at record 3", result.stderr)
            self.assertFalse((root / "out").exists())


if __name__ == "__main__":
    unittest.main()
