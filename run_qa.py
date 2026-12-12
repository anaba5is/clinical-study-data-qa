"""Reconcile an invented study snapshot and write review findings."""

import argparse
import csv
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import date
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent
CUTOFF = "2025-03-15"
PARTICIPANT_HEADER = ("participant_id", "baseline_date")
VISIT_HEADER = ("visit_id", "participant_id", "visit_code", "visit_date")
REPORT_HEADER = (
    "rule", "participant_id", "visit_id", "visit_code", "source_file",
    "source_record", "observed", "expected",
)
RULE_LABELS = {
    "AFTER_SNAPSHOT": "Visit dated after snapshot",
    "BASELINE_AFTER_SNAPSHOT": "Baseline dated after snapshot",
    "DUPLICATE_VISIT": "Duplicate participant and visit code",
    "INVALID_BASELINE_DATE": "Missing or invalid baseline date",
    "INVALID_VISIT_DATE": "Invalid visit date",
    "MISSING_VISIT": "Missing visit after its window closed",
    "MISSING_VISIT_DATE": "Blank date on a recorded visit",
    "OUTSIDE_VISIT_WINDOW": "Visit outside allowed window",
    "UNKNOWN_PARTICIPANT": "Visit references an unknown participant",
    "UNKNOWN_VISIT_CODE": "Unexpected visit code",
}


class ScheduleRow(NamedTuple):
    participant_id: str
    source_record: int
    visit_code: str
    window_start: str | None
    window_end: str | None
    exported_rows: int
    dated_by_cutoff: int
    unresolved_dates: int
    status: str


class Snapshot(NamedTuple):
    findings: list[tuple]
    participants: int
    visits: int
    schedule: list[ScheduleRow]
    cutoff: str


def iso_date(raw):
    """Accept only calendar dates recorded as YYYY-MM-DD."""
    try:
        parsed = date.fromisoformat(raw)
    except ValueError:
        return None
    return raw if raw == parsed.isoformat() else None


def source_rows(path, fields):
    with path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.reader(source, strict=True)
        if tuple(next(reader, ())) != fields:
            raise ValueError(f"{path.name}: expected header {','.join(fields)}")
        first_ids = set()
        for record, row in enumerate(reader, start=2):
            if len(row) != len(fields):
                raise ValueError(f"{path.name}: expected {len(fields)} fields at record {record}")
            for column, value in enumerate(row[:-1]):
                if not value or value != value.strip():
                    raise ValueError(
                        f"{path.name}: invalid {fields[column]} at record {record}"
                    )
            if row[0] in first_ids:
                raise ValueError(f"{path.name}: repeated {fields[0]} at record {record}")
            first_ids.add(row[0])
            yield (record, *row, iso_date(row[-1]))


def reconcile(data_dir, cutoff):
    if iso_date(cutoff) is None:
        raise ValueError("Invalid snapshot date, expected YYYY-MM-DD")
    participants = list(source_rows(data_dir / "participants.csv", PARTICIPANT_HEADER))
    visits = list(source_rows(data_dir / "visits.csv", VISIT_HEADER))
    with closing(sqlite3.connect(":memory:")) as database:
        database.executescript((ROOT / "sql/schema.sql").read_text(encoding="utf-8"))
        database.executemany("INSERT INTO participants VALUES (?, ?, ?, ?)", participants)
        database.executemany("INSERT INTO visits VALUES (?, ?, ?, ?, ?, ?)", visits)
        database.execute(
            (ROOT / "sql/schedule.sql").read_text(encoding="utf-8"), {"cutoff": cutoff}
        )
        schedule = [
            ScheduleRow(*row) for row in database.execute(
                "SELECT * FROM schedule ORDER BY participant_id, visit_code"
            )
        ]
        findings = database.execute(
            (ROOT / "sql/checks.sql").read_text(encoding="utf-8"), {"cutoff": cutoff}
        ).fetchall()
    return Snapshot(findings, len(participants), len(visits), schedule, cutoff)


def audit(data_dir, cutoff):
    """Return the original findings and source counts for existing callers."""
    snapshot = reconcile(data_dir, cutoff)
    return snapshot.findings, snapshot.participants, snapshot.visits


def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def write_reports(output_dir, snapshot):
    findings, participants, visits, schedule, cutoff = snapshot
    output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(output_dir / "exceptions.csv", REPORT_HEADER, findings)
    write_csv(output_dir / "schedule.csv", ScheduleRow._fields, schedule)

    counts = Counter(row[0] for row in findings)
    statuses = Counter((row.visit_code, row.status) for row in schedule)
    codes = sorted({row.visit_code for row in schedule})
    columns = ("RECORDED", "DATE_REVIEW", "PENDING", "MISSING", "BASELINE_REVIEW")
    summary = [
        f"| {code} | " + " | ".join(str(statuses[code, status]) for status in columns) + " |"
        for code in codes
    ]
    report = [
        "# Clinical study data QA",
        "",
        f"Snapshot date **{cutoff}**",
        "",
        (f"Reviewed **{participants} participants** and **{visits} visit records**. "
         f"Found **{len(findings)} exceptions**."),
        "",
        "## Follow-up status",
        "",
        "| Visit | Recorded | Date review | Pending | Missing | Baseline review |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
        *summary,
        "",
        ("Each participant counts once per scheduled visit. Recorded visits can still have "
         "timing or duplicate findings. See [schedule.csv](schedule.csv) for the windows and counts."),
        "",
        "## Exceptions",
        "",
        "| Check | Exceptions |",
        "| --- | ---: |",
        *(f"| {label} | {counts[rule]} |" for rule, label in RULE_LABELS.items()),
        "",
        ("Use [exceptions.csv](exceptions.csv) to trace each finding to its source record. "
         "Review baseline and date issues before resolving visit timing or completeness."),
        "",
        ("One record can trigger multiple checks. All records and visit rules in this "
         "example are invented for training."),
        "",
    ]
    with (output_dir / "report.md").open("w", newline="\n", encoding="utf-8") as output:
        output.write("\n".join(report))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--output-dir", type=Path, default=Path("build/qa"))
    parser.add_argument("--as-of", default=CUTOFF, help="snapshot cutoff in YYYY-MM-DD")
    parser.add_argument("--fail-on-findings", action="store_true")
    args = parser.parse_args()
    cutoff = iso_date(args.as_of)
    if cutoff is None:
        parser.error("--as-of requires a calendar date in YYYY-MM-DD")

    try:
        snapshot = reconcile(args.data_dir, cutoff)
        write_reports(args.output_dir, snapshot)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(2, f"Input or output error: {error}\n")

    print(f"{len(snapshot.findings)} findings across {snapshot.participants} participants "
          f"and {snapshot.visits} visits.")
    print(f"Reports written to {args.output_dir}")
    return int(bool(snapshot.findings) and args.fail_on_findings)


if __name__ == "__main__":
    raise SystemExit(main())
