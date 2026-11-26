WITH scheduled_visits AS (
    SELECT
        visits.*,
        visit_windows.min_days,
        visit_windows.max_days,
        CAST(julianday(visits.visit_date) - julianday(participants.baseline_date) AS INTEGER)
            AS days_from_baseline,
        COUNT(*) OVER (PARTITION BY visits.participant_id, visits.visit_code) AS copies
    FROM visits
    JOIN participants USING (participant_id)
    JOIN visit_windows USING (visit_code)
),
findings (rule, participant_id, visit_id, visit_code, source_file, source_record, observed, expected)
AS (
    SELECT 'INVALID_BASELINE_DATE', participant_id, '', '', 'participants.csv',
           source_record, baseline_raw, 'Calendar date in YYYY-MM-DD'
    FROM participants
    WHERE baseline_date IS NULL

    UNION ALL
    SELECT 'UNKNOWN_PARTICIPANT', visits.participant_id, visit_id, visit_code, 'visits.csv',
           visits.source_record, visits.participant_id, 'Matching participant in participants.csv'
    FROM visits
    LEFT JOIN participants USING (participant_id)
    WHERE participants.participant_id IS NULL

    UNION ALL
    SELECT 'UNKNOWN_VISIT_CODE', participant_id, visit_id, visits.visit_code, 'visits.csv',
           source_record, visits.visit_code, 'Visit code defined in visit_windows'
    FROM visits
    LEFT JOIN visit_windows USING (visit_code)
    WHERE visit_windows.visit_code IS NULL

    UNION ALL
    SELECT CASE WHEN visit_raw = '' THEN 'MISSING_VISIT_DATE' ELSE 'INVALID_VISIT_DATE' END,
           participant_id, visit_id, visit_code, 'visits.csv',
           source_record, visit_raw, 'Calendar date in YYYY-MM-DD'
    FROM visits
    WHERE visit_date IS NULL

    UNION ALL
    SELECT 'AFTER_SNAPSHOT', participant_id, visit_id, visit_code, 'visits.csv',
           source_record, visit_date, 'Visit date on or before ' || :cutoff
    FROM visits
    WHERE visit_date > :cutoff

    UNION ALL
    SELECT 'DUPLICATE_VISIT', participant_id, visit_id, visit_code, 'visits.csv',
           source_record, printf('%d matching records', copies), 'One record per scheduled visit'
    FROM scheduled_visits
    WHERE copies > 1

    UNION ALL
    SELECT 'OUTSIDE_VISIT_WINDOW', participant_id, visit_id, visit_code, 'visits.csv',
           source_record, printf('Day %d', days_from_baseline), printf('Day %d through %d', min_days, max_days)
    FROM scheduled_visits
    WHERE visit_date <= :cutoff
      AND days_from_baseline NOT BETWEEN min_days AND max_days

    UNION ALL
    SELECT 'MISSING_VISIT', participants.participant_id, '', visit_windows.visit_code,
           'participants.csv', participants.source_record, 'No visit record by cutoff',
           'Visit window closed ' || date(participants.baseline_date, '+' || max_days || ' days')
    FROM participants
    CROSS JOIN visit_windows
    WHERE date(participants.baseline_date, '+' || max_days || ' days') < :cutoff
      AND NOT EXISTS (
          SELECT 1
          FROM visits
          WHERE visits.participant_id = participants.participant_id
            AND visits.visit_code = visit_windows.visit_code
            AND (visits.visit_date IS NULL OR visits.visit_date <= :cutoff)
      )
)
SELECT *
FROM findings
ORDER BY participant_id, visit_code, visit_id, rule, source_record;
