# Data dictionary and QA policy

The two UTF-8 CSV fixtures were written for this example. Identifiers refer to invented participants and visits. The project uses no patient data, external dataset, or research protocol.

## Input fields

| File | Field | Meaning |
| --- | --- | --- |
| `participants.csv` | `participant_id` | Unique participant identifier in this export |
| `participants.csv` | `baseline_date` | Calendar date counted as study day zero |
| `visits.csv` | `visit_id` | Unique identifier for a row in the visit export |
| `visits.csv` | `participant_id` | Participant identifier expected in the enrollment export |
| `visits.csv` | `visit_code` | Scheduled follow-up code in the table below |
| `visits.csv` | `visit_date` | Calendar date entered for the visit |

The header order is fixed. Identifier and code fields must be nonempty without surrounding spaces. Dates use `YYYY-MM-DD`. A blank or invalid date is imported for review. A malformed CSV or repeated primary identifier stops processing because row identity would be ambiguous. Repeated scheduled follow-ups with distinct row identifiers are valid input and generate QA findings.

## Invented schedule

| Visit | Earliest study day | Latest study day |
| --- | ---: | ---: |
| D14 | 11 | 17 |
| D30 | 25 | 35 |

Both window boundaries are inclusive. A missing follow-up is flagged only when its latest day is before the snapshot date and no matching visit row is present by that date. A matching row with an unparseable or blank date gets a date finding and counts as a recorded follow-up for completeness. Dates after the cutoff receive a snapshot finding and do not count as recorded by the cutoff.

Duplicate checks flag every row with the same known participant and scheduled visit code. Date and timing findings can overlap with duplicate findings. An invalid baseline prevents calculation of that participant’s visit windows. The tool does not establish which source record is correct or decide protocol deviations.

## Output fields

| Field | Meaning |
| --- | --- |
| `rule` | Machine-readable QA check |
| `participant_id` | Participant identifier from the export |
| `visit_id` | Source visit row identifier when one exists |
| `visit_code` | Recorded or expected follow-up code |
| `source_file` | CSV where a reviewer starts investigating |
| `source_record` | CSV record number with the header as record 1 |
| `observed` | Reason or value that triggered the check |
| `expected` | The field format, window, or condition used by the check |

To run another invented snapshot, pass `--data-dir PATH --as-of YYYY-MM-DD --output-dir PATH`. By default a completed review exits with code 0, including when exceptions are found. Add `--fail-on-findings` to return 1 after reports are written when checks flag any rows. Input or output errors return 2.
