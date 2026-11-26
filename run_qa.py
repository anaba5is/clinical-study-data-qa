"""Reconcile an invented study snapshot and write review findings."""

import argparse
from collections import Counter
from contextlib import closing
import csv
from datetime import date
from pathlib import Path
import sqlite3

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
    "DUPLICATE_VISIT": "Duplicate participant and visit code",
    "INVALID_BASELINE_DATE": "Missing or invalid baseline date",
    "INVALID_VISIT_DATE": "Invalid visit date",
    "MISSING_VISIT": "Missing visit after its window closed",
    "MISSING_VISIT_DATE": "Blank date on a recorded visit",
    "OUTSIDE_VISIT_WINDOW": "Visit outside allowed window",
    "UNKNOWN_PARTICIPANT": "Visit references an unknown participant",
    "UNKNOWN_VISIT_CODE": "Unexpected visit code",
}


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


def audit(data_dir, cutoff):
    participants = list(source_rows(data_dir / "participants.csv", PARTICIPANT_HEADER))
    visits = list(source_rows(data_dir / "visits.csv", VISIT_HEADER))
    with closing(sqlite3.connect(":memory:")) as database:
        database.executescript((ROOT / "sql/schema.sql").read_text(encoding="utf-8"))
        database.executemany("INSERT INTO participants VALUES (?, ?, ?, ?)", participants)
        database.executemany("INSERT INTO visits VALUES (?, ?, ?, ?, ?, ?)", visits)
        findings = database.execute(
            (ROOT / "sql/checks.sql").read_text(encoding="utf-8"), {"cutoff": cutoff}
        ).fetchall()
    return findings, len(participants), len(visits)


def write_reports(output_dir, findings, participants, visits, cutoff):
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "exceptions.csv").open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(REPORT_HEADER)
        writer.writerows(findings)

    counts = Counter(row[0] for row in findings)
    report = [
        "# Clinical study data QA",
        "",
        f"Snapshot date **{cutoff}**",
        "",
        f"Reviewed **{participants} participants** and **{visits} visit records**. "
        f"Found **{len(findings)} exceptions**.",
        "",
        "| Check | Exceptions |",
        "| --- | ---: |",
        *(f"| {label} | {counts[rule]} |" for rule, label in RULE_LABELS.items()),
        "",
        "Use [exceptions.csv](exceptions.csv) to trace each finding to its source record. "
        "Review baseline and date issues before resolving visit timing or completeness.",
        "",
        "Counts are findings. One record can trigger multiple checks. All records and "
        "visit rules in this example are invented for training.",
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
        findings, participants, visits = audit(args.data_dir, cutoff)
        write_reports(args.output_dir, findings, participants, visits, cutoff)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(2, f"Input or output error: {error}\n")

    print(f"{len(findings)} findings across {participants} participants and {visits} visits.")
    print(f"Reports written to {args.output_dir}")
    return int(bool(findings) and args.fail_on_findings)


if __name__ == "__main__":
    raise SystemExit(main())
