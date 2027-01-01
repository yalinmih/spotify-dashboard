-- Hours per day, week or month, split at midnight. Silent periods count as zero.
WITH
periods AS (
    SELECT DISTINCT date_trunc($grain, unnest(generate_series(
        $start::DATE, $end::DATE, INTERVAL 1 DAY
    )))::DATE AS period
),
listening AS (
    SELECT
        date_trunc($grain, day)::DATE AS period,
        sum(hours_played) FILTER (NOT is_late_night) AS day_hours,
        sum(hours_played) FILTER (is_late_night) AS night_hours
    FROM music
    WHERE day BETWEEN $start AND $end
    GROUP BY ALL
)
SELECT
    period,
    coalesce(day_hours, 0) AS day_hours,
    coalesce(night_hours, 0) AS night_hours
FROM periods
LEFT JOIN listening USING (period)
ORDER BY period;
