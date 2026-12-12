# Clinical study data QA

Snapshot date **2025-03-15**

Reviewed **7 participants** and **15 visit records**. Found **10 exceptions**.

## Follow-up status

| Visit | Recorded | Date review | Pending | Missing | Baseline review |
| --- | ---: | ---: | ---: | ---: | ---: |
| D14 | 5 | 1 | 0 | 0 | 1 |
| D30 | 3 | 1 | 1 | 1 | 1 |

Each participant counts once per scheduled visit. Recorded visits can still have timing or duplicate findings. See [schedule.csv](schedule.csv) for the windows and counts.

## Exceptions

| Check | Exceptions |
| --- | ---: |
| Visit dated after snapshot | 1 |
| Baseline dated after snapshot | 0 |
| Duplicate participant and visit code | 2 |
| Missing or invalid baseline date | 1 |
| Invalid visit date | 1 |
| Missing visit after its window closed | 1 |
| Blank date on a recorded visit | 1 |
| Visit outside allowed window | 1 |
| Visit references an unknown participant | 1 |
| Unexpected visit code | 1 |

Use [exceptions.csv](exceptions.csv) to trace each finding to its source record. Review baseline and date issues before resolving visit timing or completeness.

One record can trigger multiple checks. All records and visit rules in this example are invented for training.
