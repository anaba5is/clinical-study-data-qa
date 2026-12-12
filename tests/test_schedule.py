import tempfile
import unittest
from pathlib import Path

from run_qa import CUTOFF, ROOT, reconcile


class ScheduleTest(unittest.TestCase):
    def snapshot(self, *dates, baseline="2025-01-01", cutoff="2025-01-19"):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "participants.csv").write_text(
                f"participant_id,baseline_date\nA,{baseline}\n", encoding="utf-8"
            )
            (root / "visits.csv").write_text(
                "visit_id,participant_id,visit_code,visit_date\n"
                + "".join(f"V{i},A,D14,{date}\n" for i, date in enumerate(dates)),
                encoding="utf-8",
            )
            return reconcile(root, cutoff)

    def test_every_participant_has_one_entry_per_code(self):
        result = reconcile(ROOT / "data", CUTOFF)
        pairs = [(r.participant_id, r.visit_code) for r in result.schedule]
        self.assertEqual(len(pairs), 2 * result.participants)
        self.assertEqual(pairs, sorted(set(pairs)))
        self.assertEqual(sum(r.exported_rows for r in result.schedule), result.visits - 2)
        self.assertEqual(
            [(r.participant_id, r.visit_code) for r in result.schedule if r.status == "MISSING"],
            [(r[1], r[3]) for r in result.findings if r[0] == "MISSING_VISIT"],
        )

    def test_pending_through_last_day_then_missing_even_with_future_record(self):
        for cutoff, status in (("2025-01-18", "PENDING"), ("2025-01-19", "MISSING")):
            with self.subTest(cutoff=cutoff):
                snapshot = self.snapshot("2025-01-20", cutoff=cutoff)
                row = snapshot.schedule[0]
                self.assertEqual((row.window_start, row.window_end), ("2025-01-12", "2025-01-18"))
                self.assertEqual((row.status, row.exported_rows, row.dated_by_cutoff), (status, 1, 0))
                rules = [r[0] for r in snapshot.findings]
                self.assertIn("AFTER_SNAPSHOT", rules)
                self.assertEqual("MISSING_VISIT" in rules, status == "MISSING")

    def test_invalid_date_blocks_missing_but_does_not_confirm_a_dated_visit(self):
        snapshot = self.snapshot("", "2025-02-30", "2025-02-01")
        row = snapshot.schedule[0]
        self.assertEqual((row.status, row.unresolved_dates), ("DATE_REVIEW", 2))
        self.assertEqual((row.exported_rows, row.dated_by_cutoff), (3, 0))
        self.assertNotIn("MISSING_VISIT", [r[0] for r in snapshot.findings])

    def test_dated_record_takes_priority_without_suppressing_duplicate_findings(self):
        snapshot = self.snapshot("", "2025-01-19")
        row = snapshot.schedule[0]
        self.assertEqual((row.status, row.dated_by_cutoff, row.unresolved_dates), ("RECORDED", 1, 1))
        self.assertCountEqual(
            [r[0] for r in snapshot.findings],
            ["DUPLICATE_VISIT", "DUPLICATE_VISIT", "MISSING_VISIT_DATE", "OUTSIDE_VISIT_WINDOW"],
        )

    def test_future_and_invalid_baselines_block_timing_and_completeness(self):
        for baseline, rule in (
            ("2025-01-20", "BASELINE_AFTER_SNAPSHOT"),
            ("", "INVALID_BASELINE_DATE"),
        ):
            with self.subTest(baseline=baseline):
                snapshot = self.snapshot("2025-01-10", baseline=baseline)
                self.assertEqual([r[0] for r in snapshot.findings], [rule])
                self.assertEqual(snapshot.findings[0][4:7], ("participants.csv", 2, baseline))
                for row in snapshot.schedule:
                    self.assertEqual(row.status, "BASELINE_REVIEW")
                    self.assertIsNone(row.window_start)
                    self.assertIsNone(row.window_end)

    def test_baseline_on_cutoff_and_leap_day_windows(self):
        snapshot = self.snapshot(baseline="2024-02-18", cutoff="2024-02-18")
        self.assertEqual(snapshot.findings, [])
        row = snapshot.schedule[0]
        self.assertEqual(row.status, "PENDING")
        self.assertEqual((row.window_start, row.window_end), ("2024-02-29", "2024-03-06"))
        for date in (row.window_start, row.window_end):
            with self.subTest(date=date):
                result = self.snapshot(date, baseline="2024-02-18", cutoff=date)
                self.assertEqual(result.findings, [])
                self.assertEqual(result.schedule[0].status, "RECORDED")
