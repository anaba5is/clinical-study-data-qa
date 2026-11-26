# Clinical study data QA

A reproducible check of two study exports before handing them to a research coordinator. Python validates calendar dates, and SQLite reconciles recorded follow-ups against an invented visit schedule.

The demo found **10 exceptions across 7 participants and 15 visit records**. [Summary report](example-output/report.md) · [Row-level findings](example-output/exceptions.csv)

## Run the demo

Run from this directory with Python 3.10 or later.

```sh
python3 run_qa.py
```

The command reads the two fixture CSVs in `data/` and writes `build/qa/report.md` and `build/qa/exceptions.csv`. The fixture uses a fixed cutoff of March 15, 2025, so results are reproducible. No packages or services are needed.

```sh
python3 -m unittest discover -s tests -v
```

## Review the findings

- A follow-up scheduled for day 14 occurred on day 10, one day before its allowed window.
- Two rows describe the same scheduled follow-up for another participant. Both rows appear in the exception file so a reviewer can compare them.
- A day-30 follow-up is flagged as missing after its window closed. A different participant’s still-open window produces no missing-visit finding.
- Missing or invalid dates, an unknown participant, an unexpected visit code, and a visit dated after the cutoff each produce a row that points back to the input.

Reviewers can trace each exception to the source file and record number, record their disposition separately, and rerun the checks after the export is corrected. The script reads source files without editing them.

The data dictionary defines the fields, visit windows, and input options. All records and visit rules are invented for this demonstration. [Data dictionary and QA policy](data/README.md) · [SQL rules](sql/checks.sql)
