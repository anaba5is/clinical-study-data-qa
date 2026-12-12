# Clinical study data QA

A reproducible check of two study exports before handing them to a research coordinator. Python validates calendar dates, and SQLite reconciles recorded follow-ups against an invented visit schedule.

The demo found **10 exceptions across 7 participants and 15 visit records**. [Summary report](example-output/report.md) · [Row-level findings](example-output/exceptions.csv) · [Follow-up schedule](example-output/schedule.csv)

## Run the demo

Run from this directory with Python 3.10 or later.

```sh
python3 run_qa.py
```

The command reads the two fixture CSVs in `data/` and writes `report.md`, `exceptions.csv` and `schedule.csv` under `build/qa/`. The fixture uses a fixed cutoff of March 15, 2025, so results are reproducible. No packages or services are needed.

```sh
python3 -m unittest discover -s tests -v
```

## Account for every follow-up

The 15 exported visits correspond to 14 scheduled follow-ups across seven participants. The [schedule](example-output/schedule.csv) has one row per participant and visit code, so duplicates never inflate the count. Unknown participants and unexpected codes appear only in the exceptions.

For the seven day-30 follow-ups, three have a dated record by the cutoff. One has a blank date, one is still pending, one is missing and one has an invalid baseline. Move the cutoff forward to see how an exported future visit becomes a recorded one.

```sh
python3 run_qa.py --as-of 2025-03-22 --output-dir build/march-22
```

On March 22, DEMO-005’s day-30 visit changes from `PENDING` to `RECORDED` and the exception count falls to nine.

## Review the findings

- A follow-up scheduled for day 14 occurred on day 10, one day before its allowed window.
- Two rows describe the same scheduled follow-up for another participant. Both rows appear in the exception file so a reviewer can compare them.
- A day-30 follow-up is flagged as missing after its window closed. A different participant’s still-open window produces no missing-visit finding.
- Missing or invalid dates, an unknown participant, an unexpected visit code, and a visit dated after the cutoff each produce a row that points back to the input.

Reviewers can trace each exception to the source file and record number, record their disposition separately, and rerun the checks after the export is corrected. The script reads source files without editing them.

The data dictionary defines the fields, visit windows, and input options. All records and visit rules are invented for this demonstration. [Data dictionary and QA policy](data/README.md) · [SQL rules](sql/checks.sql)
