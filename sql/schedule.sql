-- One row per participant and scheduled code, even if no visit was exported.
-- Materialize once so the exception and completeness reports agree.
CREATE TEMP TABLE schedule AS
WITH matched AS (
    SELECT p.participant_id, p.source_record, w.visit_code,
           CASE WHEN p.baseline_date <= :cutoff THEN p.baseline_date END AS baseline,
           w.min_days, w.max_days,
           COUNT(v.visit_id) AS exported_rows,
           COUNT(CASE WHEN v.visit_date <= :cutoff THEN 1 END) AS dated_by_cutoff,
           COUNT(v.visit_id) - COUNT(v.visit_date) AS unresolved_dates
    FROM participants AS p
    CROSS JOIN visit_windows AS w
    LEFT JOIN visits AS v
      ON v.participant_id = p.participant_id AND v.visit_code = w.visit_code
    GROUP BY p.participant_id, w.visit_code
)
SELECT participant_id, source_record, visit_code,
       date(baseline, '+' || min_days || ' days') AS window_start,
       date(baseline, '+' || max_days || ' days') AS window_end,
       exported_rows, dated_by_cutoff, unresolved_dates,
       CASE
           WHEN baseline IS NULL THEN 'BASELINE_REVIEW'
           WHEN dated_by_cutoff > 0 THEN 'RECORDED'
           WHEN unresolved_dates > 0 THEN 'DATE_REVIEW'
           WHEN julianday(:cutoff) - julianday(baseline) > max_days THEN 'MISSING'
           ELSE 'PENDING'
       END AS status
FROM matched;
